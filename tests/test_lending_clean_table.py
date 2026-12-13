"""Checks on the lending_loans_clean table in PostgreSQL.

These tests are skipped when the database is not available, for example on
a machine that has not loaded the data.
"""

import os

import psycopg
import pytest
from dotenv import load_dotenv

from second_opinion.domains.lending import features

CLEAN_TABLE = "lending_loans_clean"


@pytest.fixture(scope="module")
def conn():
    load_dotenv(".env")
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        pytest.skip("DATABASE_URL is not set")
    try:
        connection = psycopg.connect(database_url, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running")

    table_exists = connection.execute(
        "SELECT to_regclass(%s) IS NOT NULL", (CLEAN_TABLE,)
    ).fetchone()[0]
    if not table_exists:
        connection.close()
        pytest.skip(f"{CLEAN_TABLE} has not been built")

    yield connection
    connection.close()


def get_table_columns(conn) -> set[str]:
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = %s",
        (CLEAN_TABLE,),
    ).fetchall()
    return {row[0] for row in rows}


def test_table_has_exactly_the_expected_columns(conn):
    expected = set(features.FEATURES) | set(features.REFERENCE_COLUMNS) | {features.TARGET}
    assert get_table_columns(conn) == expected


def test_table_has_no_leakage_columns(conn):
    assert get_table_columns(conn) & set(features.LEAKAGE_COLUMNS) == set()


def test_target_is_only_zero_or_one(conn):
    values = conn.execute(f"SELECT DISTINCT defaulted FROM {CLEAN_TABLE}").fetchall()
    assert {row[0] for row in values} == {0, 1}


def test_only_finished_loans_are_kept(conn):
    statuses = conn.execute(f"SELECT DISTINCT loan_status FROM {CLEAN_TABLE}").fetchall()
    assert {row[0] for row in statuses} == {"Fully Paid", "Charged Off", "Default"}


def test_target_matches_loan_status(conn):
    mismatches = conn.execute(
        f"""
        SELECT count(*) FROM {CLEAN_TABLE}
        WHERE (defaulted = 1) <> (loan_status IN ('Charged Off', 'Default'))
        """
    ).fetchone()[0]
    assert mismatches == 0


def test_loan_ids_are_unique(conn):
    total, distinct = conn.execute(
        f"SELECT count(*), count(DISTINCT id) FROM {CLEAN_TABLE}"
    ).fetchone()
    assert total == distinct
