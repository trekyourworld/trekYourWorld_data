---
name: find-pins
description: Find the OpenStreetMap coordinates of treks and peaks that have no entry in data/pins.json yet. Use after adding treks, or when asked for map pins or coordinates.
---

# Find map pins

Each trek gets one pin: the summit, pass, lake or meadow it is named after. The website shows it to first-time trekkers, so a wrong pin
is worse than none.

1. List the treks in `data/treks.json` whose `uid` is not in `data/pins.json`. Look up only those. If there are none, say so and stop.
2. For each, choose the landmark's own name, not the trek's title: "Goecha La", not "Goechala Trek". No landmark (a cycling tour, a course,
   a trail between many places) means no pin.
3. Put all names in one run of `python3 .claude/skills/find-pins/lookup.py "Name" "Other name"`. Never run it twice at once or on a
   schedule: OpenStreetMap's [usage policy](https://operations.osmfoundation.org/policies/nominatim/) allows small jobs only.
4. Not found? Try other spellings, then stop. Seen so far: Hamta for Hampta, Kalihen Jot for Kalihani Pass, Kedar Kantha in two words, "Tal", "Taal", "Sar" or "Tso" for
   Lake, "La", "Khal", "Ghati", "Gali" or "Jot" for Pass, "Kang Yatze" for Kang Yatse.
5. Take coordinates only from a match. Never from memory, another website or a guess between two places.
6. Mark each one:
   - **sure**: right kind of place, right region, one clear match, and near the trek's start and route in `data/treks.json`. When the pin is the
     trek's highest point, its height is also within 150 m of `elevation` (feet).
   - **unsure**: anything else, with the reason. The same name is often used twice: there is a Vasuki Tal near Kedarnath and one near Gangotri.
   - **none**: no single place, not found, or a disputed national border runs within 0.3 degrees (about 35 km), which the
     website's map can show (`REACH` in its `TrekMap.jsx`). Look at the map: near Gurez, the Line of Control is tagged as a state line. Give the reason.
7. Show the list with a link each, `https://www.openstreetmap.org/<osm>`, unsure ones first, and wait for approval.
8. Write the approved ones to `data/pins.json`, sorted by uid, then run `python3 -m unittest discover tests`:

   ```json
   "goechala": {"place": "Goecha La", "lat": 27.60835, "lon": 88.18594, "osm": "node/11694774373"},
   "manali-leh-cycle-expedition": {"none": "cycling tour, no single place"}
   ```

Do not run the import or touch the database. Say that `python src/import_treks.py` shows what would change.
