"""Creates the language model. The model is chosen by one setting in .env."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

from second_opinion.tracing import setup_tracing

# Written as "provider:model". Set LLM_MODEL in .env to use another one.
DEFAULT_MODEL = "anthropic:claude-haiku-5-5"
MAX_ANSWER_TOKENS = 4000


def get_model_name() -> str:
    load_dotenv(".env")
    return os.environ.get("LLM_MODEL") or DEFAULT_MODEL


def get_model(name: str | None = None):
    """Return a LangChain chat model. Its API key is read from .env.

    name is only given when a program needs another model than the usual one.

    Tracing is set up here, so no program can use the model without the rules
    that hide private data.
    """
    setup_tracing()
    return init_chat_model(name or get_model_name(), max_tokens=MAX_ANSWER_TOKENS)
