"""Run:  python -m calorie_app "2 roti, 1 bowl dal, 100g paneer" """
import sys
from calorie_app import db, calc


def main():
    text = " ".join(sys.argv[1:]) or input("What did you eat? ")
    conn = db.connect()
    db.init_db(conn)
    result = calc.estimate(conn, text)
    print(f"\n{'Food':<24}{'Amount':<22}{'kcal':>7}{'P(g)':>7}{'C(g)':>7}{'F(g)':>7}")
    for i in result["items"]:
        print(f"{i['food']:<24}{i['amount']:<22}{i['kcal']:>7}{i['protein_g']:>7}{i['carbs_g']:>7}{i['fat_g']:>7}")
    t = result["totals"]
    print(f"{'TOTAL':<46}{t['kcal']:>7}{t['protein_g']:>7}{t['carbs_g']:>7}{t['fat_g']:>7}")
    if result["unmatched"]:
        print("\nNot in database yet:", ", ".join(result["unmatched"]))


if __name__ == "__main__":
    main()
