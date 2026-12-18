"""Run with python -m app.main from the project root."""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.classifier import assign_priority, classify
from app.response_generator import generate_reply
from app.ticket_matcher import build_ticket_index, match_ticket, slot_has_ended

ROOT = Path(__file__).resolve().parent.parent
LOCAL_TZ = timezone(timedelta(hours=5, minutes=30))
STATUSES = {"scheduled", "awaiting_part", "closed", "unassigned", "awaiting_documents"}
CATEGORY_REASONS = {
    "service status": "The customer is asking for a service update.",
    "refund": "Refund eligibility and payment records need verification.",
    "complaint": "The reported experience needs specialist investigation.",
    "safety issue": "The reported hazard needs urgent assessment.",
    "cancellation": "The cancellation request needs an authorized decision.",
    "installation": "Installation requirements and availability need checking.",
    "vendor/finance": "The invoice or payment request needs finance verification.",
    "sales/marketing": "The message is a commercial enquiry.",
    "missing or ambiguous information": "The request needs clarification or document review.",
}


def load_input(path: Path) -> tuple[list[dict], dict[str, dict]]:
    """Validate fields used by the pipeline without printing message contents."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        inbox = data["inbox"]
        export = data["open_tickets_export"]
        tickets = export["tickets"]
        snapshot = datetime.fromisoformat(export["exported_at"])
        if snapshot.tzinfo is None or not isinstance(inbox, list) or not isinstance(tickets, list):
            raise ValueError
        seen = set()
        for email in inbox:
            if not isinstance(email, dict):
                raise ValueError
            identifier = email.get("id")
            if (not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", identifier)
                    or re.search(r"\d(?:[-_ ]?\d){11}", identifier) or identifier in seen):
                raise ValueError
            if not all(isinstance(email.get(key), str) for key in ("subject", "body")):
                raise ValueError
            seen.add(identifier)
        return inbox, build_ticket_index(tickets)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise ValueError("Input could not be read or has an invalid structure.") from exc


def recommend_action(category: str, matched: bool, ambiguous: bool, expired: bool,
                     has_id: bool = False) -> str:
    actions = {
        "safety issue": "Urgently route to the safety team for assessment.",
        "complaint": "Route to a complaint specialist for investigation.",
        "refund": "Ask the payments team to verify return and refund records.",
        "cancellation": "Ask the service team to review the cancellation request.",
        "installation": "Route to installation support to verify requirements.",
        "vendor/finance": "Forward to finance for invoice verification.",
        "sales/marketing": "Route to the commercial inbox for review.",
    }
    if category in actions:
        return actions[category]
    if ambiguous:
        return "Ask for the complete service request ID."
    if not matched:
        if has_id:
            return "Ask the service team to locate the supplied ID in current records."
        return "Ask the service team to verify the request or obtain its ID."
    if expired:
        return "Ask dispatch to check the elapsed slot and current service record."
    if category == "missing or ambiguous information":
        return "Ask the service team to review the submitted information."
    return "Ask the service team to verify the current record and schedule."


def process(inbox: list[dict], index: dict[str, dict], as_of: datetime) -> list[dict]:
    """Keep every message, grouping repeated ticket references for review."""
    prepared = []
    groups = defaultdict(list)
    for email in inbox:
        text = email["subject"] + " " + email["body"]
        match = match_ticket(text, index)
        # A partial SR reference must never be treated as a full ticket ID.
        partial = bool(re.search(r"\bSR[ -]?\d{1,4}(?!\d)", text, re.IGNORECASE))
        ambiguous = match.ambiguous or (partial and match.ticket_id is None)
        category = classify(email["subject"], email["body"], ambiguous)
        # Without a ticket, generic status requests need clarification.
        if category == "service status" and match.ticket_id is None:
            category = "missing or ambiguous information"
        # Ticket references connect follow-ups. Identical messages without
        # a ticket can still be grouped using normalized text.
        if match.ticket_id:
            group_key = ("ticket", match.ticket_id)
        else:
            subject = re.sub(r"^(re:\s*)+", "", email["subject"].strip(), flags=re.IGNORECASE)
            group_key = ("message", " ".join(subject.lower().split()),
                         " ".join(email["body"].lower().split()))
        prepared.append((email, text, match, ambiguous, category, group_key))
        groups[group_key].append(email["id"])

    records = []
    for email, text, match, ambiguous, category, group_key in prepared:
        ticket = match.ticket
        status = ticket.get("status") if ticket else None
        if not isinstance(status, str) or status not in STATUSES:
            status = None
        expired = bool(ticket and status == "scheduled" and slot_has_ended(ticket, as_of))
        group = groups[group_key]
        reasoning = [CATEGORY_REASONS[category]]
        if ticket:
            reasoning.append("Exact ID matched the historical 7 AM export.")
            if expired:
                reasoning.append("The recorded visit slot has elapsed; verify with dispatch.")
            elif status == "awaiting_part":
                reasoning.append("The snapshot recorded a pending part.")
            elif status == "closed":
                reasoning.append("The snapshot marked the service ticket closed; this does not resolve a complaint.")
            elif status == "awaiting_documents":
                reasoning.append("The snapshot recorded pending documents; use the approved review process.")
            else:
                reasoning.append("Current status and visit details need verification.")
        elif ambiguous:
            reasoning.append("The service ID is incomplete or multiple IDs were supplied.")
        else:
            reasoning.append("No exact service ticket match is available.")
        if len(group) > 1:
            reasoning.append("Related or repeated messages are grouped for review.")
        reasoning.append("Human review is required before any reply or action.")
        records.append({
            "email_id": email["id"],
            "category": category,
            "ticket_id": match.ticket_id,
            "priority": assign_priority(category, text),
            "ticket_status": status,
            "matched_ticket": ticket is not None,
            "duplicate_group": f"dup-{group[0]}" if len(group) > 1 else None,
            "recommended_action": recommend_action(
                category, ticket is not None, ambiguous, expired, match.ticket_id is not None
            ),
            "suggested_reply": generate_reply(
                category, ticket is not None, ambiguous, status=status, expired=expired,
                hinglish=bool(re.search(r"\b(kab|hoga|aayega|bhaiya|batao)\b", text, re.IGNORECASE)),
            ),
            "requires_human_review": True,
            "auto_send_allowed": False,
            "reasoning": " ".join(reasoning),
        })
    return records


def main() -> int:
    try:
        inbox, index = load_input(ROOT / "client-inbox.json")
        records = process(inbox, index, datetime.now(LOCAL_TZ))
        output = ROOT / "output" / "triage_report.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (ValueError, OSError):
        print("Unable to process input or write the report. Check the input and output paths.", file=sys.stderr)
        return 1
    print(f"Processed {len(records)} emails. All require human review. Report: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
