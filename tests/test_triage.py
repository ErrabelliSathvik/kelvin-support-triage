"""Tests use invented data and the supplied snapshot."""

import json
from datetime import datetime

import pytest

import app.main as triage_main
from app.main import LOCAL_TZ, ROOT, load_input, process
from app.ticket_matcher import build_ticket_index, match_ticket


@pytest.fixture
def report():
    inbox, index = load_input(ROOT / "client-inbox.json")
    return process(inbox, index, datetime(2026, 12, 18, 12, tzinfo=LOCAL_TZ))


def test_all_messages_and_review_only(report):
    assert len(report) == 24
    assert len({row["email_id"] for row in report}) == 24
    assert all(row["requires_human_review"] and not row["auto_send_allowed"] for row in report)
    assert all(row["category"] and row["recommended_action"] and row["reasoning"] for row in report)
    assert all(row["suggested_reply"] for row in report
               if row["category"] not in {"vendor/finance", "sales/marketing"})


def test_main_writes_report(monkeypatch, tmp_path):
    inbox, index = load_input(ROOT / "client-inbox.json")
    monkeypatch.setattr(triage_main, "ROOT", tmp_path)
    monkeypatch.setattr(triage_main, "load_input", lambda _: (inbox, index))
    assert triage_main.main() == 0
    rows = json.loads((tmp_path / "output" / "triage_report.json").read_text(encoding="utf-8"))
    assert [row["email_id"] for row in rows] == [email["id"] for email in inbox]


def test_sensitive_number_never_appears_in_output():
    number = "1234 5678 9012"
    inbox = [{"id": "m01", "subject": "Warranty documents",
              "body": f"Aadhaar {number}, ticket SR-40141"}]
    index = build_ticket_index([{"ticket": "SR-40141", "status": "awaiting_documents"}])
    result = json.dumps(process(inbox, index, datetime.now(LOCAL_TZ)))
    assert number not in result
    assert number.replace(" ", "") not in result


def test_elapsed_slot_is_not_confirmed(report):
    row = next(row for row in report if row["email_id"] == "m01")
    assert "elapsed" in row["reasoning"]
    assert "confirm" in row["suggested_reply"]
    assert "10:00" not in row["suggested_reply"]
    assert "scheduled" not in row["suggested_reply"]


def test_related_followups_are_grouped_without_dropping_rows(report):
    rows = {row["email_id"]: row for row in report}
    assert {rows[key]["duplicate_group"] for key in ("m01", "m07", "m15")} == {"dup-m01"}
    assert rows["m12"]["duplicate_group"] == rows["m22"]["duplicate_group"] == "dup-m12"


def test_identical_messages_without_ticket_are_grouped():
    inbox = [
        {"id": "m01", "subject": "Refund", "body": "Please help"},
        {"id": "m02", "subject": "Re: Refund", "body": "Please help"},
    ]
    rows = process(inbox, {}, datetime.now(LOCAL_TZ))
    assert [row["duplicate_group"] for row in rows] == ["dup-m01", "dup-m01"]


def test_partial_and_unknown_ids_do_not_match(report):
    rows = {row["email_id"]: row for row in report}
    assert rows["m14"]["ticket_id"] is None
    assert not rows["m14"]["matched_ticket"]
    index = build_ticket_index([{"ticket": "SR-40112"}])
    assert match_ticket("SR-4011", index).ticket is None
    assert match_ticket("SR-40119", index).ticket is None
    assert match_ticket("SR-40112 and SR-40119", index).ambiguous


def test_safety_and_hinglish(report):
    rows = {row["email_id"]: row for row in report}
    assert rows["m11"]["priority"] == "critical"
    assert rows["m04"]["ticket_id"] == "SR-40130"
    assert rows["m24"]["ticket_id"] == "SR-40133"
    assert rows["m08"]["category"] == "missing or ambiguous information"


def test_malformed_input_is_rejected_without_echoing_content(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"inbox": "private text"}', encoding="utf-8")
    with pytest.raises(ValueError, match="invalid structure") as error:
        load_input(path)
    assert "private text" not in str(error.value)
