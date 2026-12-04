#!/usr/bin/env python3
"""Tests for the Notice-to-Deadline Agent.

Runs the agent over samples/ with a fixed --today (2026-12-01) and asserts
the extracted deadline (normalized to IST), category, urgency and next
action for every sample, plus unit checks for timezone conversion,
relative dates, sorting and JSON shape. A second block pins the
hardening cases: impossible dates must never crash the pipeline,
metadata-only notices must not invent deadlines, multi-deadline
notices keep every plausible deadline, US DST boundaries are exact,
ranges resolve to their end date, and the Olostep fetch layer works
offline against a recorded-shape response and a fake opener.

No test framework needed: python3 test_agent.py
Exits 0 only if every assertion passes.
"""

from __future__ import annotations

import io
import json
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).parent))
import agent  # noqa: E402
import olostep_fetch  # noqa: E402

TODAY = date(2026, 12, 1)
SAMPLES = Path(__file__).parent / "samples"

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def load(filename: str) -> dict:
    text = (SAMPLES / filename).read_text(encoding="utf-8")
    return agent.parse_notice(text, Path(filename).stem, TODAY)


def expect(filename: str, deadline_prefix: str, category: str, urgency: str,
           action_fragment: str) -> None:
    item = load(filename)
    check(f"{filename}: deadline {deadline_prefix}",
          (item["deadline_ist"] or "").startswith(deadline_prefix),
          f"got {item['deadline_ist']}")
    check(f"{filename}: category {category}",
          item["category"] == category, f"got {item['category']}")
    check(f"{filename}: urgency {urgency}",
          item["urgency"] == urgency, f"got {item['urgency']}")
    check(f"{filename}: action mentions '{action_fragment}'",
          action_fragment.lower() in item["next_action"].lower(),
          f"got '{item['next_action']}'")


def found_date(text: str):
    found = agent.find_deadline(text, TODAY)
    return found[0] if found else None


def main() -> int:
    print("Sample notices (today = 2026-12-01 IST):")

    # 1. Groww-style SIP AutoPay reminder: due 4 Dec 2026, this week.
    expect("01-groww-sip-autopay.txt", "2026-12-04", "investment",
           "this-week", "AutoPay")

    # 2. Hackathon mail: submissions close 6 Dec 23:59 IST.
    expect("02-hackathon-deadline.txt", "2026-12-06T23:59", "hackathon",
           "this-week", "submit")

    # 3. Electricity bill: due 16 Nov 2026 -> overdue.
    expect("03-electricity-bill.txt", "2026-11-16", "bill",
           "overdue", "Pay the bill")

    # 4. IPO allotment: refund date 25/11/2026 -> overdue, verify refund.
    expect("04-ipo-allotment.txt", "2026-11-25", "investment",
           "overdue", "refund")

    # 5. Workshop today: 1 December, 4:30 PM IST -> due-today.
    expect("05-workshop-invite.txt", "2026-12-01T16:30", "hackathon",
           "due-today", "workshop")

    # 6. 2FA warning: 1 Dec 2026 00:00 UTC -> 05:30 IST same day.
    expect("06-2fa-warning.txt", "2026-12-01T05:30", "other",
           "due-today", "two-factor")

    # 7. Credits close 1 Dec 12:00 PM PT (PST, UTC-8) -> 2 Dec 01:30 IST.
    expect("07-credits-close-pt.txt", "2026-12-02T01:30", "hackathon",
           "this-week", "credits")

    # 8. Relative date: trial ends in 3 days -> 4 Dec 2026.
    expect("08-trial-relative.txt", "2026-12-04", "other",
           "this-week", "trial")

    print("\nUnit checks:")

    # PT -> IST conversion across the date line (December = PST).
    dt = agent.to_ist(datetime(2026, 12, 1, 12, 0), "PT")
    check("PT 1 Dec 12:00 -> IST 2 Dec 01:30",
          dt.isoformat() == "2026-12-02T01:30:00+05:30", f"got {dt.isoformat()}")

    # UTC -> IST same-day conversion.
    dt = agent.to_ist(datetime(2026, 12, 1, 0, 0), "UTC")
    check("UTC 1 Dec 00:00 -> IST 1 Dec 05:30",
          dt.isoformat() == "2026-12-01T05:30:00+05:30", f"got {dt.isoformat()}")

    # Year-less date in the near past stays this year (overdue, not next year).
    found = agent.find_deadline("Your bill is due 16 Nov. Please pay.", TODAY)
    check("year-less 'due 16 Nov' -> 2026-11-16",
          found is not None and found[0].date() == date(2026, 11, 16),
          f"got {found}")

    # Year-less January date seen in December means next year.
    found = agent.find_deadline("Registration closes 4 Jan. Hurry.", TODAY)
    check("year-less 'closes 4 Jan' -> 2027-01-04",
          found is not None and found[0].date() == date(2027, 1, 4),
          f"got {found}")

    # Relative 'tomorrow' anchored to --today.
    found = agent.find_deadline("Your workshop is tomorrow. Join us.", TODAY)
    check("'tomorrow' -> 2026-12-02",
          found is not None and found[0].date() == date(2026, 12, 2),
          f"got {found}")

    # A notice with no date yields no deadline, not a crash.
    item = agent.parse_notice("Subject: Hello\n\nJust saying hi, no dates here.", "x", TODAY)
    check("no-date notice -> deadline None", item["deadline_ist"] is None,
          f"got {item['deadline_ist']}")

    # Full pipeline: checklist sorted by deadline, overdue first.
    items = agent.ingest_folder(SAMPLES, TODAY)
    checklist = agent.build_checklist(items, TODAY)
    deadlines = [i["deadline_ist"] for i in checklist["items"]]
    check("checklist count == 8", checklist["count"] == 8,
          f"got {checklist['count']}")
    check("checklist sorted by deadline", deadlines == sorted(deadlines),
          f"got {deadlines}")
    check("first item is the overdue bill (16 Nov)",
          checklist["items"][0]["deadline_ist"].startswith("2026-11-16"),
          f"got {checklist['items'][0]['deadline_ist']}")
    check("every item has id/title/source/category/next_action",
          all(all(k in i for k in ("id", "title", "source", "category", "next_action"))
              for i in checklist["items"]))

    # Summary renders with the expected sections.
    summary = agent.render_summary(checklist)
    for section in ("OVERDUE", "DUE TODAY", "THIS WEEK", "NEXT ACTIONS"):
        check(f"summary contains '{section}'", section in summary)

    print("\nHardening checks (judge-proofing):")

    # Impossible dates are skipped, never crash the pipeline.
    check("impossible '30 Feb 2027' -> no deadline, no crash",
          found_date("Deadline: 30 Feb 2027. Submit by then.") is None)
    check("impossible '31 Apr 2026' -> no deadline, no crash",
          found_date("Due 31 Apr 2026.") is None)
    check("impossible ISO '2026-13-01' -> no deadline, no crash",
          found_date("Deadline 2026-13-01.") is None)
    check("impossible '31/02/2026' -> no deadline, no crash",
          found_date("Due 31/02/2026.") is None)

    # Leap day: valid in 2028, and year-less 29 Feb rolls to next leap year.
    dt = found_date("Due 29 Feb 2028.")
    check("'29 Feb 2028' -> 2028-02-29",
          dt is not None and dt.date() == date(2028, 2, 29), f"got {dt}")
    dt = found_date("Due 29 Feb.")
    check("year-less '29 Feb' (seen Dec 2026) -> 2028-02-29",
          dt is not None and dt.date() == date(2028, 2, 29), f"got {dt}")

    # A metadata-only notice must not invent a deadline.
    item = agent.parse_notice("Your application was submitted on 18 Nov 2026.", "x", TODAY)
    check("metadata-only notice -> deadline None (not the submitted date)",
          item["deadline_ist"] is None, f"got {item['deadline_ist']}")

    # Lowercase and abbreviated month spellings.
    dt = found_date("your sip instalment is due 4 dec 2026")
    check("lowercase '4 dec 2026' -> 2026-12-04",
          dt is not None and dt.date() == date(2026, 12, 4), f"got {dt}")
    dt = found_date("Due Sep. 4, 2026.")
    check("'Sep. 4, 2026' -> 2026-09-04",
          dt is not None and dt.date() == date(2026, 9, 4), f"got {dt}")

    # Numeric formats: dotted, and US MM/DD when DD/MM is impossible.
    dt = found_date("Due 04.12.2026.")
    check("'04.12.2026' -> 2026-12-04",
          dt is not None and dt.date() == date(2026, 12, 4), f"got {dt}")
    dt = found_date("Due 04/13/2026.")
    check("US '04/13/2026' -> 2026-04-13",
          dt is not None and dt.date() == date(2026, 4, 13), f"got {dt}")

    # Ranges resolve to the end date; a statement-period range does
    # not beat a real due date.
    dt = found_date("Hackathon runs 4-6 Dec 2026. Submissions are due at the end.")
    check("range '4-6 Dec 2026' -> 2026-12-06",
          dt is not None and dt.date() == date(2026, 12, 6), f"got {dt}")
    dt = found_date("Statement period: 1 Nov 2026 to 30 Nov 2026. Your SIP is due 4 Dec 2026.")
    check("statement range does not beat due date",
          dt is not None and dt.date() == date(2026, 12, 4), f"got {dt}")

    # Multi-deadline notice: earliest top-scored deadline is primary,
    # the other stays visible in other_deadlines.
    item = agent.parse_notice(
        "Registration closes 3 Dec 2026. Submissions close 6 Dec 2026 23:59 IST.",
        "x", TODAY)
    check("multi-deadline: primary is registration (3 Dec)",
          (item["deadline_ist"] or "").startswith("2026-12-03"),
          f"got {item['deadline_ist']}")
    check("multi-deadline: submission kept in other_deadlines",
          len(item["other_deadlines"]) == 1
          and item["other_deadlines"][0]["deadline_ist"].startswith("2026-12-06"),
          f"got {item['other_deadlines']}")
    item = agent.parse_notice(
        "Register by 3 Dec 2026. Submissions close 6 Dec 2026.", "x", TODAY)
    check("'Register by' scores like 'Registration closes' -> primary 3 Dec",
          (item["deadline_ist"] or "").startswith("2026-12-03"),
          f"got {item['deadline_ist']}")
    item = load("01-groww-sip-autopay.txt")
    check("statement-period range stays out of other_deadlines",
          item["other_deadlines"] == [], f"got {item['other_deadlines']}")

    # Live-page history: a past timeline date can out-score the live
    # deadline; the future candidate must still win the primary slot,
    # with the past one kept visible.
    item = agent.parse_notice(
        "Round 1 closed 16 Nov 2026 23:59 IST. Submissions close 6 Dec 2026.",
        "x", TODAY)
    check("past timeline date does not beat future deadline",
          (item["deadline_ist"] or "").startswith("2026-12-06"),
          f"got {item['deadline_ist']}")
    check("past timeline date kept in other_deadlines",
          any(o["deadline_ist"].startswith("2026-11-16")
              for o in item["other_deadlines"]),
          f"got {item['other_deadlines']}")

    # Whole-page classification: a stray "refund" mention inside a
    # hackathon page must not flip the category or the next action.
    item = agent.parse_notice(
        "Hack Days hackathon. Submissions close 6 Dec 2026. "
        "Submit your project before the deadline. Refund policy applies "
        "to paid add-ons.", "x", TODAY)
    check("hackathon page with refund mention stays hackathon",
          item["category"] == "hackathon", f"got {item['category']}")
    check("hackathon next action is submit, not refund-check",
          "submit" in (item["next_action"] or "").lower(),
          f"got {item['next_action']}")

    # Exact US DST rule: mid-March is already PDT; DST ends 1 Nov 2026.
    dt = agent.to_ist(datetime(2026, 3, 15, 12, 0), "PT")
    check("PT 15 Mar 12:00 (PDT) -> IST 16 Mar 00:30",
          dt.isoformat() == "2026-03-16T00:30:00+05:30", f"got {dt.isoformat()}")
    dt = agent.to_ist(datetime(2026, 10, 31, 12, 0), "PT")
    check("PT 31 Oct 12:00 (PDT) -> IST 1 Nov 00:30",
          dt.isoformat() == "2026-11-01T00:30:00+05:30", f"got {dt.isoformat()}")
    dt = agent.to_ist(datetime(2026, 11, 1, 12, 0), "PT")
    check("PT 1 Nov 12:00 (PST) -> IST 2 Nov 01:30",
          dt.isoformat() == "2026-11-02T01:30:00+05:30", f"got {dt.isoformat()}")

    # Time before the date, and a distractor time in the prior sentence.
    dt = found_date("Closes at 5:00 PM IST on 6 Dec 2026.")
    check("'5:00 PM IST on 6 Dec 2026' -> 17:00 IST",
          dt is not None and dt.isoformat() == "2026-12-06T17:00:00+05:30",
          f"got {dt}")
    dt = found_date("Call us at 9:00 AM. Your bill is due 6 Dec 2026.")
    check("prior-sentence time not stolen -> 23:59",
          dt is not None and dt.isoformat() == "2026-12-06T23:59:00+05:30",
          f"got {dt}")

    # Seconds are kept; 'in N weeks' works.
    dt = found_date("Closes 6 Dec 2026 23:59:59 IST.")
    check("seconds kept -> 23:59:59",
          dt is not None and dt.second == 59, f"got {dt}")
    dt = found_date("Your trial ends in 2 weeks.")
    check("'in 2 weeks' -> 2026-12-15",
          dt is not None and dt.date() == date(2026, 12, 15), f"got {dt}")

    # Confidence: a bare date with no deadline keywords is 'low',
    # a keyword-backed date is 'high'.
    item = agent.parse_notice("Workshop on 5 Dec 2026. See you there.", "x", TODAY)
    check("bare date -> confidence low",
          item["confidence"] == "low", f"got {item['confidence']}")
    item = load("03-electricity-bill.txt")
    check("bill due date -> confidence high",
          item["confidence"] == "high", f"got {item['confidence']}")

    # --explain data: the generated date is visibly rejected.
    explanation = agent.explain_item(item)
    check("explain marks generated date REJECTED",
          "REJECTED" in explanation and "1 Nov 2026" in explanation,
          f"got:\n{explanation}")

    # Duplicates are removed once, and counted.
    dup_items = agent.ingest_folder(SAMPLES, TODAY) + agent.ingest_folder(SAMPLES, TODAY)
    dup_checklist = agent.build_checklist(dup_items, TODAY)
    check("duplicate folder ingest -> 8 items, 8 duplicates removed",
          dup_checklist["count"] == 8 and dup_checklist["duplicates_removed"] == 8,
          f"got count={dup_checklist['count']} dup={dup_checklist['duplicates_removed']}")

    # .ics export: one VEVENT per dated item, DTSTART in UTC.
    ics = agent.build_ics(agent.public_checklist(checklist))
    check("ics has 8 VEVENTs", ics.count("BEGIN:VEVENT") == 8,
          f"got {ics.count('BEGIN:VEVENT')}")
    check("ics DTSTART for PT deadline is 20261201T200000Z (01:30 IST)",
          "DTSTART:20261201T200000Z" in ics)

    # CLI robustness: missing folder and bad --today are clean errors.
    check("missing --input folder -> exit 2",
          agent.main(["--input", "no-such-folder-xyz"]) == 2)
    check("bad --today -> exit 2",
          agent.main(["--text", "Due 4 Dec 2026", "--today", "04-12-2026"]) == 2)

    print("\nOlostep fetch layer (offline):")

    # Recorded-shape fixture: parse -> multi-deadline notice.
    text, title = olostep_fetch.fetch_via_fixture(
        str(SAMPLES / "olostep" / "recorded_scrape.json"))
    check("fixture returns markdown + title",
          "Submissions close 6 Dec 2026" in text and "final checklist" in title)
    item = agent.parse_notice(f"Subject: {title}\nFrom: homingo.co.in\n\n{text}", "x", TODAY)
    check("fixture notice: primary deadline 3 Dec (registration)",
          (item["deadline_ist"] or "").startswith("2026-12-03"),
          f"got {item['deadline_ist']}")
    check("fixture notice: 6 Dec submission in other_deadlines",
          len(item["other_deadlines"]) == 1
          and item["other_deadlines"][0]["deadline_ist"].startswith("2026-12-06T23:59"),
          f"got {item['other_deadlines']}")

    # Request shape: documented endpoint, bearer auth, markdown format.
    captured = {}

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_opener(request, timeout=30):
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        body = json.dumps({"result": {
            "markdown_content": "Submissions close 6 Dec 2026 23:59 IST.",
            "page_metadata": {"title": "Hack Days"},
        }}).encode("utf-8")
        return FakeResponse(body)

    text, title = olostep_fetch.fetch_via_olostep(
        "https://example.com/notice", "test-key", opener=fake_opener)
    check("olostep request hits /v1/scrapes with bearer auth",
          captured["url"] == "https://api.olostep.com/v1/scrapes"
          and captured["auth"] == "Bearer test-key")
    check("olostep payload asks for markdown of the target URL",
          captured["payload"]["url_to_scrape"] == "https://example.com/notice"
          and captured["payload"]["formats"] == ["markdown"])
    check("olostep response parsed to text + title",
          "Submissions close" in text and title == "Hack Days")

    # HTTP failure is a clean FetchError (no key material in message).
    def failing_opener(request, timeout=30):
        raise HTTPError(request.full_url, 401, "Unauthorized", {}, None)

    try:
        olostep_fetch.fetch_via_olostep("https://example.com", "secret-key",
                                        opener=failing_opener)
        check("olostep 401 -> FetchError", False, "no exception raised")
    except olostep_fetch.FetchError as exc:
        check("olostep 401 -> FetchError without key leak",
              "401" in str(exc) and "secret-key" not in str(exc), f"got {exc}")

    # No-key fallback: plain fetch strips HTML and finds the deadline.
    def html_opener(request, timeout=30):
        body = (b"<html><head><title>Notice</title><style>x{}</style></head>"
                b"<body><p>Your bill is due 16 Nov 2026.</p>"
                b"<script>var x='1 Jan 2030';</script></body></html>")
        return FakeResponse(body)

    fetched = olostep_fetch.fetch_notice("https://example.com/bill", opener=html_opener)
    check("no-key fallback via=direct, script text excluded",
          fetched["via"] == "direct" and "2030" not in fetched["text"]
          and "16 Nov 2026" in fetched["text"], f"got {fetched}")
    item = agent.parse_notice(fetched["text"], "x", TODAY)
    check("direct-fetched notice -> deadline 2026-11-16",
          (item["deadline_ist"] or "").startswith("2026-11-16"),
          f"got {item['deadline_ist']}")

    # Bad URLs are rejected before any network attempt.
    try:
        olostep_fetch.fetch_notice("file:///etc/passwd", opener=html_opener)
        check("non-http URL rejected", False, "no exception raised")
    except olostep_fetch.FetchError:
        check("non-http URL rejected", True)

    print(f"\n{passed} passed, {failed} failed, {passed + failed} total")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
