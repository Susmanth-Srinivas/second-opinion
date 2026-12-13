"""Audit trail: every scored case is written to the decisions table."""

import json

import psycopg

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS decisions (
    id             bigserial PRIMARY KEY,
    created_at     timestamptz NOT NULL DEFAULT now(),
    domain         text NOT NULL,
    model_version  text NOT NULL,
    score          double precision NOT NULL,
    decision       text NOT NULL,
    reasons        jsonb NOT NULL,
    request        jsonb NOT NULL
)
"""

INSERT_SQL = """
INSERT INTO decisions (domain, model_version, score, decision, reasons, request)
VALUES (%s, %s, %s, %s, %s, %s)
RETURNING id
"""


def create_decisions_table(database_url: str) -> None:
    """Create the decisions table if it does not exist yet."""
    with psycopg.connect(database_url) as conn:
        conn.execute(CREATE_TABLE_SQL)


def log_decision(
    database_url: str,
    domain: str,
    model_version: str,
    score: float,
    decision: str,
    reasons: list,
    request: dict,
) -> int:
    """Insert one decision and return its id."""
    values = (domain, model_version, score, decision, json.dumps(reasons), json.dumps(request))
    with psycopg.connect(database_url) as conn:
        return conn.execute(INSERT_SQL, values).fetchone()[0]
