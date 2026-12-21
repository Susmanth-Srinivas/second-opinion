"""Checks on how the database address is found."""

import psycopg

from second_opinion import settings


def test_whole_address_is_used_when_it_is_set(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost:5432/second_opinion")
    assert settings.get_database_url() == "postgresql://localhost:5432/second_opinion"


def test_address_is_built_from_parts_in_the_cloud(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_USER", "second_opinion")
    monkeypatch.setenv("DB_PASSWORD", "p@ss/word:1")
    monkeypatch.setenv("DB_HOST", "db.example.internal")
    monkeypatch.setenv("DB_NAME", "second_opinion")
    url = settings.get_database_url()
    assert url == "postgresql://second_opinion:p%40ss%2Fword%3A1@db.example.internal:5432/second_opinion"
    # PostgreSQL's own reader gets the original password back.
    assert psycopg.conninfo.conninfo_to_dict(url)["password"] == "p@ss/word:1"
