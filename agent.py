#!/usr/bin/env python3
"""Notice-to-Deadline Agent — Homingo Hack Days prototype (Automation track).

Reads notice texts (emails, alerts, reminders) and turns each one into a
structured checklist item: title, source, deadline normalized to IST,
category, next action and urgency. Output is a JSON checklist plus a
human-readable summary sorted by deadline, overdue/today first.

Stdlib-only Python. No external APIs, no keys, no network. Extraction is
rule-based (regex + keyword scoring) so the demo runs anywhere offline.

Usage:
  python3 agent.py --input samples/ --today 2026-12-01
  python3 agent.py --input samples/ --today 2026-12-01 --json out/checklist.json
  cat notice.txt | python3 agent.py --stdin --today 2026-12-01
  python3 agent.py --text "SIP instalment due 4 Dec 2026" --today 2026-12-01
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_RE = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"

# --------------------------------------------------------------------------
# Timezone handling
# --------------------------------------------------------------------------
# Fixed offsets. PT/ET use a month-based DST approximation (PDT/EDT roughly
# April-October, PST/EST otherwise) — exact enough for deadline notices,
# which is what this agent reads. IST has no DST.

def tz_offset(tz_label: str | None, month: int) -> timedelta:
    if not tz_label:
        return timedelta(hours=5, minutes=30)  # default: IST
    label = tz_label.upper()
    if label == "IST":
        return timedelta(hours=5, minutes=30)
    if label in ("UTC", "GMT"):
        return timedelta(0)
    if label == "PST":
        return timedelta(hours=-8)
    if label == "PDT":
        return timedelta(hours=-7)
    if label == "PT":
        return timedelta(hours=-7) if 4 <= month <= 10 else timedelta(hours=-8)
    if label == "EST":
        return timedelta(hours=-5)
    if label == "EDT":
        return timedelta(hours=-4)
    if label == "ET":
        return timedelta(hours=-4) if 4 <= month <= 10 else timedelta(hours=-5)
    return timedelta(hours=5, minutes=30)


def to_ist(naive: datetime, tz_label: str | None) -> datetime:
    """Interpret `naive` as wall-clock time in tz_label, return aware IST."""
    offset = tz_offset(tz_label, naive.month)
    aware = naive.replace(tzinfo=timezone(offset))
    return aware.astimezone(IST)


# --------------------------------------------------------------------------
# Deadline extraction
# --------------------------------------------------------------------------

# Words that mark a date as a deadline (searched in the text just before it).
_DEADLINE_KEYWORDS = [
    r"\bdue\b", r"clos\w*", r"deadline", r"\bby\b", r"before", r"end\w*",
    r"expir\w*", r"submi\w*", r"registration", r"enrol\w*", r"refund",
    r"\bpay\b", r"until", r"last date", r"\bjoin\b", r"renew\w*",
    r"instalment", r"installment",
]
# Words that mark a date as metadata (sent/received/generated/submitted-on),
# not a deadline. "submitted" is here on purpose: a date something was
# submitted ON is history, while "submit by <date>" still scores via "by".
_METADATA_WORDS = [r"received", r"\bsent\b", r"issued", r"generated", r"dated",
                   r"submitted", r"applied"]


def _infer_year(month: int, day: int, today: date) -> int:
    """Year for a year-less date: today's year, unless that lands >90 days in
    the past (then it almost certainly means next year, e.g. 'due 4 Jan'
    seen in December)."""
    candidate = date(today.year, month, day)
    if (today - candidate).days > 90:
        return today.year + 1
    return today.year


def _find_time(window: str) -> tuple[int, int, str | None] | None:
    """Find a time (and optional tz label) in the text around a date match.

    Handles '23:59 IST', '12:00 PM PT', '4:30 to 5:30 PM IST' (returns the
    start of the range with the shared AM/PM applied)."""
    m = re.search(
        r"(\d{1,2}):(\d{2})(?:\s*(?:to|[-–])\s*\d{1,2}:\d{2})?\s*(AM|PM|am|pm)?",
        window,
    )
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2))
    ampm = m.group(3)
    if ampm:
        if ampm.lower() == "pm" and hour != 12:
            hour += 12
        elif ampm.lower() == "am" and hour == 12:
            hour = 0
    tz_m = re.search(r"\b(IST|UTC|GMT|PT|PST|PDT|ET|EST|EDT)\b", window)
    return hour, minute, (tz_m.group(1) if tz_m else None)


def _score_context(text: str, start: int) -> int:
    """Score a date candidate by deadline keywords in the 60 chars before it."""
    window = text[max(0, start - 60):start].lower()
    score = 0
    for kw in _DEADLINE_KEYWORDS:
        if re.search(kw, window):
            score += 1
    for kw in _METADATA_WORDS:
        if re.search(kw, window):
            score -= 3
    return score


def find_deadline(text: str, today: date) -> tuple[datetime, str] | None:
    """Return (deadline in IST, raw matched text) for the best date candidate,
    or None if the notice carries no date at all."""
    candidates: list[tuple[int, int, datetime, str, int, bool]] = []  # start, end, dt, raw, score, has_time
    taken_spans: list[tuple[int, int]] = []

    def add(start: int, end: int, dt: datetime, raw: str, has_time: bool = False) -> None:
        for s, e in taken_spans:
            if start < e and end > s:  # overlaps an existing (better) match
                return
        taken_spans.append((start, end))
        candidates.append((start, end, dt, raw, _score_context(text, start), has_time))

    def with_time(start: int, end: int, d: date) -> tuple[datetime, bool]:
        window = text[max(0, start - 40):end + 40]
        found = _find_time(window)
        if found:
            hour, minute, tz = found
            return to_ist(datetime.combine(d, time(hour, minute)), tz), True
        return datetime.combine(d, time(23, 59), tzinfo=IST), False

    # 1. "4 Dec 2026" / "4 December 2026"
    for m in re.finditer(r"(\d{1,2})(?:st|nd|rd|th)?\s+" + _MONTH_RE + r"\s+(\d{4})", text):
        d = date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        dt, ht = with_time(m.start(), m.end(), d)
        add(m.start(), m.end(), dt, m.group(0), ht)

    # 2. "Dec 4, 2026" / "December 4 2026"
    for m in re.finditer(_MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", text):
        d = date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
        dt, ht = with_time(m.start(), m.end(), d)
        add(m.start(), m.end(), dt, m.group(0), ht)

    # 3. ISO "2026-12-04"
    for m in re.finditer(r"(\d{4})-(\d{2})-(\d{2})", text):
        d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        dt, ht = with_time(m.start(), m.end(), d)
        add(m.start(), m.end(), dt, m.group(0), ht)

    # 4. Indian numeric "25/11/2026" (DD/MM/YYYY)
    for m in re.finditer(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            dt, ht = with_time(m.start(), m.end(), date(year, month, day))
            add(m.start(), m.end(), dt, m.group(0), ht)

    # 5. Year-less "4 Dec" / "Dec 4" (year inferred from --today)
    for m in re.finditer(r"(\d{1,2})(?:st|nd|rd|th)?\s+" + _MONTH_RE + r"\b", text):
        month = MONTHS[m.group(2).lower()]
        d = date(_infer_year(month, int(m.group(1)), today), month, int(m.group(1)))
        dt, ht = with_time(m.start(), m.end(), d)
        add(m.start(), m.end(), dt, m.group(0), ht)
    for m in re.finditer(_MONTH_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", text):
        month = MONTHS[m.group(1).lower()]
        d = date(_infer_year(month, int(m.group(2)), today), month, int(m.group(2)))
        dt, ht = with_time(m.start(), m.end(), d)
        add(m.start(), m.end(), dt, m.group(0), ht)

    # 6. Relative dates anchored to --today
    for m in re.finditer(r"\b(today|tonight)\b", text, re.IGNORECASE):
        dt, ht = with_time(m.start(), m.end(), today)
        add(m.start(), m.end(), dt, m.group(0), ht)
    for m in re.finditer(r"\btomorrow\b", text, re.IGNORECASE):
        dt, ht = with_time(m.start(), m.end(), today + timedelta(days=1))
        add(m.start(), m.end(), dt, m.group(0), ht)
    for m in re.finditer(r"\bin\s+(\d{1,3})\s+days?\b", text, re.IGNORECASE):
        d = today + timedelta(days=int(m.group(1)))
        add(m.start(), m.end(), datetime.combine(d, time(23, 59), tzinfo=IST), m.group(0))
    for m in re.finditer(r"\bwithin\s+(\d{1,3})\s+hours?\b", text, re.IGNORECASE):
        dt = datetime.combine(today, time(0, 0), tzinfo=IST) + timedelta(hours=int(m.group(1)))
        add(m.start(), m.end(), dt, m.group(0))

    if not candidates:
        return None
    # Best score wins; at equal score an explicit date+time beats a bare
    # date or a relative word ("today"); then earliest mention wins.
    candidates.sort(key=lambda c: (-c[4], not c[5], c[0]))
    best = candidates[0]
    return best[2], best[3]


# --------------------------------------------------------------------------
# Classification + next action
# --------------------------------------------------------------------------

_CATEGORY_KEYWORDS = {
    "investment": [
        "sip", "autopay", "ipo", "allotment", "refund", "demat", "dividend",
        "contract note", "margin statement", "mutual fund", "shares",
        "instalment", "installment", "brokerage", "unblock",
    ],
    "bill": [
        "electricity", "power bill", "water bill", "broadband", "recharge",
        "utility", "bill amount", "amount due", "kwh", "units consumed",
    ],
    "hackathon": [
        "hackathon", "hack days", "submissions", "submit your project",
        "registration closes", "challenge", "workshop", "credits",
        "demo video", "judges",
    ],
}


def classify(text: str) -> str:
    low = text.lower()
    for category in ("investment", "bill", "hackathon"):
        if any(kw in low for kw in _CATEGORY_KEYWORDS[category]):
            return category
    return "other"


def next_action(text: str, category: str) -> str:
    low = text.lower()
    if "2fa" in low or "two-factor" in low or "two factor" in low:
        return "Enable two-factor authentication before access is restricted"
    if "autopay" in low or "sip" in low:
        return "Set up AutoPay or add funds before the instalment date"
    if "refund" in low or "unblock" in low:
        return "Verify the refund/unblocked amount landed in your bank account"
    if "allotment" in low:
        return "Check the allotment status and any refund"
    if "credit" in low and ("close" in low or "request" in low):
        return "Request the free credits before requests close"
    if ("submissions close" in low or "submit your project" in low
            or "submit the project" in low or "submit a project" in low
            or "submit your entry" in low):
        return "Finish and submit the project before the deadline"
    if "registration" in low and ("close" in low or "register" in low):
        return "Register before registration closes"
    if "workshop" in low:
        return "Register and join the workshop session"
    if "trial" in low:
        return "Decide whether to cancel before the trial ends"
    if category == "bill":
        return "Pay the bill before the due date"
    if category == "investment":
        return "Review the investment notice and act before the deadline"
    if category == "hackathon":
        return "Prepare and submit before the deadline"
    return "Review and act before the deadline"


def urgency(deadline: datetime, today: date) -> str:
    d = deadline.date()
    if d < today:
        return "overdue"
    if d == today:
        return "due-today"
    if d <= today + timedelta(days=7):
        return "this-week"
    return "later"


# --------------------------------------------------------------------------
# Notice parsing
# --------------------------------------------------------------------------

def parse_notice(text: str, source_name: str, today: date) -> dict:
    """Turn one notice text into a structured checklist item."""
    title = None
    source = source_name
    body_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        low = stripped.lower()
        if low.startswith("subject:") and title is None:
            title = stripped.split(":", 1)[1].strip()
        elif low.startswith("from:"):
            raw_from = stripped.split(":", 1)[1].strip()
            source = re.sub(r"\s*<[^>]*>", "", raw_from).strip() or source_name
        elif low.startswith(("date:", "sent:", "to:")):
            continue  # header metadata — keep it out of deadline extraction
        else:
            body_lines.append(line)

    body = "\n".join(body_lines)
    if title is None:
        for line in body_lines:
            if line.strip():
                title = line.strip()[:80]
                break
        title = title or "(untitled notice)"

    # Deadline search runs over subject + body (deadlines often live in the
    # subject line), with Date:/Sent: headers already stripped above.
    search_text = (title + "\n" + body) if title else body
    found = find_deadline(search_text, today)

    item = {
        "title": title,
        "source": source,
        "category": classify(search_text),
        "deadline_ist": None,
        "deadline_text": None,
        "urgency": "later",
        "next_action": None,
        "days_left": None,
    }
    if found:
        deadline, raw = found
        item["deadline_ist"] = deadline.isoformat()
        item["deadline_text"] = raw
        item["urgency"] = urgency(deadline, today)
        item["days_left"] = (deadline.date() - today).days
    item["next_action"] = next_action(search_text, item["category"])
    return item


# --------------------------------------------------------------------------
# Ingest + output
# --------------------------------------------------------------------------

def ingest_folder(folder: Path, today: date) -> list[dict]:
    items = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in (".txt", ".md"):
            text = path.read_text(encoding="utf-8", errors="replace")
            items.append(parse_notice(text, path.stem, today))
    return items


def sort_items(items: list[dict]) -> list[dict]:
    def key(item: dict):
        # Items with no deadline sort last; everything else by deadline.
        return (item["deadline_ist"] is None, item["deadline_ist"] or "")
    return sorted(items, key=key)


def build_checklist(items: list[dict], today: date) -> dict:
    ordered = sort_items(items)
    for i, item in enumerate(ordered, start=1):
        item["id"] = i
    return {
        "generated_for_today": today.isoformat(),
        "timezone": "Asia/Kolkata (IST)",
        "count": len(ordered),
        "items": ordered,
    }


_URGENCY_LABELS = {
    "overdue": "OVERDUE",
    "due-today": "DUE TODAY",
    "this-week": "THIS WEEK",
    "later": "LATER",
}


def render_summary(checklist: dict) -> str:
    today = checklist["generated_for_today"]
    lines = [
        f"Notice-to-Deadline checklist — today: {today} (IST)",
        f"{checklist['count']} notice(s) triaged, sorted by deadline.",
        "",
    ]
    for bucket in ("overdue", "due-today", "this-week", "later"):
        bucket_items = [i for i in checklist["items"] if i["urgency"] == bucket]
        if not bucket_items:
            continue
        lines.append(f"== {_URGENCY_LABELS[bucket]} ==")
        for item in bucket_items:
            when = item["deadline_ist"][:16].replace("T", " ") if item["deadline_ist"] else "no date found"
            days = item["days_left"]
            days_note = ""
            if days is not None:
                if days < 0:
                    days_note = f" ({-days}d overdue)"
                elif days == 0:
                    days_note = " (today)"
                else:
                    days_note = f" (in {days}d)"
            lines.append(f"[{item['id']}] {item['title']}")
            lines.append(f"    {when} IST{days_note} · {item['category']} · from {item['source']}")
            lines.append(f"    Next: {item['next_action']}")
        lines.append("")

    lines.append("== NEXT ACTIONS ==")
    for item in checklist["items"]:
        when = item["deadline_ist"][:10] if item["deadline_ist"] else "no date"
        lines.append(f"- [{when}] {item['next_action']} — {item['title']}")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Notice-to-Deadline Agent")
    parser.add_argument("--input", type=Path, help="Folder of .txt/.md notice files")
    parser.add_argument("--stdin", action="store_true", help="Read one notice from stdin")
    parser.add_argument("--text", help="Parse a single notice given as text")
    parser.add_argument("--today", help="Anchor date YYYY-MM-DD (default: today, IST)")
    parser.add_argument("--json", type=Path, help="Also write the JSON checklist to this path")
    parser.add_argument("--format", choices=("summary", "json"), default="summary",
                        help="What to print to stdout (default: summary)")
    args = parser.parse_args(argv)

    if args.today:
        today = date.fromisoformat(args.today)
    else:
        today = datetime.now(IST).date()

    items: list[dict] = []
    if args.input:
        items = ingest_folder(args.input, today)
    elif args.stdin:
        items = [parse_notice(sys.stdin.read(), "stdin", today)]
    elif args.text:
        items = [parse_notice(args.text, "cli", today)]
    else:
        parser.error("give one of --input, --stdin or --text")

    checklist = build_checklist(items, today)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(checklist, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.format == "json":
        print(json.dumps(checklist, indent=2, ensure_ascii=False))
    else:
        print(render_summary(checklist))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
