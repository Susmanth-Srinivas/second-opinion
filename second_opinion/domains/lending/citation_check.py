"""Checks whether the rules the review agent cites support what it claims.

Step 1 runs the agent and saves each review with the passages it was given.
Step 2 gives every sentence that cites a passage to a judge model.

Run from the project root (uses a small amount of API credit). The name says
which run it is, so runs before and after a change can be compared:
    python -m second_opinion.domains.lending.citation_check after_1
"""

import json
import sys
from pathlib import Path

from second_opinion.agent.graph import build_graph, format_case
from second_opinion.domains.lending import agent_check, review
from second_opinion.domains.lending.protected_terms import find_protected_terms
from second_opinion.domains.lending.schema import LoanApplication
from second_opinion.domains.lending.scorer import load_scorer, score_application
from second_opinion.evaluation import claim_support
from second_opinion.rag import vector_store
from second_opinion.rag.llm import get_model, get_model_name

REPORTS = Path("reports")
CALIBRATION_PATH = Path("evals/lending/judge_calibration.jsonl")
EXAMPLE_PATH = Path("examples/lending_application.json")

# The judge is a different and stronger model than the one that wrote the reviews.
JUDGE_MODEL = "anthropic:claude-sonnet-5-5"


def collect_reviews() -> list[dict]:
    """Run the agent on the example loan and on the planted mistakes."""
    client = vector_store.get_client()
    model = get_model()
    example = LoanApplication(**json.loads(EXAMPLE_PATH.read_text(encoding="utf-8")))
    cases = [("example loan", score_application(load_scorer(), example))]
    for name, text in agent_check.PLANTED_MISTAKES.items():
        cases.append((f"planted: {name}", agent_check.make_planted_case(text)))

    reviews = []
    for name, case in cases:
        graph = build_graph(
            model=model,
            instructions=review.INSTRUCTIONS,
            score_case=lambda application, case=case: case,
            find_rules=lambda decision, reasons: review.find_rules(client, decision),
            run_checks=review.check_features,
            find_protected_terms=find_protected_terms,
        )
        result = graph.invoke({"application": {}})
        reviews.append(
            {
                "case": name,
                "case_text": format_case(result),
                "review": result["review"],
                "citations_ok": result["citations_ok"],
                "passages": [
                    {"number": number, "document": p["document"], "section": p["section"], "text": p["text"]}
                    for number, p in enumerate(result["passages"], start=1)
                ],
            }
        )
        print(f"reviewed: {name}")
    return reviews


def get_items(reviews: list[dict]) -> tuple[list[dict], int]:
    """Turn the reviews into one item per sentence that cites a passage."""
    items, uncited_total = [], 0
    for entry in reviews:
        texts = [("explanation", entry["review"]["explanation"])]
        texts += [("concern", concern) for concern in entry["review"]["concerns"]]
        for part, text in texts:
            claims, uncited = claim_support.get_claims(text)
            uncited_total += len(uncited)
            for claim in claims:
                # A citation of a passage that does not exist is skipped here.
                # Week 2 already catches those in code.
                cited = [n for n in claim["cited"] if 1 <= n <= len(entry["passages"])]
                items.append(
                    {
                        "case": entry["case"],
                        "part": part,
                        "claim": claim["claim"],
                        "cited": cited,
                        "passages": [entry["passages"][n - 1]["text"] for n in cited],
                        "case_text": entry["case_text"],
                    }
                )
    return items, uncited_total


def judge(model, items: list[dict]) -> list[dict]:
    questions = [
        {"claim": item["claim"], "passages": item["passages"], "case": item["case_text"]}
        for item in items
    ]
    return claim_support.judge_claims(model, questions)


def check_the_judge(model) -> dict:
    """Run the judge on claims whose right answer is known."""
    lines = CALIBRATION_PATH.read_text(encoding="utf-8").splitlines()
    examples = [json.loads(line) for line in lines if line.strip()]
    questions = [{"claim": e["claim"], "passages": [e["passage"]], "case": "No case."} for e in examples]
    verdicts = claim_support.judge_claims(model, questions)
    wrong = [
        {"id": e["id"], "claim": e["claim"], "expected": e["expected"], **v}
        for e, v in zip(examples, verdicts)
        if v["verdict"] != e["expected"]
    ]
    return {"examples": len(examples), "right": len(examples) - len(wrong), "wrong": wrong}


def main(name: str) -> None:
    reviews_path = REPORTS / f"lending_citation_reviews_{name}.json"
    results_path = REPORTS / f"lending_citation_check_{name}.json"

    if reviews_path.exists():
        reviews = json.loads(reviews_path.read_text(encoding="utf-8"))
        print(f"Using the {len(reviews)} saved reviews in {reviews_path}")
    else:
        reviews = collect_reviews()
        reviews_path.write_text(json.dumps(reviews, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    judge_model = get_model(JUDGE_MODEL)
    judge_check = check_the_judge(judge_model)
    items, uncited = get_items(reviews)
    verdicts = judge(judge_model, items)

    claims = [
        {"case": item["case"], "part": item["part"], "claim": item["claim"], "cited": item["cited"], **verdict}
        for item, verdict in zip(items, verdicts)
    ]
    results = {
        "run": name,
        "concerns_raised": sum(bool(entry["review"]["concerns"]) for entry in reviews),
        "writer_model": get_model_name(),
        "judge_model": JUDGE_MODEL,
        "judge_check": judge_check,
        "reviews": len(reviews),
        "sentences_with_a_citation": len(claims),
        "sentences_without_a_citation": uncited,
        "verdicts": claim_support.count_verdicts([claim["verdict"] for claim in claims]),
        "claims": claims,
    }
    results_path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Judge on known examples: {judge_check['right']} of {judge_check['examples']} right")
    print(f"Sentences with a citation: {len(claims)}, without: {uncited}")
    print(f"Verdicts: {results['verdicts']}")
    for claim in claims:
        if claim["verdict"] != "supported":
            print(f"  {claim['verdict']}: {claim['claim']}\n      why: {claim['why']}")


if __name__ == "__main__":
    main(sys.argv[1])
