"""Loads the raw Lending Club file into PostgreSQL.

Run from the project root:
    python -m second_opinion.domains.lending.load_to_postgres

The raw table keeps every column as text, exactly as it is in the file.
Types are fixed later in SQL, when the clean table is built. That way the
raw table is always a faithful copy of the source.
"""

import gzip
import os

import pandas as pd
import psycopg
from dotenv import load_dotenv

from second_opinion.domains.lending.loader import RAW_DATA_PATH

RAW_TABLE = "lending_loans_raw"
CHUNK_BYTES = 1024 * 1024


def read_column_names() -> list[str]:
    """Read only the header row of the file."""
    return list(pd.read_csv(RAW_DATA_PATH, nrows=0).columns)


def load_raw_loans() -> int:
    """Recreate the raw table, copy the file into it, and return the row count."""
    load_dotenv(".env")
    columns = read_column_names()

    # Quote the names because one column is called "desc", a reserved word.
    column_sql = ", ".join(f'"{name}" text' for name in columns)

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {RAW_TABLE}")
            cur.execute(f"CREATE TABLE {RAW_TABLE} ({column_sql})")

            # COPY streams the file straight into the table. It is much
            # faster than inserting 2 million rows one at a time.
            copy_sql = f"COPY {RAW_TABLE} FROM STDIN WITH (FORMAT csv, HEADER true)"
            with gzip.open(RAW_DATA_PATH, "rb") as file, cur.copy(copy_sql) as copy:
                while chunk := file.read(CHUNK_BYTES):
                    copy.write(chunk)

            cur.execute(f"SELECT count(*) FROM {RAW_TABLE}")
            row_count = cur.fetchone()[0]

    return row_count


if __name__ == "__main__":
    rows = load_raw_loans()
    print(f"Loaded {rows:,} rows into {RAW_TABLE}")
