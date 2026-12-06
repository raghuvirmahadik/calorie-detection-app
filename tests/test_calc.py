import unittest
from calorie_app import db, calc


class CalcTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect()
        db.init_db(self.conn)

    def test_simple_quantity(self):
        r = calc.estimate(self.conn, "2 roti")
        self.assertEqual(r["totals"]["kcal"], 240.0)

    def test_grams(self):
        r = calc.estimate(self.conn, "200g paneer")
        self.assertEqual(r["totals"]["kcal"], 530.0)

    def test_half_and_fraction_words(self):
        r = calc.estimate(self.conn, "half bowl dal")
        self.assertEqual(r["totals"]["kcal"], 75.0)

    def test_multiple_items_and_plural(self):
        r = calc.estimate(self.conn, "2 rotis, 1 bowl dal and 1 egg")
        self.assertEqual(len(r["items"]), 3)
        self.assertEqual(r["totals"]["kcal"], 240 + 150 + 78)

    def test_unknown_food_is_reported_not_guessed(self):
        r = calc.estimate(self.conn, "1 spaceship")
        self.assertEqual(r["items"], [])
        self.assertEqual(r["unmatched"], ["1 spaceship"])

    def test_sql_injection_attempt_is_harmless(self):
        calc.estimate(self.conn, "roti'; DROP TABLE foods; --")
        self.assertGreater(len(db.all_foods(self.conn)), 30)


if __name__ == "__main__":
    unittest.main()
