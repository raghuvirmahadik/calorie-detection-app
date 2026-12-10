import unittest

from calorie_app import db
from calorie_app.evaluate import canon, score


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect()
        db.init_db(self.conn)

    def test_perfect_score(self):
        s = score(["roti", "dal"], ["dal", "roti"])
        self.assertEqual((s["precision"], s["recall"]), (1.0, 1.0))

    def test_missed_and_extra(self):
        s = score(["roti", "dal", "rice"], ["roti", "egg"])
        self.assertEqual(s["missed"], ["dal", "rice"])
        self.assertEqual(s["extra"], ["egg"])
        self.assertAlmostEqual(s["precision"], 0.5)
        self.assertAlmostEqual(s["recall"], 1 / 3)

    def test_nothing_detected(self):
        s = score(["roti"], [])
        self.assertEqual((s["precision"], s["recall"]), (0.0, 0.0))

    def test_synonym_maps_to_canonical_name(self):
        self.assertEqual(canon(self.conn, "Chapati"), "roti")

    def test_unknown_food_keeps_its_own_name(self):
        self.assertEqual(canon(self.conn, " Sushi "), "sushi")

    def test_pizza_is_now_in_the_database(self):
        self.assertEqual(canon(self.conn, " Veg Pizza "), "pizza")

    def test_chutney_variants_collapse_to_one_food(self):
        for name in ("coconut chutney", "green chutney", "tomato chutney"):
            self.assertEqual(canon(self.conn, name), "chutney")

    def test_every_label_in_labels_csv_exists_in_database(self):
        import csv
        from pathlib import Path
        known = {r["name"] for r in db.all_foods(self.conn)}
        path = Path(__file__).resolve().parent.parent / "photos" / "labels.csv"
        if not path.exists():
            self.skipTest("personal labels.csv not included in the repo")
        for row in csv.DictReader(open(path, newline="", encoding="utf-8")):
            for food in row["foods"].split(";"):
                self.assertIn(canon(self.conn, food), known, food)
if __name__ == "__main__":
    unittest.main()
