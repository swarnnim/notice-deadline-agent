#!/usr/bin/env python3
"""ML-enhanced triage: rule-based extraction + ML second opinion.

Runs the Notice-to-Deadline Agent's deterministic pipeline (deadline
extraction, timezone conversion, urgency, next action) and layers the
ML models from ``ml_classifier.py`` on top:

- The ML category classifier predicts a fine-grained category. Where
  it agrees with the rule-based category, confidence rises; where it
  disagrees, the disagreement is printed — never silently merged.
- The deadline-sentence detector ranks the notice's date-candidate
  sentences. For low-confidence rule extractions, the ML ranking is
  the tiebreaker evidence a human reviewer sees first.

The rules stay authoritative for the deadline itself: they are
deterministic, testable, and auditable via ``--explain``. The ML
layer adds learned signal where rules are weakest — categorization
of unseen phrasings and ranking among competing date candidates.

Usage:
  python3 ml_triage.py --input samples/ --today 2026-12-01
  python3 ml_triage.py --text "SIP instalment due 4 Dec 2026" --today 2026-12-01
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import agent
import ml_classifier
import ml_corpus


def triage_notice(text: str, today: date, category_model, sentence_model,
                  source_name: str = "<text>") -> dict:
    item = agent.parse_notice(text, source_name, today)
    ml_label, probs = category_model.predict(text)
    agent_label = item.get("category", "other")
    mapped = ml_corpus.AGENT_CATEGORY[ml_label]
    ranked = ml_classifier.rank_deadline_sentences(sentence_model, text)
    candidates = [r for r in ranked if r["has_date_hint"]
                  and not r["low_evidence"]]
    return {
        "item": item,
        "ml_category": ml_label,
        "ml_confidence": round(probs[ml_label], 3),
        "ml_top_signals": [t for t, _ in
                           category_model.explain(text, ml_label, top=5)],
        "rule_category": agent_label,
        "category_agreement": mapped == agent_label,
        "ml_top_deadline_sentence": candidates[0]["sentence"] if candidates else None,
        "ml_sentence_ranking": candidates[:3],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="directory of notice .txt files")
    parser.add_argument("--text", help="single notice text")
    parser.add_argument("--today", default="2026-12-01",
                        help="reference date YYYY-MM-DD (IST)")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args(argv)

    today = date.fromisoformat(args.today)
    category_model, sentence_model = ml_classifier.load_models()

    texts = []
    if args.text:
        texts.append(("<text>", args.text))
    if args.input:
        for path in sorted(Path(args.input).glob("*.txt")):
            texts.append((path.name, path.read_text(encoding="utf-8")))
    if not texts:
        parser.print_help()
        return 1

    results = []
    for name, text in texts:
        result = triage_notice(text, today, category_model, sentence_model,
                               source_name=name)
        result["source_file"] = name
        results.append(result)

    if args.json:
        print(json.dumps(results, indent=2, default=str))
        return 0

    for r in results:
        item = r["item"]
        agree = "agree" if r["category_agreement"] else "DISAGREE"
        print(f"== {r['source_file']} ==")
        print(f"  deadline (rules): {item.get('deadline_ist')} "
              f"[{item.get('confidence')}] next: {item.get('next_action')}")
        print(f"  category: rules={r['rule_category']} "
              f"ml={r['ml_category']} ({r['ml_confidence']:.3f}) [{agree}]")
        print(f"  ml signals: {', '.join(r['ml_top_signals'])}")
        if r["ml_top_deadline_sentence"]:
            print(f"  ml top deadline sentence: {r['ml_top_deadline_sentence']}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
