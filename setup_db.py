"""CSE 412 Project - Group 41
Creates the tables (database/schema.sql) and loads the sample data (database/seed.sql).
Running it again resets the database to the sample data.

Run: python setup_db.py
"""

import os
from pathlib import Path

import psycopg

# Database name (logs in using PGUSER and PGPASSWORD)
DB_NAME = os.environ.get("DB_NAME", "club_db")
HERE = Path(__file__).parent

with psycopg.connect(dbname=DB_NAME) as conn:
    conn.execute((HERE / "database" / "schema.sql").read_text())
    print("created the tables")
    conn.execute((HERE / "database" / "seed.sql").read_text())
    print("loaded the sample data")

    for table in ["student", "club", "membership", "event", "attendance"]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count} rows")
