"""Finds words that point to a protected characteristic in a text.

The nondiscrimination rule for health programs (45 CFR Part 92) names race,
color, national origin, sex, age and disability. This list covers the ones a
discharge decision should never be explained with.

Age is not on the list. It is a clinical fact and one of the model's inputs,
so a review has to be able to talk about it. A separate check in review.py
sends a case to a person when age is one of the main factors.

This is a word list. It is fast and predictable, but it can miss an unusual
wording. That is why Claude and a person look at risky cases too.
"""

import re

PATTERNS = {
    "race or color": r"race|racial|ethnic\w*|skin color|color",
    "religion": r"religio\w*|church|mosque|synagogue|christian|muslim|jewish|hindu",
    "national origin": r"national origin|nationality|country of birth|foreign[- ]born",
    "sex": r"sex|sexual orientation|gender|male|female|man|men|woman|women|transgender",
    "disability": r"disabilit\w*|disabled|handicap\w*",
    "insurance or income": r"insur\w*|payer|medicaid|uninsured|income|poverty|welfare",
}


def find_protected_terms(text: str) -> list[str]:
    """Return the protected characteristics a text mentions, for example ["sex"]."""
    return [
        name
        for name, pattern in PATTERNS.items()
        if re.search(rf"\b(?:{pattern})\b", text, flags=re.IGNORECASE)
    ]
