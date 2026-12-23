"""Run with: python -m unittest discover tests"""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from import_treks import FIELDS, new_document, plan


def trek(uid, **extra):
    return {**dict.fromkeys(FIELDS), "uid": uid, "title": uid, "offers": [], **extra}


class Plan(unittest.TestCase):
    def test_changes_only_what_the_file_knows_better(self):
        live = [
            {"uid": "a", "title": "a", "distance": 0, "description": "live text", "uuid": "1", "status": "active"},
            {"uid": "same", "title": "same", "uuid": "2", "status": "active"},
            {"uid": "copy-of-a", "title": "A", "uuid": "3", "status": "active"},
            {"uid": "old-copy", "title": "A", "uuid": "4", "status": "archived"},
            {"uid": "baraadsar-lake-trek", "title": "baraadsar-lake-trek", "itinerary": {"stops": [1]}, "uuid": "5"},
            {"uid": "", "title": "guide trail"}, {"title": "guide trail"},
        ]
        new, updates, archive = plan(
            [trek("a", distance=40, offers=["x:a"]), trek("same"), trek("baraadsar-lake-trek"), trek("b")],
            {"copy-of-a": "a", "old-copy": "a", "provider-slug": "a"}, live)
        self.assertEqual([t["uid"] for t in new], ["b"])
        # The blank description in the file does not wipe the live one
        self.assertEqual(updates, {"a": {"distance": 40, "offers": ["x:a"]}, "baraadsar-lake-trek": {"itinerary": None}})
        self.assertEqual(archive, ["copy-of-a"])

    def test_stops_on_a_repeated_uid(self):
        with self.assertRaises(ValueError):
            plan([], {}, [{"uid": "a"}, {"uid": "a"}])

    def test_new_treks_are_drafts(self):
        doc = new_document(trek("b", title="Mt. Deo Tibba (Peak)"), datetime(2026, 1, 1))
        self.assertEqual(doc["status"], "draft")
        self.assertEqual(doc["slug"], f"mt-deo-tibba-peak-{doc['uuid'][:6]}")


if __name__ == "__main__":
    unittest.main()
