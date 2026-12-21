"""Settings that are read from the environment."""

import os
from urllib.parse import quote


def get_database_url() -> str:
    """Return the address of the PostgreSQL database.

    On a laptop and in Docker, DATABASE_URL holds the whole address. In the
    cloud the password is kept in a secret store and arrives on its own, so
    the address is put together here from its parts.
    """
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    # quote() makes a password with characters such as @ or / safe in an address.
    user = quote(os.environ["DB_USER"], safe="")
    password = quote(os.environ["DB_PASSWORD"], safe="")
    host = os.environ["DB_HOST"]
    port = os.environ.get("DB_PORT", "5432")
    name = os.environ["DB_NAME"]
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"
