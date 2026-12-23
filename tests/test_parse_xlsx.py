"""Run with: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from parse_xlsx import build


def row(site, slug, **extra):
    return {"Site": site, "Slug": slug, "Name": slug, "Price": "", "Gst pct": "", "Price seen on": "", "Price note": "",
            "Running": "", "Days": "5", "Grade": "Easy", "Altitude ft": "", "Distance km": "", "Region": "", "Url": "u", **extra}


class Build(unittest.TestCase):
    def test_links_each_trek_to_its_offers(self):
        treks, offers = build({
            "Treks": [
                row("Site A", "hampta-pass-trek", Price="9500", **{"Gst pct": "5", "Price seen on": "2026-12-22", "Distance km": "35"}),
                row("Site B", "Hampta-Pass"),
                row("Site A", "brand-new", Region="Ladakh"),
            ],
            "Itineraries": [{"Site": "Site A", "Slug": "hampta-pass-trek", "Day": d, "Title": f"day {d}"} for d in ("10", "2")],
            "Price history": [],
        }, known={"hampta-pass": {"uid": "hampta-pass", "title": "Hampta Pass Trek", "duration": 6, "distance": ""},
                  "k2": {"uid": "k2", "title": "K2", "image": "k2.jpg"}, "hampta-duplicate": {"uid": "hampta-duplicate", "title": "Hampta"}},
            matches={"hampta-pass-trek": "hampta-pass", "hampta-duplicate": "hampta-pass"})

        hampta, no_provider, new = treks  # the duplicate is not a trek of its own
        self.assertEqual((no_provider["uid"], no_provider["offers"], no_provider["image"]), ("k2", [], "k2.jpg"))
        self.assertEqual(hampta["offers"], ["site-a:hampta-pass-trek", "site-b:Hampta-Pass"])
        self.assertEqual([o["_id"] for o in offers], hampta["offers"] + new["offers"])
        # Our own values win; the sheet only fills gaps
        self.assertEqual((hampta["title"], hampta["duration"], hampta["distance"]), ("Hampta Pass Trek", 6, 35))
        self.assertEqual((new["uid"], new["location"], new["duration"]), ("brand-new", "Ladakh", 5))

        a, b, _ = offers
        self.assertEqual(a["price"], {"amount_minor": 950000, "gst_pct": 5, "currency": "INR", "seen_on": "2026-12-22"})
        self.assertEqual([stop["day"] for stop in a["itinerary"]], [2, 10])
        self.assertIsNone(b["price"])
        self.assertIsNone(b["running"])

    def test_rejects_bad_rows(self):
        def run(*treks, itineraries=()):
            return build({"Treks": treks, "Itineraries": itineraries, "Price history": []}, {}, {})
        with self.assertRaises(ValueError):
            run(row("A", "x"), row("A", "x"))
        with self.assertRaises(ValueError):
            run(row("A", "x"), itineraries=[{"Site": "A", "Slug": "typo", "Day": "1", "Title": ""}])


if __name__ == "__main__":
    unittest.main()
