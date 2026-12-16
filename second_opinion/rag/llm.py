"""Creates the language model. The model is chosen by one setting in .env."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

# Written as "provider:model". Set LLM_MODEL in .env to use another one.
DEFAULT_MODEL = "anthropic:claude-haiku-5-5"
MAX_ANSWER_TOKENS = 4000


def get_model_name() -> str:
    load_dotenv(".env")
    return os.environ.get("LLM_MODEL") or DEFAULT_MODEL


def get_model():
    """Return a LangChain chat model. Its API key is read from .env."""
    return init_chat_model(get_model_name(), max_tokens=MAX_ANSWER_TOKENS)
