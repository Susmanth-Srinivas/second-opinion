"""Sends a trace of every agent run to LangSmith, without private loan data.

A trace shows each step of a run: what went in, what came out, how long it
took and how many tokens it used. LangChain and LangGraph record the steps by
themselves once tracing is on.

Tracing is on when LANGSMITH_API_KEY is in .env. LANGSMITH_TRACING=false
turns it off.
"""

import os

import langsmith
from dotenv import load_dotenv

DEFAULT_PROJECT = "second-opinion"
HIDDEN = "[hidden]"

# The application, the exact value behind a reason, and what the reviewer typed.
PRIVATE_KEYS = {"application", "value", "reviewer", "note"}


def hide_private_data(data):
    """Replace private values, however deep they sit in the trace."""
    if isinstance(data, dict):
        return {
            key: HIDDEN if key in PRIVATE_KEYS else hide_private_data(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [hide_private_data(item) for item in data]
    return data


def shorten_errors(runs):
    """Keep only the type of an error, such as "ValueError".

    The full text can contain the value that caused the error and file paths.
    """
    for run in runs:
        if run.get("error"):
            run["error"] = run["error"].split("(")[0].splitlines()[0]
    return runs


def is_enabled() -> bool:
    has_key = bool(os.environ.get("LANGSMITH_API_KEY"))
    return has_key and os.environ.get("LANGSMITH_TRACING", "true").lower() != "false"


def setup_tracing() -> bool:
    """Turn tracing on or off for the whole program. Returns True if it is on."""
    load_dotenv(".env")
    if not is_enabled():
        langsmith.configure(enabled=False)
        return False
    # The project is set as an environment variable because the API handles
    # requests in other threads, and those only see settings made this way.
    os.environ["LANGSMITH_PROJECT"] = os.environ.get("LANGSMITH_PROJECT") or DEFAULT_PROJECT
    client = langsmith.Client(
        anonymizer=hide_private_data,
        process_buffered_run_ops=shorten_errors,
        run_ops_buffer_size=1,  # send each step right away, or the last ones get stuck
    )
    langsmith.configure(enabled=True, client=client)
    return True
