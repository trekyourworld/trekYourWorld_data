"""Work out where each night of a trek is spent, how high that is, and how the day before it was spent.

    python src/nights.py    adds the days it cannot tell apart to data/day_types.json, for a person to fill in

import_treks.py calls nights_for, so the site always follows the routes in data/.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAY_TYPES = ROOT / "data/day_types.json"
FT = 0.3048
# Only Bikat writes heights in its day titles
ROUTE_WITH_HEIGHTS = "bikat-adventures:"

HEIGHT = re.compile(r"\(\s*([\d,]{3,6})\s*(m|ft|feet|mts?|mtrs?)\.?\s*\)", re.I)
SPARE = re.compile(r"\b(buffer|reserve|contingency|extra) day\b|\bdepart(ure)?\b", re.I)
REST = re.compile(r"\b(contingency|reserve|buffer|rest|acclimati[sz]ation|acclimati[sz]e|leisure)\b", re.I)
DRIVE = re.compile(r"\b(drive|driving|bus|flight|fly|train|transfer|arrive|arrival|reach|report(ing)?|make your way)\b", re.I)
WALK = re.compile(r"\b(trek|trekking|hike|walk|climb|ascend|ascent|descend|descent|summit|cross|crossing)\b", re.I)
# A day between two places this far apart in height, without a word on how, may be a drive
BIG_CHANGE_M = 1200


def metres(text):
    """The heights written in a text, in metres."""
    return [round(int(n.replace(",", "")) * (1 if unit.lower().startswith("m") else FT)) for n, unit in HEIGHT.findall(text)]


def destination(title):
    """The part of a day title that names where the day ends."""
    title = re.sub(r"\(\s*[\d,]+\s*-\s*[\d,]+\s*\w+\s*\)", "", title)  # a range of heights: not one we can draw
    title = re.sub(r"\s*-\s*\d+\s*kms?\b[^.]*", "", title, flags=re.I)
    title = re.sub(r"-\s*\(", " (", title)
    title = next((t for t in title.split(". ")[:0:-1] if HEIGHT.search(t)), title)
    back = re.split(r"\b(?:back|return|descend|descent|down) to\b", title, flags=re.I)
    if len(back) > 1:
        title = back[-1]
    title = re.split(r"\b(?:via|through)\b|\. | & back\b| and back\b| and return\b|, visit\b| and explore\b", title, flags=re.I)[0]
    return re.split(r"\bto\b|\s*[-–—]\s+|→", title, flags=re.I)[-1]


def place(text):
    text = HEIGHT.sub("", text)
    text = re.sub(r"\([^)]*\)|\bat \d.*", "", text)
    text = re.sub(r"^.*\b(?:arrive|arrival|reach|rest|day|acclimati[sz]ation|way|explore|stay|halt|camp|practice)\s+(?:in|at|to)\s+", "", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip(" .,:;-–!&(")


# Days that end where the night before was spent
STAYS = re.compile(r"^\W*(explore|training|summit(?! camp)|establish|climb|day \d|expedition|camp ?site$)"
                   r"|\b(rest|acclimati[sz]\w+|contingency|reserve|buffer)\b", re.I)
ROUND_TRIP = re.compile(r"\b(load ferry|(and|&) (back|return)\W*$)", re.I)


def where(title, before):
    """The place a day ends. before: the night before, if any."""
    end = destination(title)
    if before and (STAYS.search(end) or STAYS.search(title) and not re.search(r"\b(to|at)\b", title)
                   or ROUND_TRIP.search(title)):
        return before["place"]
    return place(end)


def key(name):
    return re.sub(r"[^a-z]+", " ", name.lower().replace("camp", "")).strip()


def day_type(title, change=None, first=False):
    """walk, drive or rest, or "" when the title does not settle it."""
    if REST.match(title.strip()):
        return "rest"
    if WALK.search(title):
        return "walk"
    if REST.search(title) and not re.search(r"\b(drive|arrive)\b", title, re.I):
        return "rest"
    if DRIVE.search(title):
        return "drive"
    # The first day is often the journey to the start
    return "" if first or change and abs(change) >= BIG_CHANGE_M else "walk"


def from_route(days):
    """Nights from a provider's day titles."""
    known = {}  # a height given on one day also holds for the same place on another
    for d in days:
        for name, n, unit in re.findall(r"([A-Za-z' ]+?)\s*(\(\s*[\d,]{3,6}\s*)((?:m|ft|feet|mts?|mtrs?)\.?\s*\))", d["title"], re.I):
            name = re.split(r"\b(?:to|via|at|in|from|and)\b", name, flags=re.I)[-1]
            known.setdefault(key(name), metres(n + unit)[0])
    nights, previous = [], None
    for d in days:
        name = where(d["title"], nights and nights[-1])
        same = nights and name == nights[-1]["place"]
        height = nights[-1]["height_m"] if same else (metres(destination(d["title"])) or [known.get(key(name))])[-1]
        change = height - previous if height and previous else None
        nights.append({"place": name, "height_m": height, "day": day_type(d["title"], change, first=not nights)})
        previous = height or previous
    return nights


def from_notes(stops):
    """Nights from our own itinerary, whose heights are in feet."""
    nights, previous = [], None
    for s in stops:
        height = round(s["current_elevation"] * FT) if s.get("current_elevation") else None
        change = height - previous if height and previous else None
        day = day_type(s["title"], change, first=not nights) or day_type(s.get("description") or "", first=True)
        nights.append({"place": where(s["title"], nights and nights[-1]), "height_m": height, "day": day})
        previous = height or previous
    return nights


def usable(nights, highest_m):
    """At least half the heights are known, and none is above the highest point."""
    heights = [n["height_m"] for n in nights if n["height_m"]]
    return bool(heights) and len(heights) * 2 >= len(nights) and (not highest_m or max(heights) <= highest_m)


def trim(days):
    """Drop spare days at the end, then the day of departure: neither ends with a night on the trek."""
    days = list(days)
    while days and SPARE.search(days[-1]["title"]):
        days.pop()
    return days[:-1]


def whole(days):
    """False when the day numbers skip some, as in expedition plans: the nights between would go missing."""
    return bool(days) and [d["day"] for d in days] == list(range(1, len(days) + 1))


def nights_for(trek, offers, answers):
    """Return (nights, source), or ([], "") without usable heights. answers: {source id: {day: type}}."""
    highest_m = trek["elevation"] and round(trek["elevation"] * FT)
    stops = (trek["itinerary"] or {}).get("stops") or []
    options = [(i, offers[i]["provider"], offers[i]["itinerary"], from_route)
               for i in trek["offers"] if i.startswith(ROUTE_WITH_HEIGHTS)]
    options.append((trek["uid"], "notes", stops, from_notes))
    for source_id, source, days, read in options:
        nights = read(trim(days)) if whole(days) else []
        if source == "notes" and trek["duration"] and len(nights) >= trek["duration"]:
            continue  # our notes describe a longer route than the trek we list
        if usable(nights, highest_m):
            for day, answer in answers.get(source_id, {}).items():
                nights[int(day) - 1]["day"] = answer["type"]
            return nights, source
    return [], ""


def load(path):
    return json.loads((ROOT / path).read_text("utf-8"))


def main():
    offers = {o["_id"]: o for o in load("data/offers.json")["data"]}
    answers = load("data/day_types.json") if DAY_TYPES.exists() else {}
    asked, used = {}, 0
    for trek in load("data/treks.json")["data"]:
        nights, source = nights_for(trek, offers, {})
        used += bool(nights)
        source_id = trek["uid"] if source == "notes" else next((i for i in trek["offers"] if i.startswith(ROUTE_WITH_HEIGHTS)), None)
        days = trek["itinerary"]["stops"] if source == "notes" else offers[source_id]["itinerary"] if source else []
        for number, (night, day) in enumerate(zip(nights, days), 1):
            if not night["day"]:
                old = answers.get(source_id, {}).get(str(number), {})
                kept = old.get("type", "") if old.get("title") == day["title"] else ""
                asked.setdefault(source_id, {})[str(number)] = {"title": day["title"], "type": kept}
    DAY_TYPES.write_text(json.dumps(asked, ensure_ascii=False, indent=4) + "\n", "utf-8")
    blank = sum(not d["type"] for days in asked.values() for d in days.values())
    print(f"{used} treks have night heights. {blank} days still need walk, drive or rest in data/day_types.json")


if __name__ == "__main__":
    main()
