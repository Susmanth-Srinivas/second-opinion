"""The review agent: a LangGraph graph that checks one decision.

    score_case -> find_rules -> run_checks -> write_review -> check_citations -> finish
                                                   ^                 |
                                                   +-- try again ----+

Each step reads the shared state and returns the parts it changed. The steps
are the same for every domain. A domain supplies the functions that do the
scoring, the search and the code checks.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from second_opinion.rag.answer import format_passages, get_cited_numbers

MAX_REVIEW_ATTEMPTS = 2


class Review(BaseModel):
    """What the language model must return."""

    follows_rules: bool = Field(
        description="False if any passage suggests a problem with the decision or its reasons"
    )
    concerns: list[str] = Field(
        description="One sentence per problem, each citing a passage like [1]. Empty if none."
    )
    explanation: str = Field(
        description="Under 120 words for the human reviewer, citing passages like [1]"
    )


class ReviewState(TypedDict, total=False):
    """The data that moves through the graph."""

    application: dict        # the validated request
    score: float
    decision: str            # approve, review or decline
    reasons: list[dict]
    passages: list[dict]     # rules found for this decision
    checks: list[dict]       # results of the checks done in code
    review: dict             # what the language model wrote
    attempts: int            # how many times the model was asked
    citations_ok: bool
    needs_human: bool
    human_reasons: list[str]  # why a person has to look at it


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


def build_graph(model, instructions: str, score_case, find_rules, run_checks):
    """Connect the steps and return a graph that is ready to run.

    score_case(application) -> dict with score, decision and reasons
    find_rules(decision, reasons) -> list of passages
    run_checks(decision, reasons) -> list of {name, passed, detail}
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
            message += (
                "\n\nYour last review had a missing or wrong citation. "
                f"Cite only passages 1 to {len(state['passages'])}."
            )
        review = reviewer.invoke([("system", instructions), ("human", message)])
        return {"review": review.model_dump(), "attempts": state.get("attempts", 0) + 1}

    def citations_step(state: ReviewState) -> dict:
        review = state["review"]
        # The explanation and every concern must each cite a real passage.
        texts = [review["explanation"], *review["concerns"]]
        ok = True
        for text in texts:
            cited = get_cited_numbers(text)
            if not cited or any(n < 1 or n > len(state["passages"]) for n in cited):
                ok = False
        return {"citations_ok": ok}

    def choose_next(state: ReviewState) -> str:
        if state["citations_ok"] or state["attempts"] >= MAX_REVIEW_ATTEMPTS:
            return "finish"
        return "write_review"

    def finish_step(state: ReviewState) -> dict:
        why = []
        if state["decision"] != "approve":
            why.append(f"The decision is {state['decision']}")
        why += [f"Failed check: {c['name']}" for c in state["checks"] if not c["passed"]]
        if not state["review"]["follows_rules"] or state["review"]["concerns"]:
            why.append("The review raised a concern")
        if not state["citations_ok"]:
            why.append("The review could not be backed by citations")
        return {"needs_human": bool(why), "human_reasons": why}

    graph = StateGraph(ReviewState)
    graph.add_node("score_case", score_step)
    graph.add_node("find_rules", rules_step)
    graph.add_node("run_checks", checks_step)
    graph.add_node("write_review", review_step)
    graph.add_node("check_citations", citations_step)
    graph.add_node("finish", finish_step)

    graph.add_edge(START, "score_case")
    graph.add_edge("score_case", "find_rules")
    graph.add_edge("find_rules", "run_checks")
    graph.add_edge("run_checks", "write_review")
    graph.add_edge("write_review", "check_citations")
    graph.add_conditional_edges("check_citations", choose_next, ["write_review", "finish"])
    graph.add_edge("finish", END)
    return graph.compile()
