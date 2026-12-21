"""Who may call the API, and how often.

Every review costs money, because it calls a language model. So the public
API asks for a key and limits the number of requests per minute.

The key is read from the API_KEY setting. Without that setting the check is
off, which is how the tests and a first local try work.
"""

import os
import secrets
import threading
import time
from collections import deque

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

MAX_REQUESTS_PER_MINUTE = 20

# Makes the "Authorize" button appear on the /docs page.
key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# The times of the requests in the last minute. It lives in memory, so it is
# per container and starts empty after a restart.
recent_requests: deque = deque()
lock = threading.Lock()


def too_many_requests(now: float) -> bool:
    """Record a request at time now. True if the limit was already reached."""
    with lock:
        while recent_requests and now - recent_requests[0] >= 60:
            recent_requests.popleft()
        if len(recent_requests) >= MAX_REQUESTS_PER_MINUTE:
            return True
        recent_requests.append(now)
        return False


def check_access(key: str | None = Security(key_header)) -> None:
    """Refuse a request without the right key, or one over the limit."""
    expected = os.environ.get("API_KEY")
    if not expected:
        return
    # compare_digest takes the same time for a right and a wrong key, so the
    # time it takes does not help someone who is guessing.
    if not key or not secrets.compare_digest(key, expected):
        raise HTTPException(status_code=401, detail="Missing or wrong API key")
    if too_many_requests(time.monotonic()):
        raise HTTPException(
            status_code=429,
            detail=f"More than {MAX_REQUESTS_PER_MINUTE} requests in a minute. Try again shortly.",
            headers={"Retry-After": "60"},
        )
