# AccessDeadline — plain-language, screen-reader-first deadline reader

Live demo: https://swarnnim.github.io/notice-deadline-agent/accessibility/

An accessibility layer over the [Notice-to-Deadline Agent](../README.md).
Paste a student notice (hackathon, scholarship, exam, internship) and get the
deadline, the fee, the first step and the things to check — in plain words
first, and in a page built for screen readers, keyboards, large text and
high contrast. Runs fully in your browser: no account, no cost, nothing
leaves the page.

## What is new here (built 17 December 2026, Hack4Service: AcessHack)

- **Plain-language summary** — one short paragraph in simple words: the date
  as "Friday, 18 December 2026 — that is tomorrow", the fee as "nothing",
  the first step as a plain instruction. No jargon ("eligibility",
  "extraction", "confidence") in the summary.
- **Screen-reader support** — skip link, header/main/footer landmarks, a
  label on every control, a `role="status"` live region announcing results
  ("Action plan ready. Deadline Friday, 18 December 2026, tomorrow."),
  results as real headings and lists, focus moved to the results heading.
- **Large text** — Normal / Large (125%) / Extra large (150%), saved in the
  browser.
- **High contrast** — near-black/white/yellow palette (21:1 body text),
  follows `prefers-contrast: more` on first visit, plus `forced-colors`
  support.
- **Reduced motion** — follows `prefers-reduced-motion`, with a manual
  toggle; no smooth scrolling or animation when on.
- **Keyboard flow** — everything reachable by Tab with a visible 3 px focus
  outline; Control+Enter runs the analysis; Escape clears results.
- **No colour-only meaning** — every risk is prefixed with the text
  "Warning:"; the deadline badge is text, not colour.
- **Listen button** — reads the plain-language summary aloud with the
  browser's speech synthesis when available (hidden otherwise).
- **Contrast-tested palette** — every colour pair in `styles.css` is
  asserted in the tests: default body text 14.48:1, muted text 9.85:1,
  button 6.48:1, risk 12.94:1, link 10.71:1; high-contrast pairs 19.56:1+.

## What is reused (pre-existing, November–December 2026)

The deadline-extraction engine — date/fee/eligibility/document extraction,
action classification and risk heuristics — is the Notice-to-Deadline
Agent, reused with unchanged behaviour (its Python engine is
`src/notice_agent.py`; its JavaScript demo is the repo-root `index.html`).
The calendar (.ics) download and copy-as-Markdown actions are carried over
from that demo. Nothing about the base agent was re-dated or re-claimed:
this folder is the event-period work.

## Files

- `index.html` — the accessible page (landmarks, labels, live region)
- `app.js` — extraction engine (port) + plain-language summary + contrast
  helpers + display preferences + DOM wiring
- `styles.css` — rem-based styles, high-contrast and reduced-motion modes
- `tests/test_access.js` — 17 node tests (extraction, plain language,
  WCAG contrast of the exact palette, HTML structure, preferences)

## Tests

```sh
node --test accessibility/tests/test_access.js   # 17/17 pass
```

The base agent's Python tests still pass untouched:
`python3 -m unittest tests.test_notice_agent` (7/7, re-run 17 Dec 2026).

## Honest limits

- The tool reads only the text you paste; it does not check the official
  page. Always verify dates and fees there before you act.
- The plain-language summary is template-generated from extracted fields,
  not a human rewrite; it simplifies, it does not understand.
- Speech synthesis quality depends on the browser and device voices.
- Tested with keyboard + automated DOM/contrast checks; not yet tested
  with a live screen reader (NVDA/VoiceOver) — that is the next step.
