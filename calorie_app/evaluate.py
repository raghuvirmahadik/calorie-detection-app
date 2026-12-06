"""Measure how well the photo step recognises foods on YOUR labelled photos.

Usage:   python -m calorie_app.evaluate photos photos/labels.csv
labels.csv has a header row:  photo,foods
                              meal1.jpg,roti;dal;rice
                              pizza.jpg,pizza

What this measures: whether the right FOODS were recognised (precision / recall).
What it does NOT measure: portion size or the accuracy of the calorie values in the database.
"""
import csv
import os
import sys
from datetime import date
from pathlib import Path

from calorie_app import calc, db, vision


def canon(conn, name):
    """Map synonyms to one canonical name (chapati -> roti). Foods not in our database keep their own name,
    so recognition is measured separately from database coverage."""
    clean = name.strip().lower()
    row = calc.match_food(conn, clean)
    return row["name"] if row else clean


def score(expected, detected):
    exp, det = set(expected), set(detected)
    tp = len(exp & det)
    precision = tp / len(det) if det else (1.0 if not exp else 0.0)
    recall = tp / len(exp) if exp else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "precision": precision, "recall": recall, "f1": f1,
            "missed": sorted(exp - det), "extra": sorted(det - exp)}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder, labels_path = Path(argv[0]), Path(argv[1])
    if vision.provider() == "demo":
        print("VISION_PROVIDER is 'demo', which does not analyse photos, so accuracy numbers would be meaningless.\n"
              "Set VISION_PROVIDER=gemini (or anthropic) and the matching API key in your .env file, then run again.")
        return 1

    conn = db.connect()
    db.init_db(conn)
    known = [r["name"] for r in db.all_foods(conn)]
    known_set = set(known)
    with open(labels_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    tp = det_total = exp_total = exact = scored = in_db = 0
    out = []
    skipped = []
    for row in rows:
        photo = row["photo"].strip()
        try:
            data = (folder / photo).read_bytes()
        except OSError:
            print(f"{photo}\n  (file not found, skipped)")
            skipped.append(photo)
            continue
        media = vision.sniff_image_type(data)
        if media is None:
            print(f"{photo}\n  (not a JPEG/PNG/WebP, skipped)")
            skipped.append(photo)
            continue
        expected = [canon(conn, x) for x in row["foods"].split(";") if x.strip()]
        try:
            detected = [canon(conn, d.name) for d in vision.identify_foods(data, media, known)]
        except vision.VisionError as e:
            print(f"{photo}\n  error: {e}")
            skipped.append(f"{photo} ({e})")
            continue
        s = score(expected, detected)
        scored += 1
        tp += s["tp"]
        det_total += len(set(detected))
        exp_total += len(set(expected))
        in_db += sum(1 for x in set(expected) if x in known_set)
        exact += int(not s["missed"] and not s["extra"])
        verdict = "exact" if not s["missed"] and not s["extra"] else f"missed {s['missed']} extra {s['extra']}"
        print(f"{photo}\n  expected: {', '.join(expected)}\n  detected: {', '.join(detected)}\n  result:   {verdict}")
        out.append([photo, ";".join(expected), ";".join(detected), verdict])

    if not scored:
        print("No photos were scored.")
        return 1
    precision = tp / det_total if det_total else 0.0
    recall = tp / exp_total if exp_total else 0.0
    print(f"\nPhotos scored: {scored}")
    print(f"Food-level precision: {precision:.0%}   recall: {recall:.0%}")
    print(f"Photos with an exact match: {exact}/{scored}")
    print(f"Database coverage of expected foods: {in_db}/{exp_total} ({in_db / exp_total:.0%})")
    with open("eval_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["photo", "expected", "detected", "result"])
        w.writerows(out)
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest") if vision.provider() == "gemini" else os.getenv("VISION_MODEL", "")
    lines = [
        "# Evaluation results", "",
        f"- Date: {date.today().isoformat()}",
        f"- Provider / model: {vision.provider()} / {model}",
        f"- Photos scored: {scored}" + (f" (skipped: {', '.join(skipped)})" if skipped else ""),
        f"- Food-level precision: {precision:.0%}",
        f"- Food-level recall: {recall:.0%}",
        f"- Photos with an exact match: {exact}/{scored}",
        f"- Database coverage of expected foods: {in_db}/{exp_total} ({in_db / exp_total:.0%})", "",
        "| Photo | Expected | Detected | Result |", "|---|---|---|---|",
    ]
    lines += [f"| {r[0]} | {r[1].replace(';', ', ')} | {r[2].replace(';', ', ')} | {r[3]} |" for r in out]
    lines += ["", "## Limits", "",
              "- Very small test set, so treat the percentages as rough.",
              "- Measures food recognition only, not portion size or calorie accuracy.",
              "- Labels were written by one person using the rules in photos/LABELING_RULES.txt."]
    Path("RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Details saved to eval_results.csv and RESULTS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
