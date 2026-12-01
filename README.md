# Notice-to-Deadline Agent

**Homingo Hack Days 2026 — Automation track**

An agent that reads the notices that pile up in your inbox — SIP reminders,
hackathon mails, bills, IPO allotment advices, workshop invites, security
warnings — and turns each one into a single sorted deadline checklist with
the next action you actually have to take.

```
Notice-to-Deadline checklist — today: 2026-12-01 (IST)
8 notice(s) triaged, sorted by deadline.

== OVERDUE ==
[1] Your electricity bill is ready
    2026-11-16 23:59 IST (15d overdue) · bill · from MP Madhya Kshetra Vidyut
    Next: Pay the bill before the due date
[2] IPO allotment advice and unblocking intimation
    2026-11-25 23:59 IST (6d overdue) · investment · from Crystal Crop Protection IPO Registrar
    Next: Verify the refund/unblocked amount landed in your bank account

== DUE TODAY ==
[3] Action required: enable two-factor authentication
    2026-12-01 05:30 IST (today) · other · from GitHub
    Next: Enable two-factor authentication before access is restricted
...
```

## The problem

A student juggling hackathons, investments and bills gets deadline-bearing
mail from a dozen senders, in a dozen formats: "due 4 Dec 2026",
"submissions close 6 Dec 23:59 IST", "credit requests close 1 Dec
12:00 PM PT", "enrol by 1 December 2026, 00:00 UTC", "your trial ends in
3 days". The deadlines are buried in prose, in mixed timezones, next to
distractor dates (when the bill was *generated*, when the application was
*submitted*). Missing one costs real money or a real opportunity: a failed
SIP instalment, a late-payment surcharge, a closed submission window, a
locked GitHub account.

Manually tracking this is a part-time job. This agent does the triage:
every notice becomes one checklist line — *what, when (in IST), how urgent,
what to do next* — sorted so the overdue and due-today items are always on
top.

## What the agent does

For each notice it extracts:

| Field | Example |
|---|---|
| `title` | "AutoPay reminder: your SIP instalment is coming up" |
| `source` | "Groww" |
| `deadline_ist` | `2026-12-04T23:59:00+05:30` |
| `category` | `investment` / `hackathon` / `bill` / `other` |
| `urgency` | `overdue` / `due-today` / `this-week` / `later` |
| `next_action` | "Set up AutoPay or add funds before the instalment date" |
| `days_left` | `3` |

Outputs:

1. **Human-readable summary** — grouped OVERDUE → DUE TODAY → THIS WEEK →
   LATER, each item with its next action, followed by a flat NEXT ACTIONS
   list in deadline order.
2. **JSON checklist** — the same items, machine-readable, for wiring into
   other tools (a dashboard, a reminder bot, a calendar).

## Architecture

```
 notices (.txt/.md files, stdin, or --text)
        │
        ▼
 ┌─────────────┐   headers parsed (Subject → title, From → source);
 │   INGEST    │   Date:/Sent: headers stripped so they can't be
 └──────┬──────┘   mistaken for deadlines
        ▼
 ┌─────────────┐   every date-like string becomes a candidate:
 │   EXTRACT   │   "4 Dec 2026", "Dec 4, 2026", "2026-12-04",
 │             │   "25/11/2026" (DD/MM/YYYY), year-less "4 Dec",
 │             │   relative "today / tomorrow / in 3 days".
 │             │   Each candidate is scored by deadline keywords in
 │             │   the text before it ("due", "close", "by", "refund"...)
 │             │   and penalized for metadata words ("generated",
 │             │   "submitted", "received"). Times and timezone labels
 │             │   (IST / UTC / PT / ET) are converted to IST.
 └──────┬──────┘
        ▼
 ┌─────────────┐   category by keyword rules (investment / bill /
 │  CLASSIFY   │   hackathon / other); next action by trigger rules
 │             │   (AutoPay → set up AutoPay; refund → verify it
 │             │   landed; 2FA → enable 2FA...); urgency vs --today.
 └──────┬──────┘
        ▼
 ┌─────────────┐   sorted by deadline (overdue naturally first);
 │  CHECKLIST  │   summary text + JSON file.
 └─────────────┘
```

Design choices, honestly stated:

- **Stdlib-only Python, zero cost, fully offline.** No API keys, no
  network, no paid services. The demo runs in about a second.
- **Rule-based extraction, not an LLM call.** Deterministic and testable:
  the test suite pins exact expected deadlines, including the PT→IST
  conversion that crosses the date line (1 Dec 12:00 PM PT → 2 Dec
  01:30 IST). An LLM extractor is a drop-in upgrade path (see Future
  work), but rules already handle the formats real notices use.
- **Timezone conversion is explicit.** IST is fixed (+5:30); PT/ET use a
  month-based DST approximation (PDT/EDT roughly April–October). Date-only
  deadlines are treated as end-of-day (23:59 IST).
- **Year-less dates** ("due 16 Nov") take the current year, rolling to
  next year only if that would be >90 days in the past — so a November
  bill seen in December stays overdue instead of jumping a year ahead.

## How to run

Requires Python 3.10+. No dependencies to install.

```bash
# Full demo: tests + pipeline on the bundled samples (~1 second)
./demo.sh

# Triage a folder of notices (dates relative to a fixed "today")
python3 agent.py --input samples --today 2026-12-01

# Same, and write the JSON checklist
python3 agent.py --input samples --today 2026-12-01 --json out/checklist.json

# One notice from stdin
cat samples/01-groww-sip-autopay.txt | python3 agent.py --stdin --today 2026-12-01

# One notice inline
python3 agent.py --text "Your SIP instalment is due 4 Dec 2026" --today 2026-12-01

# JSON to stdout instead of the summary
python3 agent.py --input samples --today 2026-12-01 --format json

# Tests only (46 assertions, exits non-zero on any failure)
python3 test_agent.py
```

`--today` anchors urgency and relative dates; omit it to use the real
current date in IST.

## Demo steps (for the submission video)

1. Show `samples/` — eight realistic notices (SIP AutoPay reminder,
   hackathon deadline mail, electricity bill, IPO allotment/refund advice,
   workshop invite, GitHub 2FA warning, a PT-timezone credits deadline, a
   relative-date trial notice).
2. Run `./demo.sh`. Point out the test results (46/46), then the checklist:
   overdue bill and IPO refund first, today's 2FA deadline and workshop
   next, then the week ahead — including the PT deadline correctly landing
   on 2 Dec 01:30 IST.
3. Open `out/checklist.json` to show the structured output.
4. Run one live extraction: `python3 agent.py --text "Registration closes
   12 Dec 6:00 PM IST"` and show the new item.

## Homingo problem-statement mapping

- **B1 — Replace a department, not a task.** Deadline triage is normally a
  human job (an assistant reading every mail and maintaining a tracker).
  This agent replaces that whole function end-to-end: ingest → extract →
  classify → prioritized checklist with actions, for every notice type at
  once, not one narrow reminder.
- **B3 — The AI on-call engineer.** The agent watches for time-critical
  signals and escalates by urgency: overdue items surface first with the
  corrective action attached (pay the bill, verify the refund, enable
  2FA before access is restricted) — the same "detect, prioritize, state
  the fix" loop an on-call engineer runs, applied to personal operations.

## Partner-prize angles (integrations NOT yet wired)

Stated honestly: these are planned integrations, not working code today.

- **Olostep — "Best use of Olostep" prize, up to $100 cash (code
  HMNG5KL).** Planned: use Olostep to fetch and clean notice content from
  web pages that arrive as links (registrar portals, hackathon pages), so
  the agent can triage link-only notices, not just pasted text.
- **Cyberwave — "Best use of Cyberwave" prize, 100 credits.** Planned: a
  Physical-AI twist — a simulated robot "desk assistant" that physically
  points at / announces the most urgent checklist item. The checklist JSON
  is already the right input shape for that.

## What works today vs future work

**Works today (tested, 46/46 assertions):**

- Ingest from a folder of `.txt`/`.md` files, stdin, or `--text`.
- Deadline extraction across the formats above, including PT/UTC→IST
  conversion, DD/MM/YYYY, year-less and relative dates, and distractor
  dates (generated/submitted/received) correctly rejected.
- Category, urgency and next-action assignment per notice.
- Sorted summary + JSON checklist outputs.
- Eight sample notices modeled on real ones (written fresh for this
  project; no real email bodies copied).

**Future work (not in this submission):**

- Live Gmail ingestion (read the inbox directly instead of files).
- Olostep integration for link-only notices (partner prize above).
- Cyberwave robot-announcer demo (partner prize above).
- Optional LLM extractor for messier phrasings, with the rule-based path
  as fallback.
- Reminder delivery (Telegram/WhatsApp ping when an item turns overdue).
- Multi-deadline notices (today the agent keeps the single best-scoring
  deadline per notice).

## Project layout

```
deadline-agent/
├── agent.py          # the agent: ingest → extract → classify → checklist
├── test_agent.py     # 46-assertion test suite (fixed --today)
├── demo.sh           # tests + full pipeline, ~1 second
├── README.md         # this file
├── samples/          # 8 realistic notices
│   ├── 01-groww-sip-autopay.txt
│   ├── 02-hackathon-deadline.txt
│   ├── 03-electricity-bill.txt
│   ├── 04-ipo-allotment.txt
│   ├── 05-workshop-invite.txt
│   ├── 06-2fa-warning.txt
│   ├── 07-credits-close-pt.txt
│   └── 08-trial-relative.txt
└── out/              # generated by the demo (checklist.json)
```

Built for Homingo Hack Days 2026 (Automation track) by Swarnnim Agnihotri.
