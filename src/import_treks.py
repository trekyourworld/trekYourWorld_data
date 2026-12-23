"""Send data/treks.json and data/offers.json to MongoDB.

    export DB_URI=... DB_NAME=...
    python src/import_treks.py             preview: lists every change, writes nothing
    python src/import_treks.py --apply N   writes, only if there are still exactly N changes

- Live treks are matched by uid. They keep their uuid, slug and status, and a blank in the file never
  replaces a live value.
- New treks are added as drafts, which the site hides.
- Another name for a trek (a uid in src/trek_matches.json) is archived.
- Nothing is deleted, and it is safe to run again.
"""
import argparse
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ("title", "description", "location", "elevation", "duration", "distance", "difficulty", "type", "tags",
          "bestTimeToTarget", "itinerary")
# Live itineraries known to be wrong: cleared even though the file has none to put in their place
WRONG_ITINERARY = {"baraadsar-lake-trek"}
# Collections that point at a trek through mountain_id
ACTIVITY = ("bookmarks", "reviews", "community_photos", "bookings")


def plan(treks, matches, live):
    """Compare the file with the live treks. Return (new treks, {live uid: fields to set}, uids to archive)."""
    by_uid = {}
    for doc in live:
        if doc.get("uid"):  # trails sent in by guides have none
            if doc["uid"] in by_uid:
                raise ValueError(f"two live treks have the uid {doc['uid']}")
            by_uid[doc["uid"]] = doc

    new, updates = [], {}
    for trek in treks:
        doc = by_uid.get(trek["uid"])
        if doc is None:
            new.append(trek)
            continue
        change = {f: trek[f] for f in FIELDS if trek[f] and trek[f] != doc.get(f)}
        if trek["uid"] in WRONG_ITINERARY and not trek["itinerary"] and doc.get("itinerary"):
            change["itinerary"] = None
        if trek["offers"] != (doc.get("offers") or []):
            change["offers"] = trek["offers"]
        if change:
            updates[trek["uid"]] = change
    archive = [uid for uid in matches if uid in by_uid and by_uid[uid].get("status") != "archived"]
    return new, updates, archive


def new_document(trek, now):
    _uuid = str(uuid.uuid4())
    slug = re.sub("[^a-z0-9]+", "-", trek["title"].lower()).strip("-")
    return {**trek, "uuid": _uuid, "slug": f"{slug}-{_uuid[:6]}", "status": "draft", "created_at": now, "updated_at": now}


def short(value):
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= 60 else text[:57] + "..."


def main(db, expected):
    def load(path):
        return json.loads((ROOT / path).read_text("utf-8"))

    treks, offers, matches = load("data/treks.json")["data"], load("data/offers.json")["data"], load("src/trek_matches.json")
    if {i for t in treks for i in t["offers"]} != {o["_id"] for o in offers}:
        sys.exit("treks.json and offers.json do not match. Run src/parse_xlsx.py again.")

    mountains = db["mountains_data"]
    live = list(mountains.find())
    if not live:
        sys.exit(f"{db.name}.mountains_data is empty. Is DB_NAME right?")
    new, updates, archive = plan(treks, matches, live)
    live = {doc.get("uid"): doc for doc in live}
    stored = {o["_id"]: o for o in db["trek_offers"].find()}
    offers = [o for o in offers if o != stored.get(o["_id"])]

    for uid, change in updates.items():
        for field, value in change.items():
            print(f"update   {uid}: {field} {short(live[uid].get(field))} -> {short(value)}")
    for trek in new:
        print(f"new      {trek['uid']} (draft)")
    for uid in archive:
        print(f"archive  {uid}, same trek as {matches[uid]}")
    total = len(updates) + len(new) + len(archive) + len(offers)
    print(f"\n{db.name}: {len(updates)} treks to update, {len(new)} new drafts, {len(archive)} to archive, "
          f"{len(offers)} offers to save. {total} changes.")

    attached = [f"{name} for {uid}" for uid in archive for name in ACTIVITY
                if db[name].count_documents({"mountain_id": live[uid]["uuid"]})]
    if attached:
        sys.exit("Stopped: users have " + ", ".join(attached) + ". Move them to the trek that stays first.")
    if expected is None:
        print(f"Nothing was written. To write this, run again with --apply {total}")
        return
    if expected != total:
        sys.exit(f"Stopped, nothing was written: expected {expected} changes, found {total}. Preview again.")

    # Offers go first, so a trek never links to one that is missing. If a run is cut short, run it again.
    now = datetime.now(timezone.utc)
    for offer in offers:
        db["trek_offers"].replace_one({"_id": offer["_id"]}, offer, upsert=True)
    for trek in new:
        mountains.update_one({"uid": trek["uid"]}, {"$setOnInsert": new_document(trek, now)}, upsert=True)
    for uid, change in updates.items():
        mountains.update_one({"uid": uid}, {"$set": {**change, "updated_at": now}})
    for uid in archive:
        mountains.update_one({"uid": uid}, {"$set": {"status": "archived", "deleted_at": now, "updated_at": now}})
    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Send our treks and offers to MongoDB. Previews unless --apply is given.")
    parser.add_argument("--apply", type=int, metavar="N", help="write, if there are exactly N changes")
    args = parser.parse_args()
    if not os.environ.get("DB_URI") or not os.environ.get("DB_NAME"):
        sys.exit("Set DB_URI and DB_NAME first.")

    from pymongo import MongoClient  # here, so the tests run without it
    main(MongoClient(os.environ["DB_URI"])[os.environ["DB_NAME"]], args.apply)
