"""Transparent keyword rules for English and common Hinglish phrases."""

import re

SAFETY = r"burning|smoke|electric shock|sparks|fire|gas leak|unsafe|karant|jalne|aag"
COMPLAINT = r"complain|consumer forum|rude|behavio[u]?r|extra.*cash|disappointed|leaking again|third visit"
REFUND = r"refund|money back|paise wapas|paisa wapas"
CANCEL = r"cancel|radd kar"
INSTALL = r"install|lagwana|fitting"
VENDOR = r"payment reminder|accounts|supplier|vendor|spares"
SALES = r"partnership|platform|demo|marketing|brands"
STATUS = r"status|technician|service|visit|scheduled|kab|update|aayega|hoga"


def classify(subject: str, body: str, ambiguous_id: bool = False) -> str:
    """Order matters: safety and complaints take precedence over routine service."""
    text = f"{subject} {body}".lower()
    for pattern, category in (
        (SAFETY, "safety issue"),
        (COMPLAINT, "complaint"),
        (REFUND, "refund"),
        (CANCEL, "cancellation"),
        (INSTALL, "installation"),
        (SALES, "sales/marketing"),
        (VENDOR, "vendor/finance"),
    ):
        if re.search(pattern, text):
            return category
    if ambiguous_id:
        return "missing or ambiguous information"
    if re.search(r"warranty|documents|aadhaar|aadhar", text):
        return "missing or ambiguous information"
    if re.search(STATUS, text):
        return "service status"
    return "missing or ambiguous information"


def assign_priority(category: str, text: str) -> str:
    if category == "safety issue":
        return "critical"
    if category == "complaint":
        return "high"
    if category in {"sales/marketing", "vendor/finance"}:
        return "low" if category == "sales/marketing" else "medium"
    if category == "service status" and re.search(
        r"nobody|still|again|took the day|wait|leave from work", text, re.IGNORECASE
    ):
        return "high"
    return "medium"
