"""Checks on the audit trail against the real database.

Skipped when PostgreSQL is not available. The test removes its own row.
"""

import psycopg

from second_opinion.api import audit


def test_a_logged_decision_can_be_read_back(database_url):
    audit.create_decisions_table(database_url)

    decision_id = audit.log_decision(
        database_url,
        domain="pytest",
        model_version="test",
        score=0.42,
        decision="decline",
        reasons=[{"feature": "dti", "reason": "example"}],
        request={"loan_amnt": 1000},
    )

    try:
        with psycopg.connect(database_url) as conn:
            row = conn.execute(
                "SELECT domain, score, decision, reasons, request, created_at "
                "FROM decisions WHERE id = %s",
                (decision_id,),
            ).fetchone()

        assert row[0] == "pytest"
        assert row[1] == 0.42
        assert row[2] == "decline"
        assert row[3] == [{"feature": "dti", "reason": "example"}]
        assert row[4] == {"loan_amnt": 1000}
        assert row[5] is not None
    finally:
        with psycopg.connect(database_url) as conn:
            conn.execute("DELETE FROM decisions WHERE id = %s", (decision_id,))
