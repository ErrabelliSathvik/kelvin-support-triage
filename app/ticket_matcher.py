"""Extract complete service IDs and match only against the supplied snapshot."""

import re
from dataclasses import dataclass
from datetime import datetime

# Reject partial IDs such as SR-4011 and SR-401123.
SERVICE_ID = re.compile(r"(?<![\w-])SR[ -]?(\d{5})(?![\w-])", re.IGNORECASE)


@dataclass(frozen=True)
class TicketMatch:
    ticket_id: str | None
    ticket: dict | None
    ambiguous: bool = False


def extract_ids(text: str) -> list[str]:
    """Return distinct, complete IDs in order of appearance."""
    return list(dict.fromkeys(f"SR-{number}" for number in SERVICE_ID.findall(text)))


def build_ticket_index(tickets: list[dict]) -> dict[str, dict]:
    """Reject conflicting export rows instead of choosing one arbitrarily."""
    index = {}
    for ticket in tickets:
        if not isinstance(ticket, dict):
            raise ValueError("Each exported ticket must be an object.")
        identifier = ticket.get("ticket")
        if not isinstance(identifier, str) or not re.fullmatch(r"SR-\d{5}", identifier):
            raise ValueError("An exported ticket has an invalid ID.")
        if identifier in index:
            raise ValueError("The export contains duplicate ticket IDs.")
        index[identifier] = ticket
    return index


def match_ticket(text: str, index: dict[str, dict]) -> TicketMatch:
    ids = extract_ids(text)
    if len(ids) != 1:
        return TicketMatch(None, None, ambiguous=len(ids) > 1)
    return TicketMatch(ids[0], index.get(ids[0]))


def slot_has_ended(ticket: dict, as_of: datetime) -> bool:
    """Compare the recorded slot end with an aware processing timestamp."""
    try:
        end = str(ticket["slot"]).split("-")[1]
        end_time = datetime.strptime(end, "%H:%M").time()
        date = datetime.strptime(ticket["visit_date"], "%Y-%m-%d").date()
        return datetime.combine(date, end_time, tzinfo=as_of.tzinfo) <= as_of
    except (KeyError, ValueError, TypeError, IndexError):
        return False
