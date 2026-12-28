"""Run with: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from nights import FT, from_notes, from_route, load, nights_for, trim, whole


def route(*titles):
    return [{"day": i, "title": t} for i, t in enumerate(titles, 1)]


def short(nights):
    return [(n["place"], n["height_m"], n["day"]) for n in nights]


class Nights(unittest.TestCase):
    def test_reads_a_route(self):
        self.assertEqual(short(from_route(trim(route(
            "Drive to Pantwari & trek to Mandir (2,325 m)",
            "Mandir (2325M) to Tibba Summit (3022 M) & back to campsite",
            "Rest day at Mandir",
            "Mandir to Lake Camp (10,000 ft) via High Pass (4,100M)",
            "Lake Camp to Road Head (1,400M)",
            "Road Head to Dehradun",
            "Buffer Day")))),
            [("Mandir", 2325, "walk"), ("Mandir", 2325, "walk"), ("Mandir", 2325, "rest"), ("Lake Camp", 3048, "walk"),
             ("Road Head", 1400, "")])  # 1,648 m down without a word on how: a person decides

    def test_reads_our_notes_in_feet(self):
        self.assertEqual(short(from_notes([
            {"title": "Manali to Jobra", "description": "Scenic drive.", "current_elevation": 9800},
            {"title": "Move to Summit Camp", "current_elevation": 0}])), [("Jobra", 2987, "drive"), ("Summit Camp", None, "walk")])

    def test_refuses_routes_it_cannot_trust(self):
        self.assertFalse(whole([{"day": 1}, {"day": 9}]))  # the nights between are missing
        trek = {"uid": "a", "elevation": 10000, "duration": 2, "offers": [], "itinerary": {"stops": [
            {"day": 1, "title": "A to B", "current_elevation": 12000}, {"day": 2, "title": "B to A", "current_elevation": 1}]}}
        self.assertEqual(nights_for(trek, {}, {}), ([], ""))  # a night above the highest point
        trek["elevation"] = 12000
        nights, source = nights_for(trek, {}, {"a": {"1": {"title": "A to B", "type": "drive"}}})
        self.assertEqual((source, nights[0]["day"]), ("notes", "drive"))
        self.assertEqual(nights_for({**trek, "duration": 1}, {}, {}), ([], ""))  # a night more than the trek has


class Data(unittest.TestCase):
    """Checks on the real files."""

    def test_heights_make_sense(self):
        offers, used = {o["_id"]: o for o in load("data/offers.json")["data"]}, 0
        for trek in load("data/treks.json")["data"]:
            stops = (trek["itinerary"] or {}).get("stops") or []
            highest = max((s.get("current_elevation") or 0 for s in stops), default=0)
            if highest and trek["elevation"]:
                self.assertGreaterEqual(highest * 2, trek["elevation"], f"{trek['uid']}: daily heights in metres, not feet?")
            nights, _ = nights_for(trek, offers, load("data/day_types.json"))
            used += bool(nights)
            for night in nights:
                self.assertTrue(night["place"], trek["uid"])
                self.assertIn(night["day"], ("walk", "drive", "rest", ""), trek["uid"])
                if night["height_m"] and trek["elevation"]:
                    self.assertLessEqual(night["height_m"], round(trek["elevation"] * FT), trek["uid"])
        self.assertGreater(used, 95)


if __name__ == "__main__":
    unittest.main()
