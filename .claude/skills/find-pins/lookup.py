"""Look up place names in OpenStreetMap.

    python .claude/skills/find-pins/lookup.py "Goecha La" "Bhrigu Lake"
    python .claude/skills/find-pins/lookup.py < names.txt      one name a line

Prints each match: kind, height, coordinates, OpenStreetMap reference, address.
Follows https://operations.osmfoundation.org/policies/nominatim/: one request at a time, at most one a second,
and answers are kept in cache.json, so a name is never asked twice. Do not run it on a schedule or twice at once.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).with_name("cache.json")


def ask(name):
    query = urllib.parse.urlencode({"q": name, "format": "jsonv2", "limit": 10, "extratags": 1, "accept-language": "en"})
    request = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?{query}", headers={"User-Agent": "trek-pin-lookup/1.0"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return [{"kind": f"{m['category']}/{m['type']}", "ele": (m.get("extratags") or {}).get("ele"), "lat": round(float(m["lat"]), 5),
                 "lon": round(float(m["lon"]), 5), "osm": f"{m['osm_type']}/{m['osm_id']}", "address": m["display_name"]}
                for m in json.load(answer)]


def main():
    cache = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}
    for name in sys.argv[1:] or filter(None, map(str.strip, sys.stdin)):
        if name not in cache:
            time.sleep(1.1)
            cache[name] = ask(name)  # an error stops the run: asking on could get us blocked
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
        print(f"\n{name}" + ("" if cache[name] else ": not found"))
        for m in cache[name]:
            print(f"  {m['kind']}  ele={m['ele']}  {m['lat']},{m['lon']}  {m['osm']}  {m['address']}")


if __name__ == "__main__":
    main()
