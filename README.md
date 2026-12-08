# Notice-to-Deadline Agent

**Homingo Hack Days 2026 — Automation track**

[![Tests](https://img.shields.io/badge/tests-92%2F92%20passing-brightgreen)](test_agent.py)
[![Python](https://img.shields.io/badge/python-3.x%20stdlib%20only-blue)](agent.py)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

**[▶ Live demo](https://swarnnim.github.io/notice-deadline-agent/)** ·
[Demo video](demo-video.mp4) ·
[Pitch deck](pitch-deck.pdf)

```mermaid
flowchart LR
    A[Notice text / inbox files] --> C[Date-candidate scoring]
    B[Notice URL] -->|Olostep web-data API| C
    C --> D[Deadline + confidence + next action]
    D --> E[Sorted checklist]
    E --> F[Calendar .ics export]
    E --> G[JSON output]
```

An agent that reads the notices that pile up in your inbox — SIP reminders,
hackathon mails, bills, IPO allotment advices, workshop invites, security
warnings — and turns each one into a single sorted deadline checklist with
the next action you actually have to take. It also fetches notice pages
from URLs (via the Olostep web data API) and exports the checklist to your
calendar as an `.ics` file.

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
how confident the extraction is, what to do next* — sorted so the overdue
and due-today items are always on top.

## What the agent does

For each notice it extracts:

| Field | Example |
|---|---|
| `title` | "AutoPay reminder: your SIP instalment is coming up" |
| `source` | "Groww" |
| `deadline_ist` | `2026-12-04T23:59:00+05:30` |
| `deadline_text` | `"4 Dec 2026"` (the exact text it matched) |
| `confidence` | `high` / `medium` / `low` (keyword strength behind the pick) |
| `other_deadlines` | further plausible deadlines in the same notice |
| `category` | `investment` / `hackathon` / `bill` / `other` |
| `urgency` | `overdue` / `due-today` / `this-week` / `later` |
| `next_action` | "Set up AutoPay or add funds before the instalment date" |
| `days_left` | `3` |

Outputs:

1. **Human-readable summary** — grouped OVERDUE → DUE TODAY → THIS WEEK →
   LATER, each item with its next action (plus `Also:` lines for extra
   deadlines in the same notice, and a `low confidence — verify` flag
   where the extraction is a bare date with no deadline keywords),
   followed by a flat NEXT ACTIONS list in deadline order.
2. **JSON checklist** — the same items, machine-readable, for wiring into
   other tools (a dashboard, a reminder bot, a calendar).
3. **`.ics` calendar file** (`--ics`) — one event per deadline, ready to
   import into Google Calendar / Outlook / Apple Calendar.
4. **`--explain`** — prints the candidate scoring behind every pick, so
   any deadline can be audited: which dates were considered, their
   scores, and which were rejected as metadata.

## Architecture

```
 notices (.txt/.md files, stdin, --text, or --url pages)
        │
        ▼
 ┌─────────────┐   files/stdin/text read directly; --url pages are
 │   INGEST    │   fetched via Olostep (markdown + cleanup) when
 │             │   OLOSTEP_API_KEY is set, replayed from a recorded
 │             │   response when OLOSTEP_FIXTURE is set (offline),
 │             │   else plain-fetched. Headers parsed (Subject →
 │             │   title, From → source); Date:/Sent: stripped.
 └──────┬──────┘
        ▼
 ┌─────────────┐   every date-like string becomes a candidate:
 │   EXTRACT   │   "4 Dec 2026", "Dec 4, 2026", "2026-12-04",
 │             │   "25/11/2026", "25.11.2026", ranges "4-6 Dec
 │             │   2026" (end date wins), year-less "4 Dec",
 │             │   relative "tomorrow / in 3 days / in 2 weeks".
 │             │   Candidates are scored by deadline keywords in
 │             │   their own sentence ("due", "close", "by"...) and
 │             │   rejected when only metadata words ("generated",
 │             │   "submitted") support them. Impossible dates
 │             │   (30 Feb) are skipped, never fatal. Times are
 │             │   matched within the same sentence; IST / UTC /
 │             │   PT / ET convert to IST with the real US DST rule.
 └──────┬──────┘
        ▼
 ┌─────────────┐   category by keyword rules (investment / bill /
 │  CLASSIFY   │   hackathon / other); next action by trigger rules
 │             │   (AutoPay → set up AutoPay; refund → verify it
 │             │   landed; 2FA → enable 2FA...); urgency vs --today;
 │             │   confidence from the winning candidate's score.
 └──────┬──────┘
        ▼
 ┌─────────────┐   duplicates removed; sorted by deadline (overdue
 │  CHECKLIST  │   naturally first); summary + JSON + .ics out.
 └─────────────┘
```

Design choices, honestly stated:

- **Stdlib-only Python, zero cost.** The core pipeline needs no API keys
  and no network; the demo runs in about a second. The optional Olostep
  fetch uses a free trial key (500 requests, no card) and degrades
  gracefully without one.
- **Rule-based extraction, not an LLM call.** Deterministic and testable:
  the 92-assertion test suite pins exact expected deadlines, including
  the PT→IST conversion that crosses the date line (1 Dec 12:00 PM PT →
  2 Dec 01:30 IST), DST boundary days, leap days, impossible dates and
  distractor rejection. An LLM extractor is a drop-in upgrade path (see
  Future work), but rules already handle the formats real notices use —
  and when the rules are unsure, the output says so (`confidence: low`)
  instead of guessing silently.
- **Timezone conversion is explicit.** IST is fixed (+5:30). PT/ET use
  the real US DST rule (second Sunday of March → first Sunday of
  November), so 15 Mar noon PT is PDT and 1 Nov noon PT is PST.
  Date-only deadlines are treated as end-of-day (23:59 IST). Urgency is
  date-granular against `--today`: a deadline at 05:30 today reads
  "due-today" with its exact time shown.
- **Year-less dates** ("due 16 Nov") take the current year, rolling to
  next year only if that would be >90 days in the past — so a November
  bill seen in December stays overdue instead of jumping a year ahead.
  29 Feb rolls to the next leap year.
- **Numeric dates** default to Indian DD/MM; a US MM/DD date is accepted
  only when DD/MM is impossible (e.g. `04/13/2026`).
- **Multi-deadline notices** keep every plausible deadline: the most
  urgent top-scored one is primary, the rest appear as `other_deadlines`
  / `Also:` lines.

## Olostep integration (partner prize: Best use of Olostep)

Many notices arrive as links, not text: registrar portals, hackathon
pages, workshop pages. `--url` mode fetches those pages through
[Olostep](https://www.olostep.com) (`POST /v1/scrapes`, markdown format
with the postlight cleanup transformer) and triages the cleaned text
exactly like a pasted notice — including JS-rendered pages a plain fetch
cannot read.

Three modes, in priority order:

| Mode | How | Network/key |
|---|---|---|
| Recorded replay | `OLOSTEP_FIXTURE=samples/olostep/recorded_scrape.json` | none — offline judging |
| Live Olostep | `OLOSTEP_API_KEY=<key>` (free trial, code HMNG5KL) | Olostep API |
| Plain fallback | neither set | direct stdlib fetch + HTML-to-text |

The fixture is a response in the documented API schema
(`result.markdown_content` + `result.page_metadata`), labelled as a
fixture in the file; the test suite verifies the request shape, the
response parsing, the no-key fallback and the error paths offline.
Fetch failures become checklist items with a `fetch_error` note instead
of crashing the run. The API key is read from the environment only and
is never printed.

**Live-verification status:** verified live 4 Dec 2026. The Olostep
account (free Google sign-in) redeemed promo HMNG5KL for 5,000
credits (balance 5,500), a live Olostep scrape of
https://hackathon.homingo.co.in/hackathons/edition-01 returned
200 OK, and the agent itself ran the same page through `--url`:
primary deadline 2026-12-06 23:59 IST (category hackathon, next
action "Finish and submit the project before the deadline"), 4 Dec
in other_deadlines — output saved at
`samples/olostep/live-run-2026-12-04.json`. The fetch layer (request
shape, response parsing, no-key fallback, error paths) is covered
offline in the 92-test suite; judging never needs a key. To run the
agent against the live API:

```bash
OLOSTEP_API_KEY=<key> python3 agent.py --url https://hackathon.homingo.co.in/hackathons/edition-01 --today 2026-12-01
```

## How to run

Requires Python 3.10+. No dependencies to install.

```bash
# Full demo: tests + pipeline + .ics + offline Olostep replay (~2 seconds)
./demo.sh

# Triage a folder of notices (dates relative to a fixed "today")
python3 agent.py --input samples --today 2026-12-01

# Same, with JSON checklist and calendar export
python3 agent.py --input samples --today 2026-12-01 --json out/checklist.json --ics out/checklist.ics

# One notice from stdin
cat samples/01-groww-sip-autopay.txt | python3 agent.py --stdin --today 2026-12-01

# One notice inline
python3 agent.py --text "Your SIP instalment is due 4 Dec 2026" --today 2026-12-01

# A notice page by URL (Olostep when a key is set; see above)
python3 agent.py --url https://example.com/notice --today 2026-12-01

# Audit the extraction: candidate scores behind every pick
python3 agent.py --input samples --today 2026-12-01 --explain

# JSON to stdout instead of the summary
python3 agent.py --input samples --today 2026-12-01 --format json

# Tests only (92 assertions, exits non-zero on any failure)
python3 test_agent.py
```

`--today` anchors urgency and relative dates; omit it to use the real
current date in IST.

## Demo steps (for the submission video)

1. Show `samples/` — eight realistic notices (SIP AutoPay reminder,
   hackathon deadline mail, electricity bill, IPO allotment/refund advice,
   workshop invite, GitHub 2FA warning, a PT-timezone credits deadline, a
   relative-date trial notice).
2. Run `./demo.sh`. Point out the test results (92/92), then the checklist:
   overdue bill and IPO refund first, today's 2FA deadline and workshop
   next, then the week ahead — including the PT deadline correctly landing
   on 2 Dec 01:30 IST.
3. Open `out/checklist.json` (structured output) and `out/checklist.ics`
   (calendar-ready events).
4. Run one live extraction: `python3 agent.py --text "Registration closes
   12 Dec 6:00 PM IST"` and show the new item.
5. Show `--explain` rejecting a "generated on" distractor date, and the
   offline Olostep replay triaging a fetched page with two deadlines.

## Homingo problem-statement mapping

- **B1 — Replace a department, not a task.** Deadline triage is normally a
  human job (an assistant reading every mail and maintaining a tracker).
  This agent replaces that whole function end-to-end: ingest (files,
  text, or fetched pages) → extract → classify → prioritized checklist
  with actions and a calendar export, for every notice type at once, not
  one narrow reminder.
- **B3 — The AI on-call engineer.** The agent watches for time-critical
  signals and escalates by urgency: overdue items surface first with the
  corrective action attached (pay the bill, verify the refund, enable
  2FA before access is restricted) — the same "detect, prioritize, state
  the fix" loop an on-call engineer runs, applied to personal operations.

## Partner-prize angles

- **Olostep — "Best use of Olostep" prize, up to $100 cash (code
  HMNG5KL).** Implemented (see the Olostep section above): `--url` mode
  fetches link-only notices through Olostep and triages them end-to-end,
  with an offline recorded-response replay and a no-key fallback so
  judging never depends on a key.
- **Cyberwave — "Best use of Cyberwave" prize, 100 credits.** Planned,
  not wired: a Physical-AI twist — a simulated robot "desk assistant"
  that physically points at / announces the most urgent checklist item.
  The checklist JSON is already the right input shape for that.

## What works today vs future work

**Works today (tested, 92/92 assertions):**

- Ingest from a folder of `.txt`/`.md` files, stdin, `--text`, or
  `--url` pages (Olostep / recorded replay / plain fetch).
- Deadline extraction across the formats above, including PT/UTC→IST
  conversion with exact DST boundaries, DD/MM/YYYY + dotted + US
  numeric dates, ranges, year-less and relative dates, leap days, and
  distractor dates (generated/submitted/received) rejected — a notice
  with only metadata dates reports no deadline instead of inventing one.
- Impossible dates (30 Feb, month 13) skipped safely; one bad file or
  failed fetch never kills the run.
- Category, urgency, confidence and next-action assignment per notice;
  multi-deadline notices keep all plausible deadlines.
- Sorted summary + JSON checklist + `.ics` calendar export; duplicate
  notices removed and counted; `--explain` audit view.
- Eight sample notices modeled on real ones (written fresh for this
  project; no real email bodies copied).

**Known limits (stated plainly):**

- Extraction is rule-based: very unusual phrasings ("by the end of next
  week", spelled-out dates like "the fourth of December") are not
  parsed yet; bare dates with no deadline keywords are flagged
  `low confidence` rather than hidden.
- Urgency is date-granular (see above); `within 24 hours` anchors to
  the start of `--today` because notices rarely carry a trustworthy
  send time.
- The plain-fetch fallback cannot read JavaScript-rendered pages —
  that is precisely what the Olostep mode adds.

**Future work (not in this submission):**

- Live Gmail ingestion (read the inbox directly instead of files).
- Cyberwave robot-announcer demo (partner prize above).
- Optional LLM extractor for messier phrasings, with the rule-based
  path as fallback and the confidence label deciding when to call it.
- Reminder delivery (Telegram/WhatsApp ping when an item turns overdue).

## ML layer (added 8 Dec 2026)

A learned second opinion on top of the deterministic core, built for
the ML Empowerment Build Challenge 4.0 — full method, evaluation and
limits in [ML.md](ML.md):

- **Category classifier** (multinomial Naive Bayes from scratch,
  stdlib only): six fine-grained categories vs the rules' four.
  Held-out accuracy **8/8** on the hand-written `samples/` notices
  it never trained on (n=8 — small, reported as such).
- **Deadline-sentence detector**: ranks a notice's date-candidate
  sentences; top-1 on held-out samples **6/8**, with both misses
  analyzed in ML.md.
- `ml_triage.py` runs both layers together: rules stay authoritative
  for the deadline, ML disagreements are printed, never merged.

```bash
python3 ml_classifier.py --train   # build ml_model.json (157 KB)
python3 ml_classifier.py --eval    # metrics + confusion matrices
python3 ml_triage.py --input samples/ --today 2026-12-01
python3 test_ml.py                 # 19 ML tests (111 total with core)
```

## AI tools and libraries used

Per Hack Days rules: this project was built with AI assistance (code
generation and review), and the demo video narration was generated
locally with Kokoro TTS. The shipped code itself is Python 3.10+
standard library only — no third-party packages, no paid APIs in the
core pipeline; the optional Olostep fetch uses Olostep's free trial.
The extraction logic is deterministic rules, fully covered by the test
suite in `test_agent.py`. The ML layer's Naive Bayes implementation
is hand-written stdlib Python; its synthetic training corpus is
generated by `ml_corpus.py` (seeded, reproducible).

## Project layout

```
deadline-agent/
├── agent.py          # the agent: ingest → extract → classify → checklist
├── olostep_fetch.py  # Olostep /v1/scrapes client + offline replay + fallback
├── test_agent.py     # 92-assertion test suite (fixed --today)
├── ml_corpus.py      # synthetic training corpus + held-out labels
├── ml_classifier.py  # Naive Bayes category + deadline-sentence models
├── ml_triage.py      # rules + ML combined triage (disagreements surfaced)
├── ml_model.json     # trained model artifact (word counts, 157 KB)
├── test_ml.py        # 19 ML tests (111 total)
├── ML.md             # ML method, evaluation, limits, timeline
├── demo.sh           # tests + pipeline + .ics + Olostep replay
├── README.md         # this file
├── SUBMISSION.md     # paste-ready Hack Days dashboard package
├── samples/          # 8 realistic notices + Olostep recorded response
│   ├── 01-groww-sip-autopay.txt
│   ├── 02-hackathon-deadline.txt
│   ├── 03-electricity-bill.txt
│   ├── 04-ipo-allotment.txt
│   ├── 05-workshop-invite.txt
│   ├── 06-2fa-warning.txt
│   ├── 07-credits-close-pt.txt
│   ├── 08-trial-relative.txt
│   └── olostep/recorded_scrape.json
└── out/              # generated by the demo (checklist.json/.ics)
```

Built for Homingo Hack Days 2026 (Automation track) by Swarnnim Agnihotri.
