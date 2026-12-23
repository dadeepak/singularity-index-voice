"""Time series collectors. Each returns {period: value} for one registry row."""
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import date
from functools import cache
from urllib.parse import quote, urlencode
from xml.etree import ElementTree

from .feeds import Unavailable
from .periods import last_closed, last_closed_month, month_index, months, quarter_key

INNOVATION = "https://raw.githubusercontent.com/github/innovationgraph/main/data/"
CLICKHOUSE = "https://sql-clickhouse.clickhouse.com/?user=demo&default_format=TSV"
LIVEKIT, PIPECAT = "livekit/agents", "pipecat-ai/pipecat"
LITELLM, CORPUS = "BerriAI/litellm", "common-voice/cv-dataset"
WORKS = "https://api.openalex.org/works?group_by=publication_year&filter=type:article|preprint"
# Whatever is measured as a share is divided by one of these, so that general growth cannot pass for growth in voice.
YARDSTICK = "requests"
INCIDENTS = "https://incidentdatabase.ai/research/snapshots/"
FAKED_VOICE = re.compile(r"(?:voice|speech|audio)[- ](?:clon|deepfake|impersonat)|(?:clon|deepfak|synthe|fake|fabricat|imitat|mimick)\w*(?: \w+){0,3} (?:voice|audio|robocall|phone call)|"
                         r"(?:AI|artificial intelligence)[- ](?:generated|cloned|made|produced)(?: \w+){0,2} (?:voice|audio|robocall|phone call|recording)|robocalls?\b.*\bAI\b|\bAI\b.*robocall", re.I)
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

    # What the merged index adds ----------------------------------------------------
    @cache
    def _years(self, search=""):
        url = WORKS + (",title.search:" + quote(search, safe='"|') if search else "")
        return {int(r["key"]): r["count"] for r in self.feeds.json(url)["group_by"] if r["key"].isdigit()}

    def _closed_years(self, first=2000):
        return range(first, int(last_closed(12, self.today)[:4]) + 1)

    def openalex_share(self, ref, old, item):
        """Papers with these words in the title, for every million papers of that year."""
        found, everything = self._years(ref), self._years()
        return {f"{y}-12": 1e6 * found.get(y, 0) / everything[y] for y in self._closed_years()}

    def openalex_ratio(self, ref, old, item):
        """Papers on the first subject for every 100 on the second."""
        first, second = (self._years(part) for part in ref.split(" / "))
        return {f"{y}-12": 100 * first.get(y, 0) / second[y] for y in self._closed_years()}

    def published(self, ref, old, item):
        item["labels"] = {p["date"]: p["source"] for p in item["entries"]}
        return {p["date"]: p["value"] for p in item["entries"]}

    @cache
    def _yardstick(self):
        query = f"SELECT toString(month) AS m, sum(count) FROM pypi.pypi_downloads_per_month WHERE project = '{YARDSTICK}' GROUP BY m ORDER BY m"
        return {line.split("\t")[0][:7]: int(line.split("\t")[1]) for line in self.feeds.text(CLICKHOUSE, query).splitlines()}

    def pypi_share(self, ref, old, item):
        """Downloads of a group of packages for every 1,000 downloads of a package that nearly everything uses."""
        if ref.startswith("~ "):  # every package whose name holds a word from each of these lists
            which = " AND ".join(f"match(project, '(^|-)({words})(-|$)')" for words in ref[2:].split())
        else:
            which = "project IN (" + ",".join(f"'{p}'" for p in ref.split()) + ")"
        query = f"SELECT toString(month) AS m, sum(count) FROM pypi.pypi_downloads_per_month WHERE {which} GROUP BY m ORDER BY m"
        counts = {line.split("\t")[0][:7]: int(line.split("\t")[1]) for line in self.feeds.text(CLICKHOUSE, query).splitlines()}
        first = item.get("start") or max(min(counts), "2016-05")  # April 2016 is missing from the records
        return {m: 1000 * counts.get(m, 0) / self._yardstick()[m] for m in months(first, last_closed_month(self.today))}

    @cache
    def _npm(self, package, year):
        """Daily downloads summed by month. A scoped name goes in the address as it is written."""
        try:
            data = self.feeds.json(f"https://api.npmjs.org/downloads/range/{year}-01-01:{min(f'{year}-12-31', str(self.today))}/{package}")
        except Unavailable as error:
            if "HTTP 404" in str(error):
                return {}  # not published yet
            raise
        counts = Counter()
        for row in data["downloads"]:
            counts[row["day"][:7]] += row["downloads"]
        return counts

    def npm_share(self, ref, old, item):
        """Downloads of a group of JavaScript packages for every 1,000 downloads of React."""
        points = dict(old)
        first = int(max(old)[:4]) - (max(old)[5:] < "03") if old else int(item["start"][:4])
        for year in range(first, self.today.year + 1):
            every, parts = self._npm("react", year), [self._npm(p, year) for p in ref.split()]
            for month in every:
                if item["start"] <= month <= last_closed_month(self.today) and every[month]:
                    points[month] = 1000 * sum(p.get(month, 0) for p in parts) / every[month]
        return points

    def epoch(self, ref, old, item):
        """The most computing power used so far to train a published model that only handles speech or audio."""
        points, item["labels"] = {}, {}
        found = [(row["Publication date"], float(row["Training compute (FLOP)"]), row["Model"]) for row in csv.DictReader(io.StringIO(self.feeds.text("https://epoch.ai/data/all_ai_models.csv")))
                 if row["Training compute (FLOP)"] and {d.strip() for d in row["Domain"].split(",")} <= {"Speech", "Audio"}
                 and re.search(r"speech|transcription", row["Task"], re.I) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["Publication date"])]
        for day, value, name in sorted(found):
            if day <= str(self.today) and value > max(points.values(), default=0):
                points[day], item["labels"][day] = value, name
        return points

    def epoch_chips(self, ref, old, item):
        """The best energy efficiency of any AI chip released so far."""
        points, item["labels"] = {}, {}
        found = [(row["Release date"], float(row["Energy efficiency"]), row["Hardware name"]) for row in csv.DictReader(io.StringIO(self.feeds.text(f"https://epoch.ai/data/{ref}.csv")))
                 if row["Energy efficiency"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["Release date"])]
        for day, value, name in sorted(found):
            if day <= str(self.today) and value > max(points.values(), default=0):
                points[day], item["labels"][day] = value, name
        return points

    def hackernews_share(self, ref, old, item):
        """Voice stories for every 10,000 stories, over the twelve months to each month."""
        query = (f"SELECT toString(toStartOfMonth(time)) AS m, count(), countIf(match(lower(title), '{ref}')) FROM hackernews.hackernews "
                 "WHERE type = 'story' AND time >= '2007-01-01' GROUP BY m ORDER BY m")
        rows = {m[:7]: (int(n), int(v)) for m, n, v in (line.split("\t") for line in self.feeds.text(CLICKHOUSE, query).splitlines())}
        keys = [m for m in rows if m <= last_closed_month(self.today)]
        return {keys[i]: 1e4 * sum(rows[k][1] for k in keys[i - 11:i + 1]) / sum(rows[k][0] for k in keys[i - 11:i + 1]) for i in range(23, len(keys))}

    def wikipedia_share(self, ref, old, item):
        """Views of a few articles for every million views of English Wikipedia."""
        base, end = "https://wikimedia.org/api/rest_v1/metrics/pageviews/", f"{self.today:%Y%m}0100"
        read = lambda url: {r["timestamp"][:4] + "-" + r["timestamp"][4:6]: r["views"] for r in self.feeds.json(url)["items"]}
        everything = read(f"{base}aggregate/en.wikipedia/all-access/user/monthly/2015070100/{end}")
        pages = [read(f"{base}per-article/en.wikipedia/all-access/user/{quote(p, safe='')}/monthly/2015070100/{end}") for p in ref.split()]
        return {m: 1e6 * sum(p.get(m, 0) for p in pages) / everything[m] for m in everything if m <= last_closed_month(self.today)}

    def yc_year(self, ref, old, item):
        """Percent of the companies in the last twelve months of Y Combinator batches whose profile mentions voice or speech."""
        ends, size, voice = {"Winter": 3, "Spring": 6, "Summer": 9, "Fall": 12}, Counter(), Counter()
        for company in self.feeds.json("https://raw.githubusercontent.com/yc-oss/api/main/companies/all.json"):
            season, _, year = company["batch"].partition(" ")
            if season in ends:
                month = int(year) * 12 + ends[season] - 1
                size[month] += 1
                voice[month] += bool(re.search(r"\b(voice|speech)\b", " ".join([company["one_liner"] or "", company["long_description"] or "", *company["tags"]]), re.I))
        points = {}
        for end in size:
            window, period = range(end - 11, end + 1), f"{end // 12}-{end % 12 + 1:02}"
            if "2010" <= period <= str(self.today)[:7]:
                points[period] = 100 * sum(voice[m] for m in window) / sum(size[m] for m in window)
        return points

    def toolkit_people(self, ref, old, item):
        logs = [self._closed(self._log(name)[1]) for name in ref.split()]
        first = max(min(log) for log in logs)
        return {m: sum(log[m] for log in logs) for m in logs[0] if m >= first}

    def languages(self, ref, old, item):
        """Languages with at least 100 checked hours of open recordings, at each release of Common Voice."""
        points = {}
        for path in self.feeds.files(CORPUS, "datasets/scripted-speech"):
            found = re.search(r"cv-corpus-([\d.]+)(?:-(\d{4}-\d{2}-\d{2}))?\.json$", path)
            if not found:
                continue
            release = json.loads(self.feeds.file(CORPUS, path))
            points[found[2] or release["date"]] = sum((row.get("validHrs") or 0) >= 100 for row in release["locales"].values())
        return points

    def asr_frontier(self, ref, old, item):
        """Best average error so far on the Open ASR Leaderboard, dated by when each open model was put on Hugging Face."""
        from .boards import Boards
        found = []
        for entry in Boards(self.feeds).open_asr(None)["entries"]:
            if entry["note"] != "Open weights":  # no closed models, and none that combine several
                continue
            try:
                found.append((self.feeds.json(f"https://huggingface.co/api/models/{quote(entry['path'])}?expand[]=createdAt")["createdAt"][:10], entry["value"], entry["name"]))
            except Unavailable:
                continue  # renamed or withdrawn models have no date
        points, item["labels"] = {}, {}
        for day, value, name in sorted(found):
            if value < min(points.values(), default=100):
                points[day], item["labels"][day] = value, name
        return points

    def stt_price(self, ref, old, item):
        """Lowest list price of an hour of speech to text in LiteLLM's public price table at each month end."""
        points, item["labels"] = {}, {}
        for month, check in self._open_months("2024-03", old):
            if not check:
                points[month] = old[month]
                continue
            table = json.loads(self.feeds.file(LITELLM, "model_prices_and_context_window.json", self.feeds.month_end_commit(LITELLM, month)))
            prices = {name: 3600 * (row.get("input_cost_per_second") or row.get("output_cost_per_second") or 0)
                      for name, row in table.items() if isinstance(row, dict) and row.get("mode") == "audio_transcription"}
            points[month] = min(p for p in prices.values() if p)
        return points

    def bls(self, ref, old, item):
        """Thousands of jobs. The public service allows ten years a call and few calls a day, so saved months are kept."""
        points, first = dict(old), 2000 if not old or min(old) > "2000-01" else int(max(old)[:4]) - 1
        for start in range(first, self.today.year + 1, 10):
            body = json.dumps({"seriesid": [ref], "startyear": str(start), "endyear": str(min(start + 9, self.today.year))})
            answer = self.feeds.json("https://api.bls.gov/publicAPI/v1/timeseries/data/", body, "application/json")
            for row in (answer.get("Results") or {}).get("series", [{}])[0].get("data", []):
                if row["period"] != "M13" and re.fullmatch(r"[\d.]+", row["value"]):
                    points[f"{row['year']}-{row['period'][1:]}"] = float(row["value"])
        if not points:
            raise Unavailable("the Bureau of Labor Statistics has used up its calls for today")
        months_ = sorted(points)  # a missing older decade must not leave a hole
        while month_index(months_[-1]) - month_index(months_[0]) != len(months_) - 1:
            months_ = months_[next(i for i, (a, b) in enumerate(zip(months_, months_[1:])) if month_index(b) - month_index(a) != 1) + 1:]
        return {m: points[m] for m in months_}

    def incidents(self, ref, old, item):
        """Reported incidents in which a cloned or synthetic voice was used, by the year they happened."""
        page = self.feeds.text(INCIDENTS)
        book = zipfile.ZipFile(io.BytesIO(self.feeds.bytes(max(re.findall(r'https://[^"\s\\<]+AIID_Excel_Export-\d+\.xlsx', page), key=lambda u: u[-13:]))))
        space, counts, head = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}", Counter(), None
        for _, row in ElementTree.iterparse(book.open("xl/worksheets/sheet1.xml")):
            if row.tag != space + "row":
                continue
            cells = {re.sub(r"\d", "", c.get("r")): "".join(t.text or "" for t in c.iter() if t.tag in (space + "t", space + "v")) for c in row.iter(space + "c")}
            row.clear()
            named = {v.strip().lower(): k for k, v in cells.items()}
            if head is None:
                head = named if "title" in named and "description" in named else None
                continue
            when = cells.get(head.get("date", head.get("incident date")), "")
            year = when[:4] if re.match(r"\d{4}-", when) else str(date(1899, 12, 30).toordinal() and date.fromordinal(date(1899, 12, 30).toordinal() + int(float(when))).year) if re.fullmatch(r"[\d.]+", when) else ""
            if year and FAKED_VOICE.search(cells.get(head["title"], "") + " " + cells.get(head["description"], "")):
                counts[int(year)] += 1
        return {f"{y}-12": counts[y] for y in self._closed_years(2015)}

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
