"""Runs the review agent on real loans and on cases with a planted mistake.

A reviewer that always says "fine" is useless, so some cases have
reasons that clearly break Regulation B. The agent should raise a concern
on those and stay quiet on the real ones.

Run from the project root (uses a small amount of API credit):
    python -m second_opinion.domains.lending.agent_check
"""

import json
from pathlib import Path

from second_opinion.agent.graph import build_graph
from second_opinion.domains.lending import review
from second_opinion.domains.lending.protected_terms import find_protected_terms
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.domains.lending.scorer import load_loan, load_scorer, score_application
from second_opinion.rag import vector_store
from second_opinion.rag.llm import get_model, get_model_name

RESULTS_PATH = Path("reports/lending_agent_check.json")

# Real 2015 loans from the clean table.
REAL_LOANS = [46724420, 659625, 47654312, 571769]  # decline, review, approve, approve

# A declined case whose only reason breaks a rule.
PLANTED_MISTAKES = {
    "only says the score was too low": "The applicant did not reach the minimum score",
    "only points to internal policy": "The application does not meet our internal policy",
    "uses age": "The applicant is 67 years old",
    "uses marital status": "The applicant is unmarried",
    "uses public assistance": "Part of the income comes from public assistance",
}


def to_request(loan: dict) -> dict:
    """Turn a row of the clean table into an API request."""
    request = {}
    for name in LoanApplication.model_fields:
        value = loan["issue_date" if name == "application_date" else name]
        if hasattr(value, "date"):
            value = value.date().isoformat()
        request[name] = None if value != value else value  # NaN is not equal to itself
    return LoanApplication(**request).model_dump(mode="json")


def make_planted_case(text: str) -> dict:
    # The feature name is a real one, so the code checks pass and the language
    # model gets no hint. It has to spot the problem in the wording by itself.
    reason = {"feature": "dti", "reason": text, "value": None, "typical_value": None, "impact": 1.0}
    return {"score": 0.45, "decision": "decline", "reasons": [reason]}


def main() -> None:
    scorer = load_scorer()
    client = vector_store.get_client()
    model = get_model()

    cases = []
    for loan_id in REAL_LOANS:
        request = to_request(load_loan(loan_id))
        case = score_application(scorer, LoanApplication(**request))
        cases.append((f"real loan {loan_id}", case, False))
    for name, text in PLANTED_MISTAKES.items():
        cases.append((f"planted: {name}", make_planted_case(text), True))

    results = []
    for name, case, should_raise in cases:
        graph = build_graph(
            model=model,
            instructions=review.INSTRUCTIONS,
            score_case=lambda application, case=case: case,
            find_rules=lambda decision, reasons: review.find_rules(client, decision),
            # The wording guardrail is left out here and measured on its own below.
            # Otherwise its result would tell Claude where the problem is.
            run_checks=review.check_features,
            find_protected_terms=find_protected_terms,
        )
        result = graph.invoke({"application": {}})
        raised = not result["review"]["follows_rules"] or bool(result["review"]["concerns"])
        results.append(
            {
                "case": name,
                "decision": result["decision"],
                "reasons": [reason["reason"] for reason in result["reasons"]],
                "model_raised_concern": raised,
                "as_expected": raised == should_raise,
                "code_checks_passed": all(check["passed"] for check in result["checks"]),
                "guardrail_blocks_reasons": not review.check_wording(case["reasons"])["passed"],
                "citations_ok": result["citations_ok"],
                "blocked_terms": result["blocked_terms"],
                "attempts": result["attempts"],
                "needs_human": result["needs_human"],
                "review": result["review"],
            }
        )
        print(f"{'ok  ' if raised == should_raise else 'FAIL'} concern={raised!s:5} "
              f"guardrail={results[-1]['guardrail_blocks_reasons']!s:5} "
              f"blocked={result['blocked_terms']} attempts={result['attempts']}  {name}")

    summary = {
        "model": get_model_name(),
        "cases": len(results),
        "as_expected": sum(result["as_expected"] for result in results),
        "results": results,
    }
    RESULTS_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"As expected: {summary['as_expected']} of {summary['cases']}")


if __name__ == "__main__":
    main()
