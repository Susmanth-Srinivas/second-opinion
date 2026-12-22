"""Runs the review agent on one hospital discharge.

Run from the project root:
    python -m second_opinion.domains.healthcare.review examples/healthcare_discharge.json

The graph is the same one lending uses. This file supplies the healthcare
parts: the instructions, the questions to look up, and the checks in code.
"""

import json
import sys
from pathlib import Path

from second_opinion.agent.graph import build_graph
from second_opinion.domains.healthcare.decision import STANDARD
from second_opinion.domains.healthcare.features import EXCLUDED_COLUMNS, get_model_features
from second_opinion.domains.healthcare.index_policies import NAMESPACE
from second_opinion.domains.healthcare.protected_terms import find_protected_terms
from second_opinion.domains.healthcare.schema import DischargeCase
from second_opinion.domains.healthcare.scorer import load_scorer, score_case
from second_opinion.rag import vector_store
from second_opinion.rag.llm import get_model

INSTRUCTIONS = (
    "You review discharge decisions made by a hospital readmission risk model, for a\n"
    "human reviewer such as a nurse or a discharge planner.\n"
    "Check whether the decision and its reasons follow the numbered passages from\n"
    "federal hospital rules.\n"
    "Use only the passages.\n"
    "Put a citation like [1] only on a sentence that states what a rule says, and cite\n"
    "the passage that contains it. Say no more about the rule than that passage says.\n"
    "Write facts about this case, results of the code checks and advice to the reviewer\n"
    "in their own sentences, without a citation.\n"
    "Do not make the discharge decision yourself, do not give medical advice, and do\n"
    "not guess facts about the patient.\n"
    "Raise a concern only if a passage supports it and it applies to this decision.\n"
    "Never name race, color, national origin, sex or disability in the explanation,\n"
    "not even to say that it was not used. Age may be named, because it is one of\n"
    "the model's inputs. If age is one of the main factors, report that in the concerns."
)

# What to look up for each decision. Each question is one search.
TOOL_QUESTION = "What must a hospital do when a tool that supports decisions about patients uses age?"
RULE_QUESTIONS = {
    "standard_discharge": [
        "Which patients must the hospital's discharge planning process identify?",
        TOOL_QUESTION,
    ],
    "review": [
        "Which patients must the hospital's discharge planning process identify?",
        "What must a discharge planning evaluation include?",
        TOOL_QUESTION,
    ],
    "follow_up": [
        "What must a discharge planning evaluation include?",
        "What must the hospital arrange for care after the patient leaves?",
        "What counts as a readmission under the Hospital Readmissions Reduction Program?",
        TOOL_QUESTION,
    ],
}
PASSAGES_PER_QUESTION = 3

# Columns that would reveal a protected characteristic, or stand in for one.
BLOCKED_FEATURES = {
    "race", "color", "national_origin", "sex", "gender", "disability", "religion",
    *EXCLUDED_COLUMNS,
}
AGE_FEATURE = "age_group_middle"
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
    numeric, categorical = get_model_features()
    model_features = set(numeric + categorical)

    blocked = sorted(model_features & BLOCKED_FEATURES)
    not_scored = [r["feature"] for r in reasons if r["feature"] not in model_features]
    count_ok = 1 <= len(reasons) <= MAX_REASONS or (decision == STANDARD and not reasons)
    age_is_a_reason = any(r["feature"] == AGE_FEATURE for r in reasons)
    named = find_protected_terms(". ".join(reason["reason"] for reason in reasons))

    return [
        {
            "name": "The model does not use race, sex, disability or the insurer",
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
        {
            # The model may use age, but the rule on decision support tools
            # asks for care when it does. So a person looks at these cases.
            "name": "Age is not one of the main factors",
            "passed": not age_is_a_reason,
            "detail": "age raised the score",
        },
        {
            "name": "No reason names a protected characteristic",
            "passed": not named,
            "detail": ", ".join(named),
        },
    ]


def build_healthcare_graph(scorer=None, **pause_options):
    """Connect the graph to the real model, Pinecone and Claude.

    pause_options are checkpointer, save_case and save_outcome. Without them
    the graph runs from start to end and saves nothing.
    """
    scorer = scorer or load_scorer()
    client = vector_store.get_client()
    graph = build_graph(
        model=get_model(),
        instructions=INSTRUCTIONS,
        score_case=lambda application: score_case(scorer, DischargeCase(**application)),
        find_rules=lambda decision, reasons: find_rules(client, decision),
        run_checks=run_checks,
        find_protected_terms=find_protected_terms,
        routine_decision=STANDARD,
        **pause_options,
    )
    return graph.with_config(run_name="healthcare review")  # the name shown in LangSmith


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
        print("Usage: python -m second_opinion.domains.healthcare.review path/to/case.json")
        return
    application = json.loads(Path(sys.argv[1]).read_text())
    DischargeCase(**application)  # stop here if the request is not valid
    print_result(build_healthcare_graph().invoke({"application": application}))


if __name__ == "__main__":
    main()
