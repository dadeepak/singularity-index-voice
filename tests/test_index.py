import copy
import json
import re
import unittest
from datetime import date

from voiceindex import build, digest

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


class Digest(unittest.TestCase):
    def test_directory_covers_every_platform(self):
        build.check_platforms(build.definitions("platforms.json"))
        with self.assertRaises(ValueError):
            build.check_platforms([])

    def test_reports_new_leader_and_murf_move(self):
        board = {"title": "T", "platform": "P", "unit": "ms", "history": [
            {"date": "2026-01-01", "n": 9, "leader": "a", "leader_value": 50, "murf": "F", "murf_rank": 4, "murf_value": 90},
            {"date": "2026-03-01", "n": 10, "leader": "b", "leader_value": 40, "murf": "F", "murf_rank": 2, "murf_value": 60}]}
        lines = digest.board_changes({"x": board}, date(2026, 3, 5))[0]["changes"]
        self.assertEqual(lines, ["New leader: b (40 ms), was a (50 ms).", "Murf: 2 of 10, was 4 of 9."])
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


if __name__ == "__main__":
    unittest.main()
