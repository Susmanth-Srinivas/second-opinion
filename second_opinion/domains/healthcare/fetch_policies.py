"""Downloads the rules for hospital discharges from the government eCFR site.

Three public rules are saved as text in the policies folder:
  - what a hospital must do when it plans a discharge
  - the ban on discrimination when a tool supports decisions about patients
  - the program that lowers payments to hospitals with many readmissions

Run from the project root:
    python -m second_opinion.domains.healthcare.fetch_policies
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import requests

# The version of the rules that is downloaded. Change it to update.
VERSION_DATE = "2026-12-10"
ECFR_URL = "https://www.ecfr.gov/api/versioner/v1/full/{date}/title-{title}.xml?part={part}"
POLICY_FOLDER = Path("second_opinion/domains/healthcare/policies")

# One entry per file: where it comes from and which sections to keep.
DOCUMENTS = [
    {
        "file": "discharge_planning.md",
        "title": "Hospital Conditions of Participation: Discharge Planning (42 CFR 482.43)",
        "cfr_title": 42,
        "part": 482,
        "sections": ["482.43"],
    },
    {
        "file": "nondiscrimination.md",
        "title": "Nondiscrimination in Health Programs and Activities (45 CFR Part 92)",
        "cfr_title": 45,
        "part": 92,
        "sections": ["92.2", "92.101", "92.210"],
    },
    {
        "file": "readmissions_program.md",
        "title": "Hospital Readmissions Reduction Program (42 CFR Part 412, Subpart I)",
        "cfr_title": 42,
        "part": 412,
        "sections": ["412.150", "412.152", "412.154"],
    },
]


def get_text(element) -> str:
    """Return all the text inside an XML element as one clean line."""
    return " ".join("".join(element.itertext()).split())


def build_document(part, document: dict) -> str:
    """The chosen sections of one rule, one heading per section."""
    source = (
        f"https://www.ecfr.gov/current/title-{document['cfr_title']}/part-{document['part']}"
    )
    lines = [f"# {document['title']}", "", f"Source: {source}", f"Version: {VERSION_DATE}", ""]
    found = []
    for section in part.iter("DIV8"):
        if section.get("N") not in document["sections"]:
            continue
        found.append(section.get("N"))
        lines += [f"## {get_text(section.find('HEAD'))}", ""]
        for paragraph in section.iter("P"):
            lines += [get_text(paragraph), ""]
    if found != document["sections"]:
        raise ValueError(f"Expected sections {document['sections']}, found {found}")
    return "\n".join(lines)


def main() -> None:
    for document in DOCUMENTS:
        url = ECFR_URL.format(date=VERSION_DATE, title=document["cfr_title"], part=document["part"])
        response = requests.get(url, timeout=180)
        response.raise_for_status()
        text = build_document(ET.fromstring(response.content), document)

        path = POLICY_FOLDER / document["file"]
        path.write_text(text.rstrip() + "\n", encoding="utf-8")
        print(f"Saved {path} ({len(text.split()):,} words)")


if __name__ == "__main__":
    main()
