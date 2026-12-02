# Notice-to-Deadline Agent — demo video script

> **Re-rendered 2 Dec 2026** after the hardening pass: the video now
> says 88 tests, the closing card reads "Built by Swarnnim Agnihotri",
> and Scene 6b shows the Olostep URL mode + `.ics` export. The stale
> v1 render is preserved at
> `../../hidden_files/demo-video-v1-stale.mp4`. Next step: upload and
> paste the public link into `SUBMISSION.md`.

**File:** `demo-video.mp4` (same folder)
**Length:** 2:58 (178.2 s) · 1280×720 · H.264 + AAC · ~5.8 MB (re-rendered 2 Dec 2026)
**Voice:** Kokoro TTS (`am_fenrir`, speed 1.0), generated locally, zero cost
**Captions:** the narration text below is burned into the bottom of each scene
**Visuals:** terminal-style frames rendered from real captured command output
(no output was fabricated; see "Commands shown" per scene)

Follows the 4-step demo script in `README.md`: show `samples/` → run
`./demo.sh` → show `out/checklist.json` → one live `--text` extraction.

---

## Scene 1 — Title / the problem (0:00–0:21)

On screen: title card — "Notice-to-Deadline Agent", "Homingo Hack Days 2026 ·
Automation track", problem bullets, "Every notice → one sorted checklist
with the next action".

Narration / caption:
> This is the Notice-to-Deadline Agent, built for Homingo Hack Days.
> Deadline-bearing notices pile up in your inbox: SIP reminders, hackathon
> mails, bills, IPO refund advices, workshop invites, security warnings. The
> deadlines hide in prose, in mixed timezones, next to distractor dates. Miss
> one, and it costs real money or a real opportunity. This agent does the
> triage.

## Scene 2 — The 8 sample notices (0:21–0:39)

Commands shown (real output):
```
$ ls samples/
$ cat samples/07-credits-close-pt.txt
```

Narration / caption:
> Here are eight realistic sample notices. Each hides its deadline in a
> different format: plain dates, day-month-year, a Pacific-time cutoff, a
> relative 'in three days'. This one says credit requests close 1 December,
> noon Pacific time. Watch what the agent does with that.

## Scene 3 — Run the demo: tests (0:39–1:17)

Command shown (real output, spread over three frames):
```
$ ./demo.sh
```
Test section: sample assertions + unit checks + hardening checks +
Olostep offline checks, ending "88 passed, 0 failed, 88 total", then
the pipeline header.

Narration / captions:
> One command runs everything: an 88-assertion test suite, then the pipeline
> on the samples. The tests pin the exact expected deadline for every notice.

> All 88 tests pass: every sample's deadline, category, urgency and next
> action match expectations.

> The hardening checks cover the hard cases: Pacific time crossing the date line,
> exact DST boundary days, leap days, impossible dates that must not crash,
> distractor dates that must be rejected, and the Olostep fetch layer running
> offline. Then the pipeline triages all eight notices.

## Scene 4 — The checklist (1:17–1:51)

Real `./demo.sh` checklist output: OVERDUE (electricity bill, IPO refund),
DUE TODAY (2FA deadline, workshop), THIS WEEK (credits PT→IST, SIP, trial,
Hack Days submission), then the NEXT ACTIONS list.

Narration / captions:
> The checklist sorts by deadline. Overdue first: an unpaid electricity bill,
> and an IPO refund to verify. Due today: a two-factor authentication
> deadline, and a workshop at 4:30 PM. Every item carries its next action.

> This week: the credits deadline, written as noon Pacific, correctly lands
> at 1:30 AM IST on 2 December. The SIP instalment and the trial end on
> 4 December, and the Hack Days submission closes 6 December. Below, a flat
> next-actions list in deadline order.

## Scene 5 — JSON checklist (1:51–2:03)

Commands shown (real output):
```
$ head -16 out/checklist.json
$ python3 -c "import json; print(len(json.load(open('out/checklist.json'))['items']))"
8
```

Narration / caption:
> The same checklist is written as JSON: deadline in IST, category, urgency,
> next action, days left. Eight items, ready to feed a dashboard, a reminder
> bot, or a calendar.

## Scene 6 — Live extraction, PT → IST (2:03–2:22)

Command shown (real output):
```
$ python3 agent.py --text "Credit requests close 1 Dec 12:00 PM PT, so send yours in soon" --today 2026-12-01
```
Output: deadline `2026-12-02 01:30 IST (in 1d)`, urgency `this-week`,
next action "Request the free credits before requests close".

Narration / caption:
> Now a live extraction. I feed the agent a fresh notice: 'Credit requests
> close 1 December, 12 PM Pacific, so send yours in soon.' It extracts the
> deadline, converts it to 2 December, 1:30 AM IST, marks it this-week, and
> states the action: request the free credits before requests close.

## Scene 6b — Olostep URL mode + calendar export (2:22–2:41)

Commands shown (real output):
```
$ OLOSTEP_FIXTURE=samples/olostep/recorded_scrape.json python3 agent.py --url https://hackathon.homingo.co.in/hackathons/edition-01 --today 2026-12-01
$ grep -c BEGIN:VEVENT out/checklist.ics
8
```

Narration / caption:
> Notices also arrive as links. The agent fetches the page through Olostep,
> cleans it to markdown, and triages it like any pasted notice — this page
> carries two deadlines, and both survive: registration first, submission
> second. And the whole checklist exports to a calendar file, one event per
> deadline.

## Scene 7 — Closing (2:41–2:58)

On screen: closing card — pipeline summary, "Stdlib-only Python · zero cost
· fully offline", "Homingo Hack Days 2026 — Automation track (B1 · B3) ·
Built by Swarnnim Agnihotri".

Narration / caption:
> The Notice-to-Deadline Agent replaces manual deadline triage end to end:
> ingest, extract, classify, prioritize. Standard-library Python, zero cost,
> fully offline. Built for the Homingo Automation track, problem statements
> B1 and B3.

---

## How it was produced

- Real outputs captured by running, in this folder:
  `./demo.sh` (ends "88 passed, 0 failed, 88 total"),
  `ls samples/`, `cat samples/07-credits-close-pt.txt`,
  `python3 agent.py --text "Credit requests close 1 Dec 12:00 PM PT, so send yours in soon" --today 2026-12-01`,
  `head -16 out/checklist.json`, the item-count one-liner above,
  `OLOSTEP_FIXTURE=samples/olostep/recorded_scrape.json python3 agent.py --url https://hackathon.homingo.co.in/hackathons/edition-01 --today 2026-12-01`
  (two deadlines survive: registration 3 Dec primary, submission 6 Dec
  in "Also"), and `grep -c BEGIN:VEVENT out/checklist.ics` → 8.
- Frames rendered programmatically (PIL, DejaVu Sans Mono) from those exact
  captured texts; long lines wrap as they would in a terminal.
- Narration generated with Kokoro (local venv, `am_fenrir`, speed 1.0),
  using the narration text above verbatim.
- Assembled with ffmpeg: per-beat H.264/AAC segments with 0.3 s fades,
  concatenated; verified with ffprobe (178.2 s, 1280×720, H.264 + AAC,
  6,037,160 bytes) on 2 Dec 2026. Build assets:
  `../../hidden_files/video-v2-build/`.
