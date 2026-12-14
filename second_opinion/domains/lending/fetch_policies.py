"""Downloads Regulation B from the government eCFR site and saves it as text.

Regulation B is the rule that implements the Equal Credit Opportunity Act.
It is a public document. Three files are written to the policies folder:
the rule itself, the official interpretations, and the sample notices.

Run from the project root:
    python -m second_opinion.domains.lending.fetch_policies
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import requests

# The version of the regulation that is downloaded. Change it to update.
VERSION_DATE = "2026-12-10"
ECFR_URL = f"https://www.ecfr.gov/api/versioner/v1/full/{VERSION_DATE}/title-12.xml?part=1002"
SOURCE_URL = "https://www.ecfr.gov/current/title-12/chapter-X/part-1002"
POLICY_FOLDER = Path("second_opinion/domains/lending/policies")

# Subpart A is the part about credit decisions. Subpart B is about collecting
# data on small business loans, which this project does not use.
LAST_SUBPART_A_SECTION = 16


def get_text(element) -> str:
    """Return all the text inside an XML element as one clean line."""
    return " ".join("".join(element.itertext()).split())


def make_header(title: str) -> list[str]:
    return [f"# {title}", "", f"Source: {SOURCE_URL}", f"Version: {VERSION_DATE}", ""]


def is_subpart_a(section_number: str) -> bool:
    """True for 1002.1 to 1002.16."""
    return int(section_number.split(".")[1]) <= LAST_SUBPART_A_SECTION


def build_rule(part) -> str:
    """The sections of Subpart A, one heading per section."""
    lines = make_header("Regulation B (12 CFR Part 1002), Subpart A")
    for section in part.iter("DIV8"):
        if not is_subpart_a(section.get("N")):
            continue
        lines += [f"## {get_text(section.find('HEAD'))}", ""]
        for paragraph in section.iter("P"):
            lines += [get_text(paragraph), ""]
    return "\n".join(lines)


def build_interpretations(supplement) -> str:
    """The official comments on Subpart A, one heading per section."""
    lines = make_header("Regulation B Official Interpretations (Supplement I to 12 CFR Part 1002)")
    keep = False
    for element in supplement:
        if element.tag == "HD2":
            heading = get_text(element)  # for example "Section 1002.9—Notifications"
            section_number = heading.split("—")[0].replace("Section ", "")
            keep = is_subpart_a(section_number)
            if keep:
                lines += [f"## Official interpretation of {heading}", ""]
        elif keep and element.tag == "HD3":
            lines += [f"### {get_text(element)}", ""]
        elif keep and element.tag == "P":
            lines += [get_text(element), ""]
    return "\n".join(lines)


def build_sample_notices(appendix) -> str:
    """The sample notices of Appendix C, one heading per form."""
    lines = make_header("Regulation B Sample Notification Forms (Appendix C to 12 CFR Part 1002)")
    lines += ["## Appendix C: about the sample forms", ""]
    for element in appendix:
        text = get_text(element)
        if element.tag == "HD1" and text.startswith("Form C-"):
            lines += [f"## {text}", ""]
        elif element.tag == "HD1" and not text.startswith("Appendix C"):
            lines += [f"### {text}", ""]
        elif element.tag in ("P", "FP") and text:
            lines += [text, ""]
    return "\n".join(lines)


def find_appendix(part, name_start: str):
    for appendix in part.iter("DIV9"):
        if appendix.get("N").startswith(name_start):
            return appendix
    raise ValueError(f"{name_start} was not found in the downloaded file")


def main() -> None:
    response = requests.get(ECFR_URL, timeout=120)
    response.raise_for_status()
    part = ET.fromstring(response.content)

    files = {
        "regulation_b.md": build_rule(part),
        "regulation_b_interpretations.md": build_interpretations(find_appendix(part, "Supplement I")),
        "regulation_b_sample_notices.md": build_sample_notices(find_appendix(part, "Appendix C")),
    }
    for name, text in files.items():
        path = POLICY_FOLDER / name
        path.write_text(text.rstrip() + "\n", encoding="utf-8")
        print(f"Saved {path} ({len(text.split()):,} words)")


if __name__ == "__main__":
    main()
