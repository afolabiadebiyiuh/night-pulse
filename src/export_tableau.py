"""Export clean CSVs for a Tableau dashboard (see tableau/README.md)."""
import sqlite3

import pandas as pd

from src.config import DB_PATH, TABLEAU_DIR

EXPORTS = {
    "events.csv": "SELECT * FROM event_summary",
    "checkins.csv": "SELECT checkin_id, event_id, guest_id, event_date, venue_id, arrival_time, "
                    "hours_after_9pm, heard_via FROM checkin_detail",
    "forecast_upcoming.csv": "SELECT * FROM forecast_upcoming",
}


def main():
    TABLEAU_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        for name, sql in EXPORTS.items():
            pd.read_sql_query(sql, con).to_csv(TABLEAU_DIR / name, index=False)
    print(f"Exported {', '.join(EXPORTS)} to {TABLEAU_DIR}")


if __name__ == "__main__":
    main()
