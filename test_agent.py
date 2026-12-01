#!/usr/bin/env python3
"""Tests for the Notice-to-Deadline Agent.

Runs the agent over samples/ with a fixed --today (2026-12-01) and asserts
the extracted deadline (normalized to IST), category, urgency and next
action for every sample, plus unit checks for timezone conversion,
relative dates, sorting and JSON shape.

No test framework needed: python3 test_agent.py
Exits 0 only if every assertion passes.
"""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import agent  # noqa: E402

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

    print(f"\n{passed} passed, {failed} failed, {passed + failed} total")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
