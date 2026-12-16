"""Checks on the RAG answers. A stand-in replaces the language model."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from second_opinion.rag import answer, llm

PASSAGES = [
    {"id": "rule-0001", "document": "Rule", "section": "Notices", "text": "Tell the applicant why."},
    {"id": "rule-0002", "document": "Rule", "section": "Records", "text": "Keep records 25 months."},
]


def ask(reply):
    model = GenericFakeChatModel(messages=iter([AIMessage(content=reply)]))
    return answer.answer_question(model, "What must a lender do?", PASSAGES)


def test_passages_are_numbered_from_one():
    text = answer.format_passages(PASSAGES)
    assert text.startswith("[1] Rule\nTell the applicant why.")
    assert "[2] Rule\nKeep records 25 months." in text


def test_prompt_holds_the_passages_and_the_question():
    messages = answer.PROMPT.format_messages(passages="[1] some rule", question="Why?")
    assert "Use only the numbered passages" in messages[0].content
    assert "[1] some rule" in messages[1].content
    assert "Why?" in messages[1].content


def test_cited_numbers_are_found_in_both_styles():
    assert answer.get_cited_numbers("A [2]. B [1, 2]. C [3][1].") == [2, 1, 3]
    assert answer.get_cited_numbers("No citations here.") == []


def test_good_answer_returns_the_sources_it_cites():
    result = ask("Give the reasons [1].")
    assert result["status"] == "answered"
    assert result["citations"] == [
        {"number": 1, "id": "rule-0001", "document": "Rule", "section": "Notices"}
    ]


def test_made_up_citation_is_caught():
    result = ask("Give the reasons [1]. Pay a fee [7].")
    assert result["status"] == "bad_citations"
    assert [citation["number"] for citation in result["citations"]] == [1]


def test_answer_without_citations_is_caught():
    assert ask("Give the reasons.")["status"] == "bad_citations"


def test_model_can_say_it_does_not_know():
    result = ask(answer.NO_ANSWER)
    assert result["status"] == "no_answer"
    assert result["citations"] == []


def test_model_is_chosen_by_one_setting(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "other:model")
    assert llm.get_model_name() == "other:model"
    monkeypatch.setenv("LLM_MODEL", "")
    assert llm.get_model_name() == llm.DEFAULT_MODEL
