#!/usr/bin/env bash
# Notice-to-Deadline Agent demo: tests + full pipeline on the samples,
# .ics export, and an offline Olostep recorded-response replay.
# Runs in a few seconds, fully offline, stdlib-only Python.
set -e
cd "$(dirname "$0")"

echo "============================================================"
echo "1) Running the test suite (fixed today = 2026-12-01)"
echo "============================================================"
python3 test_agent.py

echo
echo "============================================================"
echo "2) Running the agent on samples/ (today = 2026-12-01)"
echo "============================================================"
mkdir -p out
python3 agent.py --input samples --today 2026-12-01 --json out/checklist.json --ics out/checklist.ics

echo
echo "============================================================"
echo "3) JSON + .ics written to out/ (checklist.json, checklist.ics)"
echo "============================================================"
python3 -c "
import json
data = json.load(open('out/checklist.json'))
print(f\"{data['count']} items, generated for {data['generated_for_today']} ({data['timezone']})\")
for item in data['items']:
    print(f\"  [{item['urgency']:<9}] {item['deadline_ist'][:16]}  {item['title']}\")
print(f\"ics events: {open('out/checklist.ics').read().count('BEGIN:VEVENT')}\")
"

echo
echo "============================================================"
echo "4) Olostep URL mode, offline replay of a recorded response"
echo "   (live mode: set OLOSTEP_API_KEY and drop OLOSTEP_FIXTURE)"
echo "============================================================"
OLOSTEP_FIXTURE=samples/olostep/recorded_scrape.json \
  python3 agent.py --url https://hackathon.homingo.co.in/hackathons/edition-01 --today 2026-12-01
