"""Turns a sentence like '2 roti, 1 bowl dal, 100g paneer' into calories and macros."""
import difflib
import re
from calorie_app import db

WORD_NUMBERS = {"half": 0.5, "quarter": 0.25, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
FILLER = {"bowl", "bowls", "cup", "cups", "plate", "plates", "piece", "pieces", "pc", "pcs",
          "glass", "glasses", "katori", "of", "a", "an", "the", "with", "scoop", "scoops",
          "slice", "slices", "tbsp", "tsp", "small", "medium", "large"}
MACROS = ("kcal", "protein_g", "carbs_g", "fat_g")


def split_meal(text):
    return [c.strip() for c in re.split(r",|;|\+|\n|\band\b", text.lower()) if c.strip()]


def parse_item(chunk):
    """Returns (food_name, quantity, grams). grams is None unless the user gave a weight."""
    t = re.sub(r"[^a-z0-9/. ]", " ", chunk)
    qty, grams = 1.0, None
    m = re.search(r"(\d+(?:\.\d+)?(?:/\d+)?)\s*(g|gm|gms|gram|grams)?\b", t)
    if m:
        num = m.group(1)
        val = float(num.split("/")[0]) / float(num.split("/")[1]) if "/" in num else float(num)
        if m.group(2):
            grams = val
        else:
            qty = val
        t = t[:m.start()] + " " + t[m.end():]
    words = []
    for w in t.split():
        if w in WORD_NUMBERS:
            qty = WORD_NUMBERS[w]
        elif w not in FILLER:
            words.append(w)
    name = re.sub(r"[^a-z ]", "", " ".join(words)).strip()
    return name, qty, grams


def match_food(conn, name):
    """Exact name/alias first, then a fuzzy match to tolerate plurals and typos."""
    row = db.find_exact(conn, name)
    if row:
        return row
    lookup = {}
    for r in db.all_foods(conn):
        lookup[r["name"]] = r
        for alias in filter(None, r["aliases"].split(",")):
            lookup[alias] = r
    close = difflib.get_close_matches(name, list(lookup), n=1, cutoff=0.75)
    return lookup[close[0]] if close else None


def estimate_items(conn, entries):
    """entries: list of (food_name, quantity, grams_or_None, original_text). Shared by text and photo input."""
    items, unmatched = [], []
    totals = {k: 0.0 for k in MACROS}
    for name, qty, grams, source in entries:
        row = match_food(conn, name)
        if row is None:
            unmatched.append(source)
            continue
        factor = grams / row["serving_grams"] if grams else qty
        item = {"food": row["name"], "amount": f"{grams:g} g" if grams else f"{qty:g} x {row['serving_label']}"}
        for k in MACROS:
            item[k] = round(row[k] * factor, 1)
            totals[k] += item[k]
        items.append(item)
    return {"items": items, "totals": {k: round(v, 1) for k, v in totals.items()}, "unmatched": unmatched}


def estimate(conn, text):
    entries = []
    for chunk in split_meal(text):
        name, qty, grams = parse_item(chunk)
        if name:
            entries.append((name, qty, grams, chunk))
    return estimate_items(conn, entries)
