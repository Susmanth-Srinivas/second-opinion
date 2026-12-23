"""Stores reviewed cases and the person's choice in PostgreSQL."""

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS case_reviews (
    case_id         text PRIMARY KEY,
    created_at      timestamptz NOT NULL DEFAULT now(),
    domain          text NOT NULL,
    model_version   text NOT NULL,
    request         jsonb NOT NULL,
    score           double precision NOT NULL,
    model_decision  text NOT NULL,
    reasons         jsonb NOT NULL,
    checks          jsonb NOT NULL,
    review          jsonb NOT NULL,
    passages        jsonb NOT NULL DEFAULT '[]',
    human_reasons   jsonb NOT NULL,
    status          text NOT NULL CHECK (status IN ('waiting', 'decided')),
    final_decision  text,
    decided_by      text CHECK (decided_by IN ('model', 'person')),
    reviewer        text,
    note            text,
    decided_at      timestamptz
)
"""

# ON CONFLICT: if this step is ever run twice, the first row is kept.
INSERT_SQL = """
INSERT INTO case_reviews (
    case_id, domain, model_version, request, score, model_decision, reasons,
    checks, review, passages, human_reasons, status, final_decision, decided_by, decided_at
)
VALUES (
    %(case_id)s, %(domain)s, %(model_version)s, %(request)s, %(score)s,
    %(model_decision)s, %(reasons)s, %(checks)s, %(review)s, %(passages)s, %(human_reasons)s,
    %(status)s, %(final_decision)s, %(decided_by)s,
    CASE WHEN %(status)s::text = 'decided' THEN now() END
)
ON CONFLICT (case_id) DO NOTHING
"""

# Only a waiting case can be decided, so a choice can never be overwritten.
DECIDE_SQL = """
UPDATE case_reviews
SET status = 'decided', final_decision = %(choice)s, decided_by = 'person',
    reviewer = %(reviewer)s, note = %(note)s, decided_at = now()
WHERE case_id = %(case_id)s AND status = 'waiting'
"""


# The first version only allowed the lending decisions here. Each domain now
# checks its own choices in the API, so the old rule is removed from a table
# that was created before.
DROP_OLD_RULE_SQL = (
    "ALTER TABLE case_reviews DROP CONSTRAINT IF EXISTS case_reviews_final_decision_check"
)


# The rules the agent found were not stored at first. The reviewer screen
# shows them next to the review, so a table created before gets the column.
ADD_PASSAGES_SQL = (
    "ALTER TABLE case_reviews ADD COLUMN IF NOT EXISTS passages jsonb NOT NULL DEFAULT '[]'"
)


class CaseNotWaiting(Exception):
    """The case does not exist or was already decided."""


def create_table(database_url: str) -> None:
    with psycopg.connect(database_url) as conn:
        conn.execute(CREATE_TABLE_SQL)
        conn.execute(DROP_OLD_RULE_SQL)
        conn.execute(ADD_PASSAGES_SQL)


def save_case(database_url: str, domain: str, model_version: str, state: dict) -> None:
    """Store a reviewed case. It waits if a person is needed."""
    waiting = state["needs_human"]
    values = {
        "case_id": state["case_id"],
        "domain": domain,
        "model_version": model_version,
        "request": Jsonb(state["application"]),
        "score": state["score"],
        "model_decision": state["decision"],
        "reasons": Jsonb(state["reasons"]),
        "checks": Jsonb(state["checks"]),
        "review": Jsonb(state["review"]),
        # Only what the reviewer reads: where each rule is from and its text.
        "passages": Jsonb(
            [
                {"document": p.get("document"), "section": p.get("section"), "text": p.get("text")}
                for p in state.get("passages", [])
            ]
        ),
        "human_reasons": Jsonb(state["human_reasons"]),
        "status": "waiting" if waiting else "decided",
        "final_decision": None if waiting else state["decision"],
        "decided_by": None if waiting else "model",
    }
    with psycopg.connect(database_url) as conn:
        conn.execute(INSERT_SQL, values)


def save_outcome(database_url: str, case_id: str, outcome: dict) -> None:
    """Store the person's choice, name and note."""
    with psycopg.connect(database_url) as conn:
        result = conn.execute(DECIDE_SQL, {"case_id": case_id, **outcome})
        if result.rowcount == 0:
            raise CaseNotWaiting(case_id)


def get_case(database_url: str, case_id: str) -> dict | None:
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT * FROM case_reviews WHERE case_id = %s", (case_id,)
        ).fetchone()


def list_waiting(database_url: str) -> list[dict]:
    """Return the cases that wait for a person, oldest first."""
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        return conn.execute(
            "SELECT case_id, domain, created_at, score, model_decision, human_reasons "
            "FROM case_reviews WHERE status = 'waiting' ORDER BY created_at"
        ).fetchall()
