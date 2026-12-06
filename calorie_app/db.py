"""Food database layer (SQLite). All queries are PARAMETERISED: the ? placeholders
keep user input as data, never as SQL, which is what prevents SQL injection."""
import sqlite3
from calorie_app.foods_seed import FOODS


def connect(path=":memory:"):
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS foods (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            aliases TEXT NOT NULL DEFAULT '',
            serving_label TEXT NOT NULL,
            serving_grams REAL NOT NULL,
            kcal REAL NOT NULL,
            protein_g REAL NOT NULL,
            carbs_g REAL NOT NULL,
            fat_g REAL NOT NULL
        )""")
    conn.executemany(
        "INSERT OR IGNORE INTO foods (name, aliases, serving_label, serving_grams,"
        " kcal, protein_g, carbs_g, fat_g) VALUES (?,?,?,?,?,?,?,?)", FOODS)
    conn.commit()


def all_foods(conn):
    return conn.execute("SELECT * FROM foods").fetchall()


def find_exact(conn, term):
    """Exact match on name or any alias. `term` is passed as a parameter, never pasted into the SQL."""
    return conn.execute(
        "SELECT * FROM foods WHERE name = ? OR (',' || aliases || ',') LIKE ?",
        (term, f"%,{term},%"),
    ).fetchone()
