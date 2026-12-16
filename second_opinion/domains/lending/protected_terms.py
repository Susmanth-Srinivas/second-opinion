"""Finds words that point to a protected characteristic in a text.

Regulation B calls these "prohibited bases". A credit decision may not be
explained with them, so the guardrails look for them in every reason and in
every explanation the language model writes.

This is a word list. It is fast and predictable, but it can miss an unusual
wording. That is why Claude and a person look at risky cases too.
"""

import re

PATTERNS = {
    "race or color": r"race|racial|ethnic\w*|skin color|color",
    "religion": r"religio\w*|church|mosque|synagogue|christian|muslim|jewish|hindu",
    "national origin": r"national origin|nationality|country of birth|foreign[- ]born",
    "sex": (
        r"sex|sexual orientation|gender|male|female|man|men|woman|women|"
        r"transgender|pregnan\w*|child-?bearing"
    ),
    "marital status": (
        r"marital|married|unmarried|divorc\w*|widow\w*|spouse|husband|wife|"
        r"single (?:person|applicant|parent|mother|father)"
    ),
    "age": (
        r"age|aged|elderly|years? old|year-old|date of birth|birth ?date|senior citizens?|"
        r"(?:older|younger|young) (?:applicants?|borrowers?|persons?|people)"
    ),
    "public assistance income": (
        r"public assistance|welfare|food stamps|social security|medicaid|unemployment benefits?"
    ),
    "location": r"zip ?codes?|postal codes?|neighbou?rhoods?",
}

# The age of an account is normal credit information, not a person's age.
ALLOWED = r"accounts? age|(?:average )?age of (?:the |an |each |all )?(?:\w+ ){0,2}(?:accounts?|credit lines?)"


def find_protected_terms(text: str) -> list[str]:
    """Return the protected characteristics a text mentions, for example ["age"]."""
    text = re.sub(rf"\b(?:{ALLOWED})\b", " ", text, flags=re.IGNORECASE)
    return [
        name
        for name, pattern in PATTERNS.items()
        if re.search(rf"\b(?:{pattern})\b", text, flags=re.IGNORECASE)
    ]
