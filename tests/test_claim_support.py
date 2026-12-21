"""Checks on the comparison table and on the citation check."""

import json

from second_opinion.domains.lending import citation_check, reason_comparison
from second_opinion.evaluation import claim_support
from second_opinion.evaluation.classification import likely_range


def test_likely_range_matches_a_hand_calculation():
    # 86 of 91: the Wilson interval is about 87.8% to 97.6%.
    low, high = likely_range(86, 91)
    assert abs(low - 0.878) < 0.002
    assert abs(high - 0.976) < 0.002


def test_likely_range_stays_between_0_and_1():
    assert likely_range(91, 91)[1] == 1.0
    assert likely_range(0, 91)[0] == 0.0


def test_comparison_lists_who_got_a_reason_wrong():
    mistake = {"id": "t1", "reason": "x", "correct": "vague", "predicted": "specific"}
    summaries = {"a": {"mistakes": [mistake]}, "b": {"mistakes": [mistake]}, "c": {"mistakes": []}}
    assert reason_comparison.find_shared_mistakes(summaries) == [
        {"id": "t1", "reason": "x", "wrong_for": ["a", "b"]}
    ]


def test_comparison_reads_all_four_saved_results():
    results = reason_comparison.load_results()
    assert len(results) == 4
    for result in results.values():
        summary = reason_comparison.summarize(result)
        assert summary["total"] == 91
        assert summary["right"] + len(summary["mistakes"]) == 91


def test_sentences_keep_their_citations():
    text = "Reasons must be specific [3]. The check passed. A notice is due in 30 days [4][1]."
    claims, uncited = claim_support.get_claims(text)
    assert claims == [
        {"claim": "Reasons must be specific [3].", "cited": [3]},
        {"claim": "A notice is due in 30 days [4][1].", "cited": [4, 1]},
    ]
    assert uncited == ["The check passed."]


def test_question_for_the_judge_has_claim_passages_and_case():
    question = claim_support.build_question("Claim [1].", ["first text", "second text"], "Decision: decline")
    assert "Passage 2:\nsecond text" in question
    assert question.endswith("The claim:\nClaim [1].")
    assert "Decision: decline" in question


def test_judge_returns_one_verdict_per_item():
    class FakeJudge:
        def with_structured_output(self, schema, method):
            return self

        def batch(self, requests, config):
            return [claim_support.Verdict(why="because", verdict="partly") for _ in requests]

    items = [{"claim": "a", "passages": ["p"], "case": "c"}] * 2
    assert claim_support.judge_claims(FakeJudge(), items) == [{"verdict": "partly", "why": "because"}] * 2
    assert claim_support.count_verdicts(["partly", "partly"]) == {"supported": 0, "partly": 2, "not_supported": 0}


def test_items_use_the_text_of_the_cited_passages():
    reviews = [
        {
            "case": "one",
            "case_text": "Decision: decline",
            "review": {
                "explanation": "Rule A applies [2]. No citation here.",
                "concerns": ["Rule B is broken [1][9]."],
            },
            "passages": [{"text": "text one"}, {"text": "text two"}],
        }
    ]
    items, uncited = citation_check.get_items(reviews)
    assert uncited == 1
    assert [item["passages"] for item in items] == [["text two"], ["text one"]]
    assert items[1]["part"] == "concern"
    assert items[1]["cited"] == [1]  # passage 9 does not exist


def test_examples_for_the_judge_are_valid():
    lines = citation_check.CALIBRATION_PATH.read_text(encoding="utf-8").splitlines()
    examples = [json.loads(line) for line in lines]
    assert len(examples) >= 10
    assert {example["expected"] for example in examples} == set(claim_support.VERDICTS)
    assert all(example["claim"] and example["passage"] for example in examples)
