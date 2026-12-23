"""Time series collectors. Each returns {period: value} for one registry row."""
import csv
import io
import re
from collections import Counter, defaultdict
from datetime import date
from functools import cache
from urllib.parse import quote, urlencode

from .periods import last_closed, last_closed_month, months, quarter_key

INNOVATION = "https://raw.githubusercontent.com/github/innovationgraph/main/data/"
CLICKHOUSE = "https://sql-clickhouse.clickhouse.com/?user=demo&default_format=TSV"
LIVEKIT, PIPECAT = "livekit/agents", "pipecat-ai/pipecat"
BOT = re.compile(r"\[bot\]|github-actions|dependabot|renovate", re.I)


class Series:
    def __init__(self, feeds, registry):
        self.feeds = feeds
        self.today = feeds.today
        self.packages = [r["ref"] for r in registry if r["source"] == "pypi"]

    def collect(self, item, old):
        return getattr(self, item["source"])(item["ref"], old, item)

    def _open_months(self, first, old):
        """Git history is immutable, so only recheck the last two saved months and later."""
        saved = sorted(old)
        for month in months(first, last_closed_month(self.today)):
            if month in old and month not in saved[-2:]:
                yield month, None
            else:
                yield month, True

    # GitHub Innovation Graph -------------------------------------------------
    @cache
    def _innovation(self, file):
        return list(csv.DictReader(io.StringIO(self.feeds.text(f"{INNOVATION}{file}.csv"))))

    def topic(self, ref, old, item):
        economy, topic = ref.split("/")
        return {f"{r['year']}-{int(r['quarter']) * 3:02}": int(r["num_pushers"])
                for r in self._innovation("topics") if r["iso2_code"] == economy and r["topic"] == topic}

    def innovation(self, ref, old, item):
        economy, file = ref.split("/")
        return {f"{r['year']}-{int(r['quarter']) * 3:02}": int(r[file])
                for r in self._innovation(file) if r["iso2_code"] == economy}

    def yc(self, ref, old, item):
        """Percent of each Y Combinator batch whose public profile mentions voice or speech."""
        months, size, voice = {"Winter": 3, "Spring": 6, "Summer": 9, "Fall": 12}, Counter(), Counter()
        for company in self.feeds.json("https://raw.githubusercontent.com/yc-oss/api/main/companies/all.json"):
            season, _, year = company["batch"].partition(" ")
            if season not in months or int(year) < 2020:
                continue
            period = f"{year}-{months[season]:02}"
            profile = " ".join([company["one_liner"] or "", company["long_description"] or "", *company["tags"]])
            size[period] += 1
            voice[period] += bool(re.search(r"\b(voice|speech)\b", profile, re.I))
        return {p: 100 * voice[p] / size[p] for p in size if size[p] >= 80 and p <= str(self.today)[:7]}

    # Voice agent frameworks --------------------------------------------------
    def livekit(self, ref, old, item):
        """Packages in LiveKit's plugin folder that ship a module of the given kind."""
        patterns = {
            "all": r"^livekit-plugins/(livekit-plugins-[^/]+)/",
            "tts": r"^livekit-plugins/(livekit-plugins-[^/]+)/livekit/plugins/.+/tts(\.py|/)",
            "stt": r"^livekit-plugins/(livekit-plugins-[^/]+)/livekit/plugins/.+/stt(_v\d)?(\.py|/)",
            "realtime": r"^livekit-plugins/(livekit-plugins-[^/]+)/livekit/plugins/.*/?realtime(\.py|/)",
        }
        pattern = re.compile(patterns[ref])
        points = {}
        for month, check in self._open_months("2024-01", old):
            if not check:
                points[month] = old[month]
                continue
            commit = self.feeds.month_end_commit(LIVEKIT, month)
            names = {m[1] for f in self.feeds.files(LIVEKIT, "livekit-plugins/", commit) if (m := pattern.match(f))}
            if names:
                points[month] = len(names)
        return points

    @cache
    def _pipecat(self):
        """Services whose code defines a TTS or STT class, at each month end."""
        path, trees = "src/pipecat/services/", {}
        for month in months("2024-06", last_closed_month(self.today)):
            commit = self.feeds.month_end_commit(PIPECAT, month)
            trees[month] = {f: oid for f, oid in self.feeds.blobs(PIPECAT, commit, path).items()
                            if f.endswith(".py") and "to_be_updated" not in f
                            and f[len(path):] not in ("ai_services.py", "ai_service.py", "tts_service.py",
                                                      "stt_service.py", "websocket_service.py", "__init__.py")}
        source = self.feeds.contents(PIPECAT, [oid for tree in trees.values() for oid in tree.values()])
        counts = {"tts": {}, "stt": {}}
        for kind, base in (("tts", "TTSService"), ("stt", "STTService")):
            pattern = re.compile(r"^class \w+\([^)]*" + base, re.M)
            matches = {oid: bool(pattern.search(text)) for oid, text in source.items()}
            for month, tree in trees.items():
                counts[kind][month] = len({f[len(path):].split("/")[0].removesuffix(".py")
                                           for f, oid in tree.items() if matches[oid]})
        return counts

    def pipecat(self, ref, old, item):
        return self._pipecat()[ref]

    @cache
    def _log(self, name):
        rows = self.feeds.git(name, "log", "--no-merges", "--format=%cs%x09%ae%x09%an", "index-head")
        commits, people = Counter(), defaultdict(set)
        for line in rows.splitlines():
            day, email, author = line.split("\t", 2)
            if BOT.search(email) or BOT.search(author):
                continue
            commits[day[:7]] += 1
            people[day[:7]].add(email.lower())
        return commits, {month: len(emails) for month, emails in people.items()}

    def commits(self, ref, old, item):
        return self._closed(self._log(ref)[0])

    def contributors(self, ref, old, item):
        return self._closed(self._log(ref)[1])

    def _closed(self, counts):
        last = last_closed_month(self.today)
        first = min(counts)
        return {m: counts.get(m, 0) for m in months(first, last)}

    # Package downloads ----------------------------------------------------------
    @cache
    def _pypi(self):
        names = ",".join(f"'{p}'" for p in sorted(self.packages))
        query = ("SELECT project, toString(month) AS m, sum(count) FROM pypi.pypi_downloads_per_month "
                 f"WHERE project IN ({names}) GROUP BY project, m ORDER BY project, m")
        rows = defaultdict(dict)
        for line in self.feeds.text(CLICKHOUSE, query).splitlines():
            project, month, count = line.split("\t")
            rows[project][month[:7]] = int(count)
        return rows

    def pypi(self, ref, old, item):
        last = last_closed_month(self.today)
        return {m: v for m, v in self._pypi()[ref].items() if item.get("start", "2021-01") <= m <= last}

    def npm(self, ref, old, item):
        last = last_closed_month(self.today)
        counts, year = Counter(), int(item.get("start", "2023-01")[:4])
        while year <= int(last[:4]):
            end = min(f"{year}-12-31", str(self.today))
            data = self.feeds.json(f"https://api.npmjs.org/downloads/range/{year}-01-01:{end}/{ref}")
            for row in data["downloads"]:
                counts[row["day"][:7]] += row["downloads"]
            year += 1
        first = min((m for m, v in counts.items() if v), default=None)
        if not first:
            raise ValueError("no downloads")
        # The first month is partial: the package appeared part-way through it.
        return {m: counts[m] for m in months(first, last) if m != first}

    # Hugging Face -------------------------------------------------------------
    @cache
    def _hub(self, kind, tag):
        field = "pipeline_tag" if kind == "models" else "task_categories"
        query = urlencode({field if kind == "models" else "filter": tag if kind == "models" else f"task_categories:{tag}",
                           "limit": 1000, "expand[]": ["createdAt", "tags"]}, doseq=True)
        created, tags = Counter(), Counter()
        for page in self.feeds.pages(f"https://huggingface.co/api/{kind}?{query}"):
            for row in page:
                created[row["createdAt"][:7]] += 1
                tags.update(set(row.get("tags") or []))
        return created, tags

    def hub_tags(self, kind, tag):
        """How many models or datasets carry each tag. Language codes are tags."""
        return self._hub(kind, tag)[1]

    def hub(self, ref, old, item):
        created = self._hub(*ref.split("/"))[0]
        last = last_closed_month(self.today)
        # Hugging Face stamps everything older than March 2022 with 2 March 2022.
        return {m: created.get(m, 0) for m in months("2022-04", last)}

    # Research and attention ------------------------------------------------------
    def openalex(self, ref, old, item):
        search = quote(ref, safe='"|')
        data = self.feeds.json("https://api.openalex.org/works?group_by=publication_year&filter=title.search:" + search)
        counts = {int(r["key"]): r["count"] for r in data["group_by"] if "2010" <= r["key"] <= str(self.today.year)}
        # OpenAlex leaves out years with no match, so a missing year is a true zero.
        return {f"{year}-12": counts.get(year, 0) for year in range(min(counts), self.today.year + 1)}

    def wikipedia(self, ref, old, item):
        if last_closed_month(self.today) in old:  # closed months do not change
            return old
        end = f"{self.today:%Y%m}0100"
        url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
               f"{quote(ref, safe='')}/monthly/2018010100/{end}")
        last = last_closed_month(self.today)
        rows = {r["timestamp"][:4] + "-" + r["timestamp"][4:6]: r["views"] for r in self.feeds.json(url)["items"]}
        return {m: v for m, v in rows.items() if item.get("start", "2018-01") <= m <= last}

    def hackernews(self, ref, old, item):
        points = {}
        saved = sorted(old)
        for quarter in months("2022-03", last_closed(3, self.today)):
            if quarter != quarter_key(quarter):
                continue
            if quarter in old and quarter not in saved[-2:]:
                points[quarter] = old[quarter]
                continue
            year, month = map(int, quarter.split("-"))
            start = int((date(year, month - 2, 1) - date(1970, 1, 1)).total_seconds())
            end = int((date(year + month // 12, month % 12 + 1, 1) - date(1970, 1, 1)).total_seconds())
            query = urlencode({"query": f'"{ref}"', "tags": "story", "hitsPerPage": 0, "advancedSyntax": "true",
                               "typoTolerance": "false",
                               "numericFilters": f"created_at_i>={start},created_at_i<{end}"})
            points[quarter] = self.feeds.json("https://hn.algolia.com/api/v1/search?" + query)["nbHits"]
        return points
