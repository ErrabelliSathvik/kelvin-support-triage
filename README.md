# Kelvin AI Support Triage

A local prototype that turns the supplied support inbox into a review queue. It
uses deterministic rules and reply templates. It has no email sender, external
model, or live service integration.

## Run

Use Python 3.10 or newer from the project directory.

```powershell
python -m pip install -r requirements.txt
python -m app.main
python -m pytest
```

The application writes `output/triage_report.json` and prints a summary. The
runtime uses only the Python standard library. Pytest is the test dependency.
See [CLIENT_NOTE.md](CLIENT_NOTE.md) for the one-page client handoff.

## How it works

1. `app/main.py` reads and validates the inbox and ticket export. Invalid
   structure produces a short error without printing email contents.
2. `app/ticket_matcher.py` extracts complete five-digit SR IDs and looks them
   up in a dictionary built from the export. Partial IDs are never expanded.
   Multiple distinct IDs are treated as ambiguous.
3. `app/classifier.py` applies ordered keyword rules. Safety and complaints
   take precedence over routine requests. A separate function assigns priority.
   Common Romanized Hindi phrases are included.
4. The main pipeline groups messages sharing a service ID. Messages without an
   ID can also be grouped by normalized subject and body. A group can include
   follow-ups with different wording. Every email still gets its own record.
5. `app/response_generator.py` selects a fixed template. It never copies email
   bodies, names, phone numbers, or identity numbers into a reply. Commercial
   and finance mail have no customer reply draft.
6. The pipeline writes the report as a JSON array. Every record requires human
   review and has `auto_send_allowed` set to false.

## Interpreting the report

- `ticket_id` is the complete ID found in the message, or null. An ID may
  exist in the message without a match in the export.
- `matched_ticket` indicates an exact export match. `ticket_status` is the
  recorded snapshot status, or null when unavailable.
- The supplied export was taken at 7 AM IST on 11 December 2026. It is not a
  live view. The application compares recorded slot ends with the processing
  time in IST. It never confirms a visit or promises a refund date.
- `duplicate_group` links related messages for review. It is null for a
  message without a related message in the batch.
- `recommended_action` identifies the team or check needed. No action is
  executed. `suggested_reply` can be null when a customer response is unsuitable.
- `reasoning` explains the match and review decision without including raw
  customer text.

## Scope and limitations

The supplied data is fictional. Keep real inbox exports private and use
appropriate storage and retention controls. The input file itself may contain
sensitive information and should not be shared casually.

Keyword rules are intentionally small and can misclassify unfamiliar phrasing,
negation, or mixed intents. A reviewer should check every decision. The
prototype cannot verify identity, current dispatch schedules, refund eligibility,
or cancellation outcomes. A production deployment would need authorized
integrations and a reviewed process for handling personal data.

## Tests

`tests/test_triage.py` checks the full batch, privacy in generated output,
elapsed slots, repeated messages, incomplete IDs, Hinglish examples, safety
priority, and malformed input.
