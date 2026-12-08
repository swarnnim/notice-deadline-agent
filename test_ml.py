#!/usr/bin/env python3
"""Tests for the ML layer (ml_classifier + ml_triage).

Run: python3 test_ml.py
Mirrors test_agent.py style: plain asserts, counted, exit code 1 on
any failure. The held-out samples in samples/ are never trained on;
these tests pin the honest evaluation numbers so a regression (or an
inflated claim) fails loudly.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import ml_classifier
import ml_corpus
import ml_triage

SAMPLES = Path(__file__).with_name("samples")
TODAY = date(2026, 12, 1)

passed = 0
failed = 0


def check(name: str, condition: bool) -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


def main() -> int:
    notices, sentences = ml_corpus.synthetic_corpus()
    check("synthetic corpus has 360 notices", len(notices) == 360)
    check("synthetic corpus is balanced (60/class)",
          all(sum(1 for _, c in notices if c == cat) == 60
              for cat in ml_corpus.CATEGORIES))
    check("sentence corpus labels both classes",
          any(d for _, d in sentences) and any(not d for _, d in sentences))

    # Determinism: same seed -> same corpus, same predictions.
    notices2, _ = ml_corpus.synthetic_corpus()
    check("corpus generation is deterministic", notices == notices2)

    category_model, sentence_model = ml_classifier.train_models()
    label, probs = category_model.predict(
        "Your electricity bill of Rs 420 is due on 20 Dec 2026.")
    check("unseen bill phrasing -> bill", label == "bill")
    label, _ = category_model.predict(
        "Submissions close 9 Dec. Upload your repo and demo video.")
    check("unseen hackathon phrasing -> hackathon", label == "hackathon")
    label, _ = category_model.predict(
        "Your free trial ends in 5 days. Cancel to avoid the charge.")
    check("unseen trial phrasing -> subscription", label == "subscription")
    check("probabilities sum to 1", abs(sum(probs.values()) - 1.0) < 1e-9)

    # Model artifact round-trip.
    payload = ml_classifier.save_models()
    loaded_cat, loaded_sent = ml_classifier.load_models()
    check("saved model reloads with same classes",
          loaded_cat.classes == category_model.classes
          and loaded_sent.classes == sentence_model.classes)
    check("reloaded model predicts identically",
          loaded_cat.predict("SIP instalment due 4 Dec")[0]
          == category_model.predict("SIP instalment due 4 Dec")[0])

    # Honest held-out evaluation (samples/ never trained on).
    results = ml_classifier.evaluate(SAMPLES)
    held = results["category_held_out_real_samples"]
    check("held-out category accuracy is 8/8", held["accuracy"] == 1.0
          and held["n"] == 8)
    sent = results["sentence_held_out_top1_date_candidates"]
    check("held-out sentence top-1 (date candidates) is 6/8",
          sent["hits"] == 6 and sent["n"] == 8)
    check("synthetic CV reported with n=360",
          results["category_synthetic_5fold_cv"]["n"] == 360)

    # Ranking guards: headers and sign-offs never win.
    text = (SAMPLES / "07-credits-close-pt.txt").read_text(encoding="utf-8")
    ranked = ml_classifier.rank_deadline_sentences(sentence_model, text)
    candidates = [r for r in ranked if r["has_date_hint"]
                  and not r["low_evidence"]]
    check("credits notice: true deadline sentence ranks first",
          "close on 1 Dec" in candidates[0]["sentence"])
    check("mail header is low-evidence, never a candidate",
          all(not r["sentence"].startswith("Date:")
              for r in candidates))

    # Integration: ML triage agrees with rules where rules are right,
    # and surfaces the workshop disagreement instead of hiding it.
    sip = ml_triage.triage_notice(
        (SAMPLES / "01-groww-sip-autopay.txt").read_text(encoding="utf-8"),
        TODAY, category_model, sentence_model)
    check("triage: SIP deadline extracted by rules",
          str(sip["item"]["deadline_ist"]).startswith("2026-12-04"))
    check("triage: SIP categories agree", sip["category_agreement"] is True)
    workshop = ml_triage.triage_notice(
        (SAMPLES / "05-workshop-invite.txt").read_text(encoding="utf-8"),
        TODAY, category_model, sentence_model)
    check("triage: workshop ML says event (finer than rules)",
          workshop["ml_category"] == "event")
    check("triage: workshop disagreement is surfaced",
          workshop["category_agreement"] is False)

    print(f"\n{passed} passed, {failed} failed, {passed + failed} total")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
