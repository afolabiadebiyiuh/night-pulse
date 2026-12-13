"""Load CSVs into SQLite, check them, and build the event_summary view."""
import sqlite3

import pandas as pd

from src.config import DATA_DIR, DB_PATH, SQL_DIR

TABLES = ["venues", "events", "checkins", "ab_test", "upcoming_events"]


def check(con):
    """Basic integrity checks; raise if the data is broken."""
    problems = {
        "check-ins for unknown events":
            "SELECT COUNT(*) FROM checkins WHERE event_id NOT IN (SELECT event_id FROM events)",
        "same guest checked in twice at one event":
            "SELECT COUNT(*) FROM (SELECT event_id, guest_id FROM checkins GROUP BY 1, 2 HAVING COUNT(*) > 1)",
        "events over capacity":
            "SELECT COUNT(*) FROM event_summary WHERE turnout > capacity",
    }
    for name, sql in problems.items():
        n = con.execute(sql).fetchone()[0]
        if n:
            raise ValueError(f"Data check failed: {n} {name}")
    print("All data checks passed.")


def main():
    with sqlite3.connect(DB_PATH) as con:
        for t in TABLES:
            pd.read_csv(DATA_DIR / f"{t}.csv").to_sql(t, con, if_exists="replace", index=False)
        con.executescript((SQL_DIR / "views.sql").read_text())
        check(con)
    print(f"Loaded {', '.join(TABLES)} into {DB_PATH}")


if __name__ == "__main__":
    main()
