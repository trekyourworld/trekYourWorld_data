"""Update our treks, and the offers linked to them, from the provider spreadsheet.

    python src/parse_xlsx.py assets/treks_22_12_2026.xlsx

  data/treks.json   the master list, one object per unique trek. Safe to edit by hand: a run adds
                    new treks, fills blanks and relinks "offers", but keeps every value already there.
                    "offers" lists the _id of each offer, and is empty if no provider in the sheet runs it
  data/offers.json  one object per provider page: price, booking link, itinerary.
                    Do not edit: every run rebuilds it from the sheet
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

DIFFICULTY = {
    "Easy": ["easy"],
    "Easy to moderate": ["easy", "moderate"],
    "Moderate": ["moderate"],
    "Moderate to difficult": ["moderate", "difficult"],
    "Difficult": ["difficult"],
    "Challenging": ["challenging"],
    "Pro": ["extreme"],
}
RUNNING = {"yes": True, "no": False, "": None}


def read_xlsx(path):
    """Return {sheet name: [row as {column heading: text}]}. Empty cells are ""."""
    with zipfile.ZipFile(path) as book:
        def xml(name):
            return ET.fromstring(book.read(name))

        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            shared = ["".join(t.text or "" for t in item.iter(NS + "t")) for item in xml("xl/sharedStrings.xml")]
        targets = {rel.get("Id"): rel.get("Target") for rel in xml("xl/_rels/workbook.xml.rels")}

        def text(cell):
            if cell.get("t") == "inlineStr":
                return "".join(t.text or "" for t in cell.iter(NS + "t")).strip()
            value = cell.findtext(NS + "v") or ""
            return (shared[int(value)] if cell.get("t") == "s" else value).strip()

        sheets = {}
        for sheet in xml("xl/workbook.xml").iter(NS + "sheet"):
            target = targets[sheet.get(REL_ID)].lstrip("/")
            rows = [
                {re.match("[A-Z]+", cell.get("r")).group(): text(cell) for cell in row.iter(NS + "c")}
                for row in xml(target if target.startswith("xl/") else f"xl/{target}").iter(NS + "row")
            ]
            headings = rows[0] if rows else {}
            sheets[sheet.get("name")] = [{name: row.get(col, "") for col, name in headings.items()} for row in rows[1:]]
        return sheets


def number(text):
    return int(float(text)) if text else None


def price(row, seen_on):
    if not row["Price"]:
        return None
    return {
        "amount_minor": round(float(row["Price"]) * 100),  # paise, before GST
        "gst_pct": number(row["Gst pct"]),
        "currency": "INR",
        "seen_on": date.fromisoformat(seen_on).isoformat(),
    }


def offer_id(site, slug):
    # Built from the sheet, not random, so it stays the same on every run
    return f"{site.lower().replace(' ', '-')}:{slug}"


def build(sheets, known, matches):
    """Return (treks, offers). known: {uid: trek} from data/treks.json. matches: {provider slug: trek uid}."""
    known_uid = {uid.lower(): uid for uid in known}
    itineraries, history = defaultdict(list), defaultdict(list)
    for row in sheets["Itineraries"]:
        itineraries[row["Site"], row["Slug"]].append({"day": number(row["Day"]), "title": row["Title"]})
    for row in sheets["Price history"]:
        history[row["Site"], row["Slug"]].append(price(row, row["Date"]))

    # A matched uid is another name for a trek that is already here
    offers, trek_rows = {}, defaultdict(list, {uid: [] for uid in known if uid not in matches})
    for row in sheets["Treks"]:
        site, slug = key = row["Site"], row["Slug"]
        _id = offer_id(site, slug)
        if _id in offers:
            raise ValueError(f"{site} lists {slug} twice")
        offers[_id] = {
            "_id": _id,
            "provider": site,
            "provider_slug": slug,
            "name": row["Name"],
            "url": row["Url"],
            "running": RUNNING[row["Running"]],
            "days": number(row["Days"]),
            "difficulty": DIFFICULTY[row["Grade"]],
            "altitude_ft": number(row["Altitude ft"]),
            "distance_km": number(row["Distance km"]),
            "price": price(row, row["Price seen on"]),
            "price_note": row["Price note"] or None,
            "price_history": sorted(history.pop(key, []), key=lambda p: p["seen_on"]),
            "itinerary": sorted(itineraries.pop(key, []), key=lambda stop: stop["day"]),
        }
        trek_rows[matches.get(slug) or known_uid.get(slug.lower(), slug)].append((row["Region"], offers[_id]))
    if itineraries or history:
        raise ValueError(f"rows without a trek: {sorted({*itineraries, *history})}")

    treks = []
    for uid, rows in trek_rows.items():
        trek = known.get(uid, {})

        def pick(field, from_sheet, empty=None):
            """Our own value, else the first provider that gives one."""
            return trek.get(field) or next((v for v in from_sheet if v), empty)

        treks.append({
            **trek,
            "uid": uid,
            "title": pick("title", (o["name"] for _, o in rows)),
            "description": trek.get("description", ""),
            "location": pick("location", (region for region, _ in rows), ""),
            "elevation": pick("elevation", (o["altitude_ft"] for _, o in rows)),
            "duration": pick("duration", (o["days"] for _, o in rows)),
            "distance": pick("distance", (o["distance_km"] for _, o in rows)),
            "difficulty": pick("difficulty", (o["difficulty"] for _, o in rows)),
            "type": trek.get("type", []),
            "tags": trek.get("tags", []),
            "bestTimeToTarget": trek.get("bestTimeToTarget", []),
            "itinerary": trek.get("itinerary"),
            "offers": [o["_id"] for _, o in rows],
        })
    return treks, list(offers.values())


def main(xlsx):
    known = {t["uid"]: t for t in json.loads((ROOT / "data/treks.json").read_text("utf-8"))["data"]}
    matches = json.loads((ROOT / "src/trek_matches.json").read_text("utf-8"))
    treks, offers = build(read_xlsx(xlsx), known, matches)

    for name, items in (("treks", treks), ("offers", offers)):
        (ROOT / f"data/{name}.json").write_text(json.dumps({"data": items}, ensure_ascii=False, indent=4) + "\n", "utf-8")

    new = sorted(t["uid"] for t in treks if t["uid"] not in known)
    print(f"{len(treks)} treks and {len(offers)} offers written to data/")
    print(f"{sum(len(t['offers']) > 1 for t in treks)} treks have two or more offers, {sum(not t['offers'] for t in treks)} have none")
    print(f"{len(new)} new treks added. If one is a known trek under another name, add it to src/trek_matches.json and run again:")
    print("  " + "\n  ".join(new))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python src/parse_xlsx.py <file.xlsx>")
    main(sys.argv[1])
