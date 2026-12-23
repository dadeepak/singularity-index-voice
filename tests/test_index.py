import copy
import json
import re
import unittest
from datetime import date
from html import unescape
from types import SimpleNamespace

from voiceindex import build, digest, index, page, story, voice
from voiceindex.series import Series

BOARD = {"unit": "ms", "better": "lower"}


class Definitions(unittest.TestCase):
    def test_ids_are_unique_and_complete(self):
        rows = build.definitions("registry.json") + build.definitions("boards.json")
        ids = [r["id"] for r in rows] + [r["id"] for r in build.definitions("reports.json")["series"]]
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows:
            self.assertTrue(row["note"] and row["title"] and re.fullmatch(r"[a-z0-9-]+", row["id"]), row["id"])

    def test_every_source_has_a_reader_and_a_link(self):
        for item in build.definitions("registry.json"):
            self.assertTrue(item["source"] == "tau" or hasattr(build.Series, item["source"]))
            self.assertTrue(build.origin(item)[1].startswith("https://"))
        for item in build.definitions("boards.json"):
            self.assertTrue(item["source"] == "manual" or hasattr(build.Boards, item["source"]), item["source"])
            self.assertTrue(item["url"].startswith("https://"))

    def test_reported_figures_carry_a_source_each(self):
        build.check_reports(build.definitions("reports.json"))
        with self.assertRaises((ValueError, KeyError)):
            build.check_reports({"series": [], "facts": [{"figure": "9", "text": "x", "date": "2026-01", "url": ""}]})

    def test_stated_hours_are_dated_linked_and_marked_as_the_makers_own(self):
        hours = build.definitions("reports.json")["hours"]
        self.assertTrue(hours["company"])
        record = next(r for r in build.definitions("registry.json") if r["id"] == "hours-speech")["entries"][-1]["value"]
        self.assertEqual(max(r["hours"] for r in hours["rows"]), record)


class Boards(unittest.TestCase):
    def entries(self, *values):
        return {"entries": [{"name": n, "maker": m, "value": v} for n, m, v in values]}

    def test_rank_follows_direction_and_ties_share_a_place(self):
        rows = self.entries(("a", "x", 30), ("b", "x", 10), ("Falcon", "Murf", 10))
        low = build.check_board(BOARD, copy.deepcopy(rows))
        self.assertEqual([(e["name"], e["rank"]) for e in low], [("Falcon", 1), ("b", 1), ("a", 3)])
        high = build.check_board({**BOARD, "better": "higher"}, rows)
        self.assertEqual(high[0]["name"], "a")

    def test_murf_is_matched_as_a_word(self):
        rows = build.check_board(BOARD, self.entries(("Falcon 2", "Murf", 1), ("Murfin", "Other", 2), ("Falcon", "TII", 3)))
        self.assertEqual([e.get("murf") for e in rows], [True, None, None])

    def test_bad_boards_are_refused(self):
        for rows in (self.entries(("a", "x", 1), ("a", "x", 2), ("b", "x", 3)), self.entries(("a", "x", float("nan")), ("b", "x", 1), ("c", "x", 2)), self.entries(("a", "x", 1))):
            with self.assertRaises(ValueError):
                build.check_board(BOARD, rows)


class SeriesChecks(unittest.TestCase):
    item = {"step": 1, "source": "npm"}

    def check(self, points, old=None):
        return build.check_series(self.item, points, old or {}, date(2026, 5, 20))

    def test_open_month_is_dropped(self):
        self.assertEqual(max(self.check({"2026-02": 1, "2026-03": 2, "2026-04": 3, "2026-05": 1})), "2026-04")

    def test_gaps_lost_history_and_unit_jumps_are_refused(self):
        good = {f"2025-{m:02}": 100 for m in range(1, 7)}
        for points, old in (({"2026-01": 1, "2026-02": 1, "2026-04": 1}, {}), ({k: 100 for k in list(good)[1:]}, good), ({k: 1000 for k in good}, good)):
            with self.assertRaises(ValueError):
                self.check(points, old)


class OpenYear(unittest.TestCase):
    """Shares may show the current year, because both sides cover the same months. Counts may not."""
    def reader(self, today, text=""):
        years = {"group_by": [{"key": str(y), "count": 10} for y in range(2000, 2027)]}
        return Series(SimpleNamespace(today=today, json=lambda url: years, text=lambda url: text), [])

    def test_shares_include_the_current_year_from_july(self):
        self.assertEqual(max(self.reader(date(2026, 6, 30)).openalex_share("speech", {}, {})), "2025-12")
        self.assertEqual(max(self.reader(date(2026, 7, 1)).openalex_share("speech", {}, {})), "2026-12")

    def test_speech_models_with_and_without_a_training_figure(self):
        rows = [("2026-01-02", "Speech", "Speech synthesis", "1e24", "Confident"), ("2026-02-03", '"Audio,Language"', "Chat", "", ""), ("2026-03-04", "Audio", "Speech recognition", "", ""),
                ("2026-04-05", "Audio", "Music generation", "9e30", "Confident"), ("2026-05-06", '"Speech,Vision,Language"', "Chat", "2e25", "Likely"), ("2026-06-07", "Speech", "Chat", "9e29", "Speculative")]
        text = "Publication date,Domain,Task,Training compute (FLOP),Confidence,Model,Organization\n" + "".join(",".join(r) + f",M{i},Maker\n" for i, r in enumerate(rows))
        reader, item = self.reader(date(2026, 12, 23), text), {}
        self.assertEqual(reader.epoch("all_ai_models", {}, {}), {"2026-01-02": 1e24, "2026-05-06": 2e25}, "music and speculative figures are left out")
        reader.epoch_silent("all_ai_models", {}, item)
        self.assertEqual(item["labels"], {"2026-12": "2 of 4 models"})


class Digest(unittest.TestCase):
    def test_directory_covers_every_platform(self):
        build.check_platforms(build.definitions("platforms.json"))
        with self.assertRaises(ValueError):
            build.check_platforms([])

    def test_reports_new_leader_and_murf_move(self):
        board = {"title": "T", "platform": "P", "unit": "ms", "history": [
            {"date": "2026-01-01", "n": 9, "leader": "a", "leader_value": 50, "murf": "F", "murf_rank": 4, "murf_value": 90},
            {"date": "2026-03-01", "n": 10, "leader": "b", "leader_value": 40, "murf": "F", "murf_rank": 2, "murf_value": 60}]}
        moved = digest.board_changes({"x": board}, date(2026, 3, 5))[0]
        self.assertEqual((moved["changes"], moved["murf"]), (["New leader: b (40 ms), was a (50 ms)."], ["Now 2 of 10, was 4 of 9."]))
        self.assertEqual(digest.board_changes({"x": board}, date(2026, 6, 1)), [])


class Snapshot(unittest.TestCase):
    """The committed data must match the definitions it was built from."""
    data = build.load()

    def test_no_orphans(self):
        self.assertLessEqual(self.data["series"].keys(), {i["id"] for i in build.definitions("registry.json")})
        self.assertLessEqual(self.data["boards"].keys(), {i["id"] for i in build.definitions("boards.json")})

    def test_murf_flag_ranks_and_history(self):
        for key, board in self.data["boards"].items():
            for e in board["entries"]:
                self.assertEqual(bool(e.get("murf")), bool(build.MURF.search(f"{e.get('maker')} {e['name']}")), key)
            values = [e["value"] for e in board["entries"]]
            self.assertEqual(values, sorted(values, reverse=board["better"] == "higher"), key)
            self.assertEqual(board["history"][-1]["leader"], board["entries"][0]["name"], key)

    def test_digest_is_current(self):
        saved = json.loads((build.ROOT / "site" / "digest.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["checked"], self.data["checked"])
        self.assertEqual(len(saved["leaders"]), len(self.data["boards"]))


class Index(unittest.TestCase):
    data, plan = build.load(), build.definitions("index.json")

    def test_a_steady_rise_goes_from_0_to_100(self):
        plan = {"start": "2000-01", "least": 24, "factors": [{"id": "a", "name": "A", "asks": "?", "measures": [{"id": "x"}]}, {"id": "b", "name": "B", "asks": "?", "measures": [{"id": "y", "falls": True}]}]}
        rising = {"points": {f"{y}-{m:02}": y + m / 12 for y in range(2000, 2010) for m in range(1, 13)}}
        falling = {"points": {k: -v for k, v in rising["points"].items()}}
        line = index.build(plan, {"x": rising, "y": falling}, "2009-12")
        self.assertEqual((line["value"][0], line["value"][-1], line["value"]), (0, 100, sorted(line["value"])))
        self.assertAlmostEqual(line["value"][60], 50, delta=5)  # smoothing makes the line trail by a few months
        self.assertEqual(line["value"], line["low"], "both factors say the same, so leaving one out changes nothing")

    def test_short_histories_wait_and_records_stand(self):
        plan = {"start": "2000-01", "least": 24, "factors": [{"id": "a", "name": "A", "asks": "?", "measures": [{"id": "x", "holds": True}, {"id": "new"}]}]}
        line = index.build(plan, {"x": {"points": {"2000-01": 1, "2003-01": 2}}, "new": {"points": {"2008-01": 1, "2008-06": 2}}}, "2009-12")
        self.assertEqual([w["id"] for w in line["waiting"]], ["new"])
        self.assertEqual(line["factors"][0]["measures"][0]["to"], "2009-12")

    def test_the_saved_line_is_current_and_inside_its_band(self):
        saved = self.data["index"]
        self.assertEqual(saved, json.loads(json.dumps(index.build(self.plan, self.data["series"], saved["months"][1]))), "run refresh.py: the saved index is old")
        self.assertTrue(all(low <= v <= high for low, v, high in zip(saved["low"], saved["value"], saved["high"])))
        self.assertAlmostEqual(sum(f["lift"] for f in saved["factors"]), saved["value"][-1] - saved["value"][-1 - index.RECENT], delta=1)

    def test_no_benchmark_and_no_murf_figure_feeds_the_line(self):
        used = {m["id"] for f in self.plan["factors"] for m in f["measures"]}
        self.assertFalse(used & self.data["boards"].keys())
        for key in used:
            self.assertNotIn("murf", json.dumps({k: v for k, v in self.data["series"][key].items() if k != "note"}).lower(), key)


class Stories(unittest.TestCase):
    data = build.load()

    def test_headlines_soften_when_the_data_turns(self):
        self.assertEqual(self.data["story"], json.loads(json.dumps(story.Story(self.data).tell())), "run refresh.py: the saved story is old")
        turned = copy.deepcopy(self.data)
        turned["index"]["high"] = [100] * len(turned["index"]["high"])
        told = story.Story(turned).tell()
        self.assertIn("index", told["softened"])
        self.assertEqual(told["chapters"][0]["title"], "How fast is voice AI changing?")

    def test_correlation(self):
        self.assertAlmostEqual(story.rank_correlation([(1, 10), (2, 20), (3, 40)]), 1)
        self.assertAlmostEqual(story.rank_correlation([(1, 3), (1, 3), (2, 2), (3, 1)]), -1)

    def test_every_chart_named_in_the_story_exists(self):
        known = self.data["boards"].keys() | self.data["series"].keys()
        for chapter in self.data["story"]["chapters"]:
            named = [c["id"] for c in chapter["charts"] if "id" in c] + [r["id"] for c in chapter["charts"] for r in c.get("rows", []) if "id" in r] + [u[1:] for _, u in chapter["sources"] if u.startswith("#")]
            self.assertLessEqual(set(named), known, chapter["id"])
        self.assertLessEqual({d[2] for r in self.data["story"]["decisions"] for d in r["do"] if d[2]}, known)

    def test_murf_is_only_named_where_it_is_declared(self):
        """Murf powers the site, so the story may not single it out. It may only appear as any other maker does, tied for a lead."""
        for chapter in self.data["story"]["chapters"]:
            self.assertNotIn("Murf", " ".join(chapter["text"] + chapter["so"] + [chapter["title"]]))
        self.assertIn("Murf powers this site", self.data["story"]["hero"]["note"])


class Regions(unittest.TestCase):
    data = build.load()["regions"]

    def test_three_regions_make_the_world(self):
        for segment, points in self.data["rows"]["world"]["downloads"].items():
            month = self.data["month"]
            self.assertAlmostEqual(sum(self.data["rows"][r]["downloads"][segment][month] for r in ("amer", "emea", "apac")) / points[month], 1, delta=.01, msg=segment)

    def test_every_region_is_measured_and_every_fact_has_a_source(self):
        self.assertEqual({r["id"] for r in self.data["regions"]}, self.data["rows"].keys())
        build.check_regions(build.definitions("regions.json"))


class Pages(unittest.TestCase):
    data, site = build.load(), build.ROOT / "site"

    def test_the_page_holds_the_story_without_scripts(self):
        text = unescape((self.site / "index.html").read_text(encoding="utf-8"))
        for passage in voice.passages(self.data["story"]):
            for sentence in re.split(r"(?<=\.) ", passage):
                self.assertIn(sentence.rstrip("."), text)

    def test_search_engines_get_valid_data(self):
        text = (self.site / "index.html").read_text(encoding="utf-8")
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)[1])["@graph"]
        self.assertEqual([g["@type"] for g in graph], ["WebSite", "Dataset"])
        self.assertEqual(graph[1]["dateModified"], self.data["checked"])
        for name in ("canonical", "og:image", "twitter:card", 'name="description"'):
            self.assertIn(name, text)
        self.assertTrue((self.site / "card.png").exists())
        for name in ("rankings.html", "about.html"):
            self.assertIn(page.SITE + name, (self.site / "sitemap.xml").read_text(encoding="utf-8"))
        ranked = (self.site / "rankings.html").read_text(encoding="utf-8")
        self.assertEqual(ranked.count("<section id="), len(self.data["boards"]))

    def test_filling_twice_changes_nothing(self):
        self.assertEqual(page.fill("<!--a-->old<!--/a-->", "a", "new"), page.fill(page.fill("<!--a-->old<!--/a-->", "a", "new"), "a", "new"))
        with self.assertRaises(ValueError):
            page.fill("no markers", "a", "new")


class Voice(unittest.TestCase):
    def test_clips_match_their_files_and_nothing_old_is_left(self):
        saved, wanted = voice.clips()["clips"], set(voice.passages(build.load()["story"]))
        self.assertEqual({p.name for p in voice.AUDIO.glob("*.mp3")}, {clip[0] for clip in saved.values()})
        self.assertLessEqual(saved.keys(), wanted, "run narrate.py: some clips are no longer said")

    def test_a_wrong_reading_is_noticed(self):
        script = "The typical service settles its transcript in 123 milliseconds."
        self.assertGreater(voice.closeness(script, "the typical service settles its transcript in one hundred twenty three milliseconds"), .7)
        self.assertLess(voice.closeness(script, "a television behind the caller"), .4)
        self.assertEqual(voice.spoken("On τ³-Voice"), "On Tau Voice.")

    def test_every_word_has_its_time(self):
        said = [("from", 0, .3), ("fifty", .3, .6), ("seven", .6, .9), ("to", .9, 1), ("one", 1, 1.2), ("hundred", 1.2, 1.6), ("points.", 1.6, 2)]
        self.assertEqual(voice.timing("From 57 to 100 points.", said), [0, 30, 90, 100, 160])
        self.assertEqual(voice.timing("From 57 to 100 points, unheard.", said), [0, 30, 90, 100, 160, 160])
        saved = voice.clips()
        for text, (_, end, starts) in saved["clips"].items():
            self.assertEqual(len(starts), len(text.split()), text)
            self.assertEqual(starts, sorted(starts), text)
            self.assertLessEqual(starts[-1], 100 * end, text)
        if saved["heard"]:
            self.assertIn(saved["heard"]["of"], saved["clips"])

    def test_no_key_no_call(self):
        saved = voice.os.environ.pop("MURF_API_KEY", None)
        try:
            with self.assertRaises(voice.VoiceError):
                voice.say("Hello.")
        finally:
            if saved:
                voice.os.environ["MURF_API_KEY"] = saved


if __name__ == "__main__":
    unittest.main()
