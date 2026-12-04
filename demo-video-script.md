# Notice-to-Deadline Agent — demo video script

> **Re-rendered 4 Dec 2026 (v3)** after the live Olostep verification and
> the suite growing to 92 tests: the video now says 92 tests, Scene 6b
> shows the live `--url` run of 4 Dec 2026 (promo HMNG5KL redeemed, the
> 6 Dec submission deadline returned as primary, category hackathon)
> with the honest note that judging never needs a key (recorded replay +
> stdlib fallback built in), and the closing card reads "Built by
> Swarnnim Agnihotri". The previous 88-test render is preserved at
> `../../hidden_files/demo-video-v2-88tests.mp4`. Next step: upload and
> paste the public link into `SUBMISSION.md`.

**File:** `demo-video.mp4` (same folder)
**Length:** 2:56 (175.6 s) · 1280×720 · H.264 + AAC · 5,621,686 bytes (re-rendered 4 Dec 2026)
**Voice:** Kokoro TTS (`am_fenrir`, speed 1.0), generated locally, zero cost
**Captions:** the narration text below is burned into the bottom of each scene
**Visuals:** terminal-style frames rendered from real captured command output
(no output was fabricated; see "Commands shown" per scene)

Follows the 4-step demo script in `README.md`: show `samples/` → run
`./demo.sh` → show `out/checklist.json` → one live `--text` extraction,
plus the live Olostep `--url` run.

---

## Scene 1 — Title / the problem (0:00–0:20)

On screen: title card — "Notice-to-Deadline Agent", "Homingo Hack Days 2026 ·
Automation track", problem bullets, "Every notice → one sorted checklist
with the next action".

Narration / caption:
> This is the Notice-to-Deadline Agent, built for Homingo Hack Days.
> Notices pile up in your inbox: SIP reminders, hackathon mails, bills,
> refund advices. Their deadlines hide in prose, in mixed timezones, next
> to distractor dates. Miss one, and it costs money or a real
> opportunity. This agent does the triage.

## Scene 2 — The 8 sample notices (0:20–0:38)

Commands shown (real output):
```
$ ls samples/
$ cat samples/07-credits-close-pt.txt
```

Narration / captions:
> Here are eight realistic sample notices. Each hides its deadline in a
> different format: plain dates, day-month-year, a Pacific-time cutoff, a
> relative 'in three days'.

> This one says credit requests close 1 December, noon Pacific time.
> Watch what the agent does with that.

## Scene 3 — Run the demo: tests (0:38–1:16)

Command shown (real output, spread over four frames):
```
$ ./demo.sh
```
Test section: sample assertions + unit checks + hardening checks +
Olostep fetch-layer checks, ending "92 passed, 0 failed, 92 total", then
the pipeline header.

Narration / captions:
> One command runs everything: a 92-assertion test suite, then the
> pipeline on the samples. The tests pin the exact expected deadline for
> every notice.

> All 92 tests pass: every sample's deadline, category, urgency and next
> action match expectations.

> The hardening checks cover the hard cases: Pacific time crossing the
> date line, DST boundary days, leap days, impossible dates, distractor
> dates that must be rejected,

> and the Olostep fetch layer, replay-tested and verified live. Then the
> pipeline triages all eight notices.

## Scene 4 — The checklist (1:16–1:45)

Real `./demo.sh` checklist output: OVERDUE (electricity bill, IPO refund),
DUE TODAY (2FA deadline, workshop), THIS WEEK (credits PT→IST, SIP, trial,
Hack Days submission), then the NEXT ACTIONS list.

Narration / captions:
> The checklist sorts by deadline. Overdue first: an unpaid electricity
> bill, and an IPO refund to verify. Due today: a two-factor deadline
> and a 4:30 PM workshop. Every item carries its next action.

> This week: the noon-Pacific credits deadline lands at 1:30 AM IST on
> 2 December. SIP and trial end 4 December; submissions close
> 6 December. Below, next actions in deadline order.

## Scene 5 — JSON checklist (1:45–1:57)

Commands shown (real output):
```
$ head -16 out/checklist.json
$ python3 -c "import json; print(len(json.load(open('out/checklist.json'))['items']))"
8
```

Narration / caption:
> The same checklist is written as JSON: deadline in IST, category,
> urgency, next action. Eight items, ready to feed a dashboard, a
> reminder bot, or a calendar.

## Scene 6 — Live extraction, PT → IST (1:57–2:13)

Command shown (real output):
```
$ python3 agent.py --text "Credit requests close 1 Dec 12:00 PM PT, so send yours in soon" --today 2026-12-01
```
Output: deadline `2026-12-02 01:30 IST (in 1d)`, urgency `this-week`,
next action "Request the free credits before requests close".

Narration / caption:
> Live extraction — a fresh notice: 'Credit requests close 1 December,
> 12 PM Pacific, so send yours in soon.' The agent converts it to
> 2 December, 1:30 AM IST, marks it this-week, with the action: request
> the credits before they close.

## Scene 6b — Live Olostep run + calendar export (2:13–2:41)

Commands shown (real output):
```
$ OLOSTEP_API_KEY=… python3 agent.py --url https://hackathon.homingo.co.in/hackathons/edition-01 --today 2026-12-04
$ grep -c BEGIN:VEVENT out/checklist.ics
8
$ ls samples/olostep/
live-run-2026-12-04.json  recorded_scrape.json
```
The `--url` output is the agent's own rendering of the verified live run
saved at `samples/olostep/live-run-2026-12-04.json`: primary deadline
2026-12-06 23:59 IST, category hackathon; the page's earlier dates stay
listed under "Also".

Narration / captions:
> Notices also arrive as links. On 4 December this ran live through
> Olostep: promo HMNG5KL redeemed, and the 6 December submission
> deadline returned as primary, category hackathon. Earlier dates stay
> listed as secondary.

> The whole checklist also exports to a calendar file, one event per
> deadline. And judging never needs a key: recorded replay and a
> standard-library fallback are built in.

## Scene 7 — Closing (2:41–2:56)

On screen: closing card — pipeline summary, "Stdlib-only Python · zero
cost · no key required", "Homingo Hack Days 2026 — Automation track
(B1 · B3) · Built by Swarnnim Agnihotri".

Narration / caption:
> The Notice-to-Deadline Agent replaces manual deadline triage end to
> end: ingest, extract, classify, prioritize. Standard-library Python,
> zero cost, no key required. Built for the Homingo Automation track.

---

## How it was produced

- Real outputs captured by running, in this folder:
  `./demo.sh` (ends "92 passed, 0 failed, 92 total"),
  `ls samples/`, `cat samples/07-credits-close-pt.txt`,
  `python3 agent.py --text "Credit requests close 1 Dec 12:00 PM PT, so send yours in soon" --today 2026-12-01`,
  `head -16 out/checklist.json`, the item-count one-liner above,
  `grep -c BEGIN:VEVENT out/checklist.ics` → 8, and `ls samples/olostep/`.
  The live Olostep frame renders `samples/olostep/live-run-2026-12-04.json`
  through the agent's own `render_summary` (the 4 Dec 2026 live `--url`
  run: 6 Dec 2026 23:59 IST primary, category hackathon).
- Frames rendered programmatically (PIL, DejaVu Sans Mono) from those exact
  captured texts; long lines wrap as they would in a terminal.
- Narration generated with Kokoro (local venv, `am_fenrir`, speed 1.0),
  using the narration text above verbatim.
- Assembled with ffmpeg: per-beat H.264/AAC segments with 0.3 s fades,
  concatenated; verified with ffprobe (175.6 s, 1280×720, H.264 + AAC,
  5,621,686 bytes) on 4 Dec 2026, and by faster-whisper transcription of
  the final audio ("92 assertion test suite", "All 92 tests pass", live
  Olostep claim present, no 88-test or offline-only framing). Build
  assets: `../../hidden_files/video-v3-build/`.
