#!/usr/bin/env python3
"""Scrape every Cate School menu (all meal types) from the FLIK/Nutrislice API
into a compact data.json file the web app loads.

Usage: python3 scrape.py [start YYYY-MM-DD] [end YYYY-MM-DD]
"""
import json, re, sys, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://cate.api.flikisdining.com/menu/api/weeks/school/cate-school-high-school/menu-type/{m}/{y}/{mo:02d}/{d:02d}/"
MEALS = ["breakfast", "lunch", "dinner", "snack"]
NUTR = {"calories": "cal", "g_protein": "pro", "g_carbs": "carb", "g_fat": "fat",
        "g_sugar": "sug", "mg_sodium": "na", "g_fiber": "fib"}

start = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2024, 8, 1)
end = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date.today() + dt.timedelta(days=60)
start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # weeks start Sunday


def fetch(args):
    meal, day = args
    url = API.format(m=meal, y=day.year, mo=day.month, d=day.day)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return meal, json.load(r)
        except Exception as e:
            err = e
    print("FAILED", url, err, file=sys.stderr)
    return meal, {"days": []}


jobs = []
d = start
while d <= end:
    jobs += [(m, d) for m in MEALS]
    d += dt.timedelta(days=7)

foods, food_idx, entries = [], {}, []
closures, events = set(), set()
# Rows that are notices, not food
CLOSED = re.compile(r"\bclosed\b", re.I)
EVENT = re.compile(r"^(formal (dinner|brunch|lunch|breakfast)|winter formal|prom|super bowl!*|bowl day|brunch hours|\*.*\*)$", re.I)
JUNK = re.compile(r"^(test ?\d*|toppings)$", re.I)


def food_key(name, f):
    key = name.strip().lower()
    if key not in food_idx:
        rec = {"n": name.strip()}
        if f:
            ni = f.get("rounded_nutrition_info") or {}
            nut = {s: ni[k] for k, s in NUTR.items() if ni.get(k) is not None}
            if nut.get("cal"):
                rec["nu"] = nut
            icons = [i["name"] for i in (f.get("icons") or {}).get("food_icons", [])]
            if icons:
                rec["ic"] = icons
            if f.get("ingredients"):
                rec["in"] = f["ingredients"].replace("^", "")
            if f.get("description"):
                rec["de"] = f["description"]
            if f.get("image_url"):
                rec["im"] = f["image_url"]
        food_idx[key] = len(foods)
        foods.append(rec)
    else:  # fill in details if an earlier occurrence lacked them
        rec = foods[food_idx[key]]
        if f and "nu" not in rec:
            ni = f.get("rounded_nutrition_info") or {}
            nut = {s: ni[k] for k, s in NUTR.items() if ni.get(k) is not None}
            if nut.get("cal"):
                rec["nu"] = nut
    return food_idx[key]


with ThreadPoolExecutor(12) as ex:
    results = list(ex.map(fetch, jobs))

seen = set()
for meal, week in results:
    for day in week.get("days", []):
        station = ""
        for it in day.get("menu_items", []):
            if it.get("is_section_title") or it.get("is_station_header"):
                station = (it.get("text") or "").strip()
                continue
            f = it.get("food")
            name = (f or {}).get("name") or it.get("text") or ""
            name = name.strip()
            if not name:
                continue
            if CLOSED.search(name):
                closures.add((day["date"], MEALS.index(meal), re.sub(r"\s+", " ", name)))
                continue
            if EVENT.match(name):
                events.add((day["date"], MEALS.index(meal), name.strip("* !").title()))
                continue
            if JUNK.match(name):
                continue
            fi = food_key(name, f)
            k = (day["date"], meal, fi)
            if k in seen:
                continue
            seen.add(k)
            entries.append([day["date"], MEALS.index(meal), fi, station])

stations = sorted({e[3] for e in entries})
st_idx = {s: i for i, s in enumerate(stations)}
entries.sort()
data = {
    "generated": dt.datetime.now().isoformat(timespec="minutes"),
    "meals": MEALS,
    "stations": stations,
    "foods": foods,
    "entries": [[e[0], e[1], e[2], st_idx[e[3]]] for e in entries],
    "closures": sorted(closures),
    "events": sorted(events),
}
with open(sys.argv[3] if len(sys.argv) > 3 else "data.json", "w") as fh:
    json.dump(data, fh, separators=(",", ":"))
dates = sorted({e[0] for e in entries})
print(f"{len(closures)} closed meals, {len(events)} event labels")
print(f"{len(entries)} servings, {len(foods)} unique foods, {len(dates)} days "
      f"({dates[0] if dates else '-'} .. {dates[-1] if dates else '-'})")
