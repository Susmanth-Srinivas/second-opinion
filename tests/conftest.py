"""Shared test helpers."""

import os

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
