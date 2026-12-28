"""Run with: python -m unittest discover tests"""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import import_treks
from import_treks import FIELDS, activity_type, lowest_price, new_document, plan, set_pins


def trek(uid, **extra):
    return {**dict.fromkeys(FIELDS), "uid": uid, "title": uid, "offers": [], "nights": [], "nights_source": "", "pin": None, **extra}


def offer(_id, rupees, running=None, seen_on="2026-12-22"):
    return {"_id": _id, "running": running, "price": rupees and {"amount_minor": rupees * 100, "gst_pct": 5, "seen_on": seen_on}}


class Plan(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, import_treks, "CORRECTIONS", import_treks.CORRECTIONS)
        import_treks.CORRECTIONS = {"wrong": {"itinerary", "elevation"}}

    def test_fills_blanks_and_keeps_site_edits(self):
        live = [
            {"uid": "a", "title": "a", "distance": 0, "description": "edited on the site", "uuid": "1", "status": "active"},
            {"uid": "same", "title": "same", "uuid": "2", "status": "active"},
            {"uid": "copy-of-a", "title": "A", "uuid": "3", "status": "active"},
            {"uid": "old-copy", "title": "A", "uuid": "4", "status": "archived"},
            {"uid": "wrong", "title": "wrong", "itinerary": {"stops": [1]}, "elevation": 1, "uuid": "5"},
            {"uid": "closed", "title": "closed", "offers": ["x:c"], "cost_minor_units": 500, "uuid": "6"},
            {"uid": "rechecked", "title": "rechecked", "offers": ["x:r"], "cost_minor_units": 10500, "price_seen_on": "2026-10-01"},
            {"uid": "", "title": "guide trail"}, {"title": "guide trail"},
        ]
        new, updates, archive = plan(
            [trek("a", distance=40, description="file text", offers=["x:a", "y:a"]), trek("same"),
             trek("wrong", elevation=2), trek("closed", offers=["x:c"]), trek("b"), trek("rechecked", offers=["x:r"])],
            [offer("x:a", 1000), offer("y:a", 900), offer("x:c", 100, running=False), offer("x:r", 100)],
            {"copy-of-a": "a", "old-copy": "a", "provider-slug": "a"}, live)
        self.assertEqual([t["uid"] for t in new], ["b"])
        self.assertEqual(updates, {
            "a": {"distance": 40, "offers": ["x:a", "y:a"], "cost_minor_units": 94500, "currency": "INR",
                  "price_seen_on": "2026-12-22"},
            "wrong": {"itinerary": None, "elevation": 2},
            "closed": {"cost_minor_units": 0, "currency": "INR", "price_seen_on": ""},  # an old price does not stay behind
            "rechecked": {"cost_minor_units": 10500, "currency": "INR", "price_seen_on": "2026-12-22"},
        })
        self.assertEqual(archive, ["copy-of-a"])

    def test_nights_always_follow_the_file(self):
        old, new = [{"place": "A", "height_m": 1, "day": "walk"}], [{"place": "B", "height_m": None, "day": ""}]
        live = [{"uid": "same", "nights": old, "nights_source": "notes"}, {"uid": "changed", "nights": old, "nights_source": "notes"},
                {"uid": "gone", "nights": old, "nights_source": "notes"}, {"uid": "never"}]
        _, updates, _ = plan([trek("same", nights=old, nights_source="notes"), trek("changed", nights=new, nights_source="notes"),
                              trek("gone"), trek("never")], [], {}, [{"title": d["uid"], **d} for d in live])
        self.assertEqual(updates, {"changed": {"nights": new}, "gone": {"nights": [], "nights_source": ""}})

    def test_pins_always_follow_the_file(self):
        treks = [trek(uid) for uid in ("same", "moved", "added", "removed", "never", "none")]
        a, b = {"place": "A", "lat": 31.02, "lon": 78.17}, {"place": "B", "lat": -8.41, "lon": 116.45}
        set_pins(treks, {"same": {**a, "osm": "node/1"}, "moved": {**b, "osm": "node/2"}, "added": {**a, "osm": "node/1"},
                         "none": {"none": "a cycling tour"}})
        live = [{"uid": "same", "pin": a}, {"uid": "moved", "pin": a}, {"uid": "added"}, {"uid": "removed", "pin": a},
                {"uid": "never"}, {"uid": "none", "pin": None}]
        _, updates, _ = plan(treks, [], {}, [{"title": d["uid"], **d} for d in live])
        self.assertEqual(updates, {"moved": {"pin": b}, "added": {"pin": a}, "removed": {"pin": None}})

    def test_stops_on_a_wrong_pin(self):
        for pins in ({"unknown": {"none": ""}}, {"a": {"place": "A", "lat": 91, "lon": 0}}, {"a": {"place": "", "lat": 1, "lon": 1}}):
            with self.assertRaises(ValueError):
                set_pins([trek("a")], pins)

    def test_activity_type(self):
        self.assertEqual([activity_type(t) for t in (["mountain", "expedition"], ["trek"], [])], ["peak", "trek", ""])

    def test_stops_on_a_repeated_uid(self):
        with self.assertRaises(ValueError):
            plan([], [], {}, [{"uid": "a"}, {"uid": "a"}])

    def test_lowest_price(self):
        self.assertEqual(lowest_price([]), (0, ""))
        self.assertEqual(lowest_price([offer("a", None), offer("b", 10, running=False)]), (0, ""))
        self.assertEqual(lowest_price([offer("a", 13250, seen_on="2026-10-01"), offer("b", 14450, running=True)]), (1391250, "2026-10-01"))
        self.assertEqual(lowest_price([{"running": None, "price": {"amount_minor": 1010, "gst_pct": 5, "seen_on": "2026-12-22"}}])[0], 1061)

    def test_new_treks_are_drafts(self):
        doc = new_document(trek("b", title="Mt. Deo Tibba (Peak)"), datetime(2026, 1, 1))
        self.assertEqual(doc["status"], "draft")
        self.assertEqual(doc["slug"], f"mt-deo-tibba-peak-{doc['uuid'][:6]}")


if __name__ == "__main__":
    unittest.main()
