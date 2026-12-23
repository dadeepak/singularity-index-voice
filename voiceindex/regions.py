"""The regional view: who downloads voice software, which languages are spoken and served, who publishes research.

Regions are built from Unicode CLDR's country groups. AMER, EMEA and APAC add up to the world. The others overlap them.
"""
from collections import Counter, defaultdict
from functools import cache
from urllib.parse import quote

from .feeds import Unavailable
from .periods import last_closed_month, months
from .series import CLICKHOUSE

CLDR = "https://raw.githubusercontent.com/unicode-org/cldr-json/main/cldr-json/"
CAUCASUS, NORTH_AFRICA = {"AM", "AZ", "GE"}, {"DZ", "EG", "LY", "MA", "TN"}
# Varieties that Hugging Face usually files under one parent code.
PARENT = {**dict.fromkeys(["arz", "arq", "ary", "aeb", "apc", "ajp", "acm", "ars", "apd", "acw", "ayn", "abv", "shu"], "ar"),
          **dict.fromkeys(["wuu", "hsn", "hak", "nan", "gan", "yue", "cmn"], "zh"), **dict.fromkeys(["pnb", "lah", "skr"], "pa"),
          "fil": "tl", "arb": "ar", "swh": "sw", "nb": "no", "nn": "no"}
PAPERS = '"text-to-speech"|"speech synthesis"|"speech recognition"|"speech-to-speech"|"spoken dialogue"|"voice agent"|"voice agents"|"voice assistant"'
FIRST = "2024-01"


def region_sets(containment):
    """{region id: set of country codes}, from CLDR's territory containment."""
    def leaves(code):
        if code not in containment or code in ("EU", "UN", "EZ"):
            return {code}
        return set().union(*(leaves(c) for c in containment[code]["_contains"]))
    americas, africa, europe, asia, oceania, west_asia = (leaves(c) for c in ("019", "002", "150", "142", "009", "145"))
    middle_east = (west_asia - CAUCASUS) | {"IR"}
    apac = ((asia - west_asia) | oceania) - {"IR"}
    amet = africa | (middle_east - {"CY"})
    return {"amer": americas, "emea": europe | africa | west_asia | {"IR"}, "apac": apac, "anz": {"AU", "NZ"},
            "mena": (middle_east - {"TR", "CY"}) | NORTH_AFRICA, "amet": amet, "apma": apac | amet,
            "row": (americas - {"US", "CA"}) | amet | CAUCASUS}


class Regions:
    def __init__(self, feeds, series, plan):
        self.feeds, self.series, self.plan = feeds, series, plan
        self.today = feeds.today

    def collect(self, saved):
        cldr = lambda path, key: self.feeds.json(CLDR + path)["supplemental"][key]
        self.sets = region_sets(cldr("cldr-core/supplemental/territoryContainment.json", "territoryContainment"))
        self.land = cldr("cldr-core/supplemental/territoryInfo.json", "territoryInfo")
        names = lambda kind: self.feeds.json(f"{CLDR}cldr-localenames-full/main/en/{kind}.json")["main"]["en"]["localeDisplayNames"][kind]
        self.countries, self.tongues = names("territories"), names("languages")
        downloads, latest = self.downloads(saved)
        papers, served = self.papers(saved), self.served()
        month = last_closed_month(self.today)
        rows = {}
        for region in self.plan["regions"]:
            key = region["id"]
            rows[key] = {"downloads": downloads[key], "papers": papers[key], "countries": self.top_countries(latest, key),
                         "languages": self.languages(key, served), "people": sum(self.people(c) for c in self.land if self.inside(c, key))}
        world = self.speakers("world")
        gap = [{"name": self.tongues[c], "speakers": round(n), "per_10m": round(served[c] / n * 1e7, 1)} for c, n in world.items() if n >= 7e7 and c in self.tongues]
        return {"month": month, "rows": rows, "served": sorted(gap, key=lambda g: -g["per_10m"])}

    def inside(self, country, region):
        return region == "world" or country in self.sets[region]

    def people(self, country):
        return int(self.land[country]["_population"]) if country in self.land else 0

    # Downloads ---------------------------------------------------------------------
    def query(self, start, end):
        """Downloads by segment, month and country. ClickHouse stops at 10,000 rows, so ask for half a year at most."""
        kinds = "".join(f"project IN ({','.join(repr(p) for p in s['packages'])}),'{k}'," for k, s in self.plan["segments"].items())
        every = ",".join(repr(p) for s in self.plan["segments"].values() for p in s["packages"])
        text = self.feeds.text(CLICKHOUSE, f"SELECT multiIf({kinds}'') s, toString(toStartOfMonth(date)) m, country_code c, sum(count) n "
                               "FROM pypi.pypi_downloads_per_day_by_version_by_country "
                               f"WHERE project IN ({every}) AND date>='{start}-01' AND date<'{end}-01' GROUP BY 1,2,3 FORMAT TSV")
        rows = [line.split("\t") for line in text.splitlines()]
        if any(len(r) != 4 for r in rows) or "__exception__" in text:
            raise Unavailable("the regional download query was cut short")
        return rows

    def downloads(self, saved):
        """Closed months do not change, so only the last two saved months and later are asked for again."""
        month, closed = last_closed_month(self.today), list(months(FIRST, last_closed_month(self.today)))
        old = {k: v["downloads"] for k, v in (saved.get("rows") or {}).items()}
        known = sorted(set.intersection(*(set(d[s]) for d in old.values() for s in self.plan["segments"]))) if old.keys() == {r["id"] for r in self.plan["regions"]} else []
        # The month a year before the last is always read too, for the growth column of the country table.
        wanted = [m for m in closed if m not in known[:-2] or m == month or m == f"{int(month[:4]) - 1}{month[4:]}"]
        totals, latest = defaultdict(Counter), defaultdict(Counter)
        while wanted:
            block = [wanted[0]]
            while len(block) < min(6, len(wanted)) and wanted[len(block)] == _next(block[-1]):
                block.append(wanted[len(block)])
            wanted = wanted[len(block):]
            for segment, day, country, count in self.query(block[0], _next(block[-1])):
                latest[segment, day[:7]][country] += int(count)
                for region in self.plan["regions"]:
                    if self.inside(country, region["id"]):
                        totals[region["id"], segment][day[:7]] += int(count)
        out = {r["id"]: {s: {**{m: old[r["id"]][s][m] for m in known}, **totals[r["id"], s]} for s in self.plan["segments"]} for r in self.plan["regions"]}
        for region, segments in out.items():
            for segment, points in segments.items():
                segments[segment] = {m: points.get(m, 0) for m in closed}
        return out, latest

    def top_countries(self, latest, region, count=8):
        month = last_closed_month(self.today)
        year_ago = f"{int(month[:4]) - 1}{month[4:]}"
        voice = lambda m: sum((latest[s, m] for s in self.plan["segments"] if s != "base"), Counter())
        now, before, agents = voice(month), voice(year_ago), latest["agents", month]
        inside = [c for c in now if c in self.land and self.inside(c, region)]
        return [{"name": self.countries.get(c, c), "voice": now[c], "agents": agents[c], "before": before[c]}
                for c in sorted(inside, key=lambda c: -now[c])[:count]]

    # Languages -----------------------------------------------------------------------
    def served(self):
        """Public TTS and ASR models on Hugging Face that name each language."""
        found = Counter()
        for tag in ("text-to-speech", "automatic-speech-recognition"):
            for code, count in self.series.hub_tags("models", tag).items():
                if code in self.tongues or code in PARENT:
                    found[PARENT.get(code, code)] += count
        return found

    @cache
    def speakers(self, region):
        """People who speak each language, second languages included, so one person can count in several."""
        found = Counter()
        for country, info in self.land.items():
            if self.inside(country, region):
                for code, about in (info.get("languagePopulation") or {}).items():
                    code = code.split("_")[0]
                    found[PARENT.get(code, code)] += self.people(country) * float(about["_populationPercent"]) / 100
        return found

    def languages(self, region, served, count=8):
        """The region's largest languages, with the models that name each per ten million speakers in the world."""
        here, world = self.speakers(region), self.speakers("world")
        floor = .02 * sum(self.people(c) for c in self.land if self.inside(c, region))
        return [{"code": c, "name": self.tongues.get(c, c), "speakers": round(n), "models": served[c], "per_10m": round(served[c] / world[c] * 1e7, 1)}
                for c, n in here.most_common(count) if n >= floor]

    # Research --------------------------------------------------------------------------
    def papers(self, saved):
        """Speech papers by the country of the authors' institutions. A paper with two countries counts in both."""
        old = {k: v["papers"] for k, v in (saved.get("rows") or {}).items()}
        out = {r["id"]: dict(old.get(r["id"], {})) for r in self.plan["regions"]}
        for year in range(2016, self.today.year + 1):
            if str(year) in out["world"] and year < self.today.year - 1:
                continue
            groups = self.feeds.json("https://api.openalex.org/works?group_by=institutions.country_code&per_page=200&filter="
                                     f"publication_year:{year},title.search:{quote(PAPERS, safe=chr(34) + '|')}")["group_by"]
            counts = {g["key"].rsplit("/", 1)[-1].upper(): g["count"] for g in groups}
            for region in out:
                out[region][str(year)] = sum(n for c, n in counts.items() if c in self.land and self.inside(c, region))
        return out


def _next(month):
    year, number = map(int, month.split("-"))
    return f"{year + number // 12}-{number % 12 + 1:02}"
