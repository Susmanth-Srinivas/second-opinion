"""The review agent: a LangGraph graph that checks one decision.

    score_case -> find_rules -> run_checks -> write_review -> check_review -> finish
                                                   ^               |
                                                   +-- try again --+

With a checkpointer, the graph also saves the case and can wait for a person:

    finish -> save_case -> end                                        (nobody needed)
    finish -> save_case -> ask_person (pauses) -> save_outcome -> end  (person needed)

Each step reads the shared state and returns the parts it changed. The steps
are the same for every domain. A domain supplies the functions that do the
scoring, the search and the code checks.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from second_opinion.rag.answer import format_passages, get_cited_numbers

MAX_REVIEW_ATTEMPTS = 2

BLOCKED_EXPLANATION = (
    "The explanation was blocked because it mentioned a protected characteristic. "
    "Please review this case without it."
)


class Review(BaseModel):
    """What the language model must return."""

    follows_rules: bool = Field(
        description="False if any passage suggests a problem with the decision or its reasons"
    )
    concerns: list[str] = Field(
        description=(
            "One item per problem: first the rule with its citation like [1], then a "
            "sentence on how this case breaks it. Empty if none."
        )
    )
    explanation: str = Field(
        description="Under 120 words for the human reviewer, citing passages like [1]"
    )


class ReviewState(TypedDict, total=False):
    """The data that moves through the graph."""

    case_id: str             # also the name of the saved state
    application: dict        # the validated request
    score: float
    decision: str            # for lending: approve, review or decline
    reasons: list[dict]
    passages: list[dict]     # rules found for this decision
    checks: list[dict]       # results of the checks done in code
    review: dict             # what the language model wrote
    attempts: int            # how many times the model was asked
    citations_ok: bool
    blocked_terms: list[str]  # protected characteristics named in the explanation
    needs_human: bool
    human_reasons: list[str]  # why a person has to look at it
    outcome: dict            # the person's choice, name and note


def format_case(state: ReviewState) -> str:
    """Describe the case for the model. Only what the review needs is sent."""
    reasons = "\n".join(f"- {reason['reason']}" for reason in state["reasons"])
    checks = "\n".join(
        f"- {check['name']}: {'passed' if check['passed'] else 'FAILED, ' + check['detail']}"
        for check in state["checks"]
    )
    return (
        f"Risk score: {state['score']}\n"
        f"Decision: {state['decision']}\n"
        f"Main factors that raised the risk score:\n{reasons}\n"
        f"Checks already done in code:\n{checks}"
    )


def build_graph(
    model,
    instructions: str,
    score_case,
    find_rules,
    run_checks,
    find_protected_terms,
    routine_decision="approve",
    checkpointer=None,
    save_case=None,
    save_outcome=None,
):
    """Connect the steps and return a graph that is ready to run.

    score_case(application) -> dict with score, decision and reasons
    find_rules(decision, reasons) -> list of passages
    run_checks(decision, reasons) -> list of {name, passed, detail}
    find_protected_terms(text) -> list of protected characteristics it mentions
    routine_decision is the one decision that may go through without a person

    These three are only needed when a case should wait for a person:
    checkpointer keeps the state of a paused case
    save_case(state) stores the reviewed case
    save_outcome(case_id, outcome) stores the person's choice
    """
    reviewer = model.with_structured_output(Review, method="json_schema")

    def score_step(state: ReviewState) -> dict:
        result = score_case(state["application"])
        return {key: result[key] for key in ("score", "decision", "reasons")}

    def rules_step(state: ReviewState) -> dict:
        return {"passages": find_rules(state["decision"], state["reasons"])}

    def checks_step(state: ReviewState) -> dict:
        return {"checks": run_checks(state["decision"], state["reasons"])}

    def review_step(state: ReviewState) -> dict:
        message = f"Passages:\n\n{format_passages(state['passages'])}\n\n{format_case(state)}"
        if state.get("attempts", 0) > 0:
            message += "\n\nYour last review was sent back."
            if not state["citations_ok"]:
                message += (
                    " It had a missing or wrong citation. "
                    f"Cite only passages 1 to {len(state['passages'])}."
                )
            if state["blocked_terms"]:
                message += (
                    f" The explanation mentioned {', '.join(state['blocked_terms'])}. "
                    "Leave that out of the explanation."
                )
        review = reviewer.invoke([("system", instructions), ("human", message)])
        return {"review": review.model_dump(), "attempts": state.get("attempts", 0) + 1}

    def check_review_step(state: ReviewState) -> dict:
        review = state["review"]
        # The explanation and every concern must each cite a real passage.
        texts = [review["explanation"], *review["concerns"]]
        ok = True
        for text in texts:
            cited = get_cited_numbers(text)
            if not cited or any(n < 1 or n > len(state["passages"]) for n in cited):
                ok = False
        # Guardrail: the explanation may not name a protected characteristic. A
        # concern may, because its job is to report that one was used.
        return {
            "citations_ok": ok,
            "blocked_terms": find_protected_terms(review["explanation"]),
        }

    def choose_next(state: ReviewState) -> str:
        passed = state["citations_ok"] and not state["blocked_terms"]
        if passed or state["attempts"] >= MAX_REVIEW_ATTEMPTS:
            return "finish"
        return "write_review"

    def finish_step(state: ReviewState) -> dict:
        why = []
        if state["decision"] != routine_decision:
            why.append(f"The decision is {state['decision']}")
        why += [f"Failed check: {c['name']}" for c in state["checks"] if not c["passed"]]
        if not state["review"]["follows_rules"] or state["review"]["concerns"]:
            why.append("The review raised a concern")
        if not state["citations_ok"]:
            why.append("The review could not be backed by citations")
        review = state["review"]
        if state["blocked_terms"]:
            why.append(f"Blocked explanation, it mentioned: {', '.join(state['blocked_terms'])}")
            review = {**review, "explanation": BLOCKED_EXPLANATION}
        return {"review": review, "needs_human": bool(why), "human_reasons": why}

    def save_case_step(state: ReviewState) -> dict:
        save_case(state)
        return {}

    def ask_person_step(state: ReviewState) -> dict:
        # The graph stops here and its state is saved. When a person answers,
        # this step runs again from its first line and interrupt() returns the
        # answer. So nothing with a side effect may stand above it.
        outcome = interrupt({"case_id": state["case_id"], "why": state["human_reasons"]})
        return {"outcome": outcome}

    def save_outcome_step(state: ReviewState) -> dict:
        save_outcome(state["case_id"], state["outcome"])
        return {}

    graph = StateGraph(ReviewState)
    graph.add_node("score_case", score_step)
    graph.add_node("find_rules", rules_step)
    graph.add_node("run_checks", checks_step)
    graph.add_node("write_review", review_step)
    graph.add_node("check_review", check_review_step)
    graph.add_node("finish", finish_step)

    graph.add_edge(START, "score_case")
    graph.add_edge("score_case", "find_rules")
    graph.add_edge("find_rules", "run_checks")
    graph.add_edge("run_checks", "write_review")
    graph.add_edge("write_review", "check_review")
    graph.add_conditional_edges("check_review", choose_next, ["write_review", "finish"])

    if checkpointer is None:
        graph.add_edge("finish", END)
        return graph.compile()

    graph.add_node("save_case", save_case_step)
    graph.add_node("ask_person", ask_person_step)
    graph.add_node("save_outcome", save_outcome_step)
    graph.add_edge("finish", "save_case")
    graph.add_conditional_edges(
        "save_case", lambda state: "ask_person" if state["needs_human"] else END, ["ask_person", END]
    )
    graph.add_edge("ask_person", "save_outcome")
    graph.add_edge("save_outcome", END)
    return graph.compile(checkpointer=checkpointer)
