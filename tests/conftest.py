"""Shared test helpers."""

import os

# Tests must never send traces. load_dotenv does not replace a value that is set.
os.environ["LANGSMITH_TRACING"] = "false"
# The same trick keeps the API key of .env out of the tests. Tests that are
# about the key set it themselves.
os.environ["API_KEY"] = ""

import psycopg
import pytest
from dotenv import load_dotenv


@pytest.fixture(scope="session")
def database_url():
    """The project database address. Tests that need it are skipped without it."""
    load_dotenv(".env")
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    try:
        psycopg.connect(url, connect_timeout=3).close()
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running")
    return url
