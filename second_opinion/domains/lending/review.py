"""Runs the review agent on one loan application.

Run from the project root:
    python -m second_opinion.domains.lending.review examples/lending_application.json
"""

import json
import sys
from pathlib import Path

from second_opinion.agent.graph import build_graph
from second_opinion.domains.lending.features import PROXY_COLUMNS, get_model_features
from second_opinion.domains.lending.index_policies import NAMESPACE
from second_opinion.domains.lending.protected_terms import find_protected_terms
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.domains.lending.scorer import load_scorer, score_application
from second_opinion.rag import vector_store
from second_opinion.rag.llm import get_model

INSTRUCTIONS = (
    "You review lending decisions made by a credit scoring model, for a human reviewer.\n"
    "Check whether the decision and its reasons follow the numbered Regulation B passages.\n"
    "Use only the passages.\n"
    "Put a citation like [1] only on a sentence that states what a rule says, and cite\n"
    "the passage that contains it. Say no more about the rule than that passage says.\n"
    "Write facts about this case, results of the code checks and advice to the reviewer\n"
    "in their own sentences, without a citation.\n"
    "Do not approve or decline the loan yourself, and do not guess facts about the applicant.\n"
    "Raise a concern only if a passage supports it and it applies to this decision.\n"
    "Never name a protected characteristic, such as age or marital status, in the\n"
    "explanation, not even to say that it was not used. If a reason relies on one,\n"
    "report that in the concerns."
)

# What to look up for each decision. Each question is one search.
RULE_QUESTIONS = {
    "approve": [
        "When must a creditor notify an applicant that credit was approved?",
        "Which characteristics of an applicant may never be used in a credit decision?",
    ],
    "review": [
        "What information may a creditor consider when evaluating an application?",
        "Which characteristics of an applicant may never be used in a credit decision?",
    ],
    "decline": [
        "What must a lender tell an applicant when it denies a loan?",
        "How must the reasons for denial be chosen when a credit scoring system is used?",
        "Which characteristics of an applicant may never be used in a credit decision?",
    ],
}
# The definition of "prohibited basis" ranks 7th for its question, so fewer
# passages would miss it.
PASSAGES_PER_QUESTION = 8

# Columns that would reveal a prohibited basis, plus location, which can
# stand in for one.
BLOCKED_FEATURES = {
    "race", "color", "religion", "national_origin", "sex", "gender",
    "marital_status", "age", "date_of_birth", "public_assistance", *PROXY_COLUMNS,
}
# The official comments say more than four reasons rarely help the applicant.
MAX_REASONS = 4


def find_rules(client, decision: str) -> list[dict]:
    """Search once per question and keep each passage only once."""
    passages = {}
    for question in RULE_QUESTIONS[decision]:
        for match in vector_store.search(client, question, NAMESPACE, PASSAGES_PER_QUESTION):
            passages.setdefault(match["id"], match)
    return list(passages.values())


def run_checks(decision: str, reasons: list[dict]) -> list[dict]:
    """All checks that are done in code, without a language model."""
    return check_features(decision, reasons) + [check_wording(reasons)]


def check_wording(reasons: list[dict]) -> dict:
    """Guardrail: no reason may name a protected characteristic."""
    found = find_protected_terms(". ".join(reason["reason"] for reason in reasons))
    return {
        "name": "No reason names a protected characteristic",
        "passed": not found,
        "detail": ", ".join(found),
    }


def check_features(decision: str, reasons: list[dict]) -> list[dict]:
    """Check which features the model uses and which ones the reasons come from."""
    numeric, categorical = get_model_features()
    model_features = set(numeric + categorical)

    blocked = sorted(model_features & BLOCKED_FEATURES)
    not_scored = [r["feature"] for r in reasons if r["feature"] not in model_features]
    count_ok = 1 <= len(reasons) <= MAX_REASONS or (decision == "approve" and not reasons)

    return [
        {
            "name": "The model does not use a protected characteristic or location",
            "passed": not blocked,
            "detail": ", ".join(blocked),
        },
        {
            "name": "Every reason is a factor the model really scored",
            "passed": not not_scored,
            "detail": ", ".join(not_scored),
        },
        {
            "name": f"There are 1 to {MAX_REASONS} reasons",
            "passed": count_ok,
            "detail": f"{len(reasons)} reasons",
        },
    ]


def build_lending_graph(scorer=None, **pause_options):
    """Connect the graph to the real model, Pinecone and Claude.

    pause_options are checkpointer, save_case and save_outcome. Without them
    the graph runs from start to end and saves nothing.
    """
    scorer = scorer or load_scorer()
    client = vector_store.get_client()
    graph = build_graph(
        model=get_model(),
        instructions=INSTRUCTIONS,
        score_case=lambda application: score_application(scorer, LoanApplication(**application)),
        find_rules=lambda decision, reasons: find_rules(client, decision),
        run_checks=run_checks,
        find_protected_terms=find_protected_terms,
        **pause_options,
    )
    return graph.with_config(run_name="lending review")  # the name shown in LangSmith


def print_result(result: dict) -> None:
    print(f"Score {result['score']}, decision: {result['decision']}")
    for reason in result["reasons"]:
        print(f"  - {reason['reason']}")
    print("\nChecks in code")
    for check in result["checks"]:
        print(f"  {'ok  ' if check['passed'] else 'FAIL'} {check['name']}")
    print(f"\nReview (follows the rules: {result['review']['follows_rules']})")
    print(result["review"]["explanation"])
    for concern in result["review"]["concerns"]:
        print(f"  Concern: {concern}")
    print(f"\nNeeds a person: {result['needs_human']}")
    for reason in result["human_reasons"]:
        print(f"  - {reason}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m second_opinion.domains.lending.review path/to/application.json")
        return
    application = json.loads(Path(sys.argv[1]).read_text())
    LoanApplication(**application)  # stop here if the request is not valid
    print_result(build_lending_graph().invoke({"application": application}))


if __name__ == "__main__":
    main()
