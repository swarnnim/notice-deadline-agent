#!/usr/bin/env python3
"""ML layer for the Notice-to-Deadline Agent — multinomial Naive Bayes,
implemented from scratch in stdlib Python.

Two learned models, both trained on the synthetic corpus in
``ml_corpus.py`` and evaluated on the held-out real-style samples:

1. **Category classifier** — predicts a fine-grained notice category
   (investment / bill / hackathon / security / subscription / event).
   The rule-based agent keeps authority over deadline extraction; the
   ML category is a second opinion whose agreement/disagreement with
   the rule-based category is surfaced, never silently merged.

2. **Deadline-sentence detector** — scores each sentence of a notice
   for how deadline-bearing it looks. The agent already scores date
   candidates with keyword rules; this model learns the same signal
   from labeled sentences and can rank candidate sentences when the
   rules are unsure (low-confidence extractions).

Why Naive Bayes: it trains in milliseconds on a few hundred notices,
runs offline with no dependencies, and every prediction can be
explained by listing the words that pushed it — the same auditability
the rule-based `--explain` mode provides. The trained model is a
small JSON file (word counts per class), so inference needs no
training data at runtime.

Usage:
  python3 ml_classifier.py --train                 # build ml_model.json
  python3 ml_classifier.py --eval                  # metrics + confusion
  python3 ml_classifier.py --text "SIP due 4 Dec"  # classify one notice
  python3 ml_classifier.py --sentences notice.txt  # score each sentence
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import ml_corpus

MODEL_PATH = Path(__file__).with_name("ml_model.json")
ALPHA = 1.0  # Laplace smoothing

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9\-']*")


def tokenize(text: str) -> list[str]:
    """Lowercase unigrams + bigrams. Numbers are kept: amounts and
    day counts carry category signal (Rs, kWh, percent...)."""
    words = _TOKEN_RE.findall(text.lower())
    bigrams = [f"{a} {b}" for a, b in zip(words, words[1:])]
    return words + bigrams


class NaiveBayes:
    """Multinomial Naive Bayes with Laplace smoothing, log-space."""

    def __init__(self):
        self.classes: list[str] = []
        self.log_prior: dict[str, float] = {}
        self.log_likelihood: dict[str, dict[str, float]] = {}
        self.vocab: set[str] = set()
        self.default_log_prob: dict[str, float] = {}

    def fit(self, docs: list[tuple[str, str]]) -> "NaiveBayes":
        counts: dict[str, Counter] = defaultdict(Counter)
        class_docs: Counter = Counter()
        for text, label in docs:
            class_docs[label] += 1
            counts[label].update(tokenize(text))
        self.classes = sorted(class_docs)
        total_docs = sum(class_docs.values())
        self.vocab = set()
        for c in counts.values():
            self.vocab.update(c)
        v = len(self.vocab)
        for label in self.classes:
            self.log_prior[label] = math.log(class_docs[label] / total_docs)
            total_tokens = sum(counts[label].values())
            denom = total_tokens + ALPHA * v
            self.default_log_prob[label] = math.log(ALPHA / denom)
            self.log_likelihood[label] = {
                tok: math.log((n + ALPHA) / denom)
                for tok, n in counts[label].items()
            }
        return self

    def scores(self, text: str) -> dict[str, float]:
        tokens = [t for t in tokenize(text) if t in self.vocab]
        out = {}
        for label in self.classes:
            ll = self.log_likelihood[label]
            default = self.default_log_prob[label]
            out[label] = self.log_prior[label] + sum(
                ll.get(t, default) for t in tokens)
        return out

    def predict(self, text: str) -> tuple[str, dict[str, float]]:
        raw = self.scores(text)
        best = max(raw, key=raw.get)
        # Softmax over log scores for a readable confidence.
        peak = max(raw.values())
        exps = {k: math.exp(v - peak) for k, v in raw.items()}
        total = sum(exps.values())
        probs = {k: v / total for k, v in exps.items()}
        return best, probs

    def explain(self, text: str, label: str, top: int = 6) -> list[tuple[str, float]]:
        """Words that most pushed the prediction toward `label`
        (log-likelihood advantage over the runner-up class)."""
        probs_label = self.log_likelihood[label]
        others = [c for c in self.classes if c != label]
        contrib = []
        for tok in set(tokenize(text)):
            if tok not in self.vocab:
                continue
            mine = probs_label.get(tok, self.default_log_prob[label])
            best_other = max(
                self.log_likelihood[o].get(tok, self.default_log_prob[o])
                for o in others)
            contrib.append((tok, mine - best_other))
        contrib.sort(key=lambda x: -x[1])
        return contrib[:top]

    def to_dict(self) -> dict:
        return {
            "classes": self.classes,
            "log_prior": self.log_prior,
            "default_log_prob": self.default_log_prob,
            "log_likelihood": self.log_likelihood,
            "vocab": sorted(self.vocab),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "NaiveBayes":
        model = cls()
        model.classes = data["classes"]
        model.log_prior = data["log_prior"]
        model.default_log_prob = data["default_log_prob"]
        model.log_likelihood = data["log_likelihood"]
        model.vocab = set(data["vocab"])
        return model


# --------------------------------------------------------------------------
# Training / evaluation
# --------------------------------------------------------------------------

def train_models() -> tuple[NaiveBayes, NaiveBayes]:
    notices, sentences = ml_corpus.synthetic_corpus()
    category_model = NaiveBayes().fit(notices)
    sentence_docs = [(s, "deadline" if d else "other") for s, d in sentences]
    sentence_model = NaiveBayes().fit(sentence_docs)
    return category_model, sentence_model


def save_models(path: Path = MODEL_PATH) -> dict:
    category_model, sentence_model = train_models()
    payload = {
        "category_model": category_model.to_dict(),
        "sentence_model": sentence_model.to_dict(),
        "trained_on": "synthetic corpus (ml_corpus.synthetic_corpus, seed 20261208)",
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return payload


def load_models(path: Path = MODEL_PATH) -> tuple[NaiveBayes, NaiveBayes]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return (NaiveBayes.from_dict(payload["category_model"]),
            NaiveBayes.from_dict(payload["sentence_model"]))


_DATE_HINT_RE = re.compile(
    r"\b(\d{1,2}[:/.-]\d|\d{4}|\d+\s*(days?|weeks?|hours?)|"
    r"jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|"
    r"today|tomorrow|tonight|deadline|due|close|closes|ends?|before|by)\b",
    re.IGNORECASE)


def rank_deadline_sentences(sentence_model: NaiveBayes, text: str) -> list[dict]:
    """Rank a notice's sentences by deadline-bearing probability.

    Two guards keep the ranking honest on real notices:
    - Evidence gate: sentences with fewer than 3 in-vocabulary tokens
      (sign-offs, headers) are marked low-evidence and ranked last —
      a two-word sign-off must never outrank a real deadline sentence.
    - Date-candidate flag: sentences containing a date-like token are
      flagged; the agent only ever needs to rank those, because a
      deadline sentence without any date signal cannot yield a date.
    """
    ranked = []
    for sentence in ml_corpus.split_sentences(text):
        vocab_tokens = [t for t in tokenize(sentence)
                        if t in sentence_model.vocab]
        _, probs = sentence_model.predict(sentence)
        # Mail headers are metadata by construction; the agent strips
        # them at ingest, so they are never deadline candidates.
        is_header = bool(re.match(
            r"(from|subject|date|sent|to|cc)\s*:", sentence, re.IGNORECASE))
        ranked.append({
            "sentence": sentence,
            "deadline_prob": round(probs.get("deadline", 0.0), 4),
            "vocab_tokens": len(vocab_tokens),
            "has_date_hint": bool(_DATE_HINT_RE.search(sentence))
                             and not is_header,
            "low_evidence": len(vocab_tokens) < 3 or is_header,
        })
    ranked.sort(key=lambda r: (r["low_evidence"], -r["deadline_prob"]))
    return ranked


def _metrics(pairs: list[tuple[str, str]], labels: list[str]) -> dict:
    """pairs: (actual, predicted). Returns accuracy + per-class P/R/F1."""
    correct = sum(1 for a, p in pairs if a == p)
    per_class = {}
    for label in labels:
        tp = sum(1 for a, p in pairs if a == label and p == label)
        fp = sum(1 for a, p in pairs if a != label and p == label)
        fn = sum(1 for a, p in pairs if a == label and p != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        per_class[label] = {"precision": round(precision, 3),
                            "recall": round(recall, 3),
                            "f1": round(f1, 3), "support": tp + fn}
    confusion = {a: Counter(p for aa, p in pairs if aa == a) for a in labels}
    return {"accuracy": round(correct / len(pairs), 4) if pairs else 0.0,
            "n": len(pairs), "per_class": per_class,
            "confusion": {a: dict(c) for a, c in confusion.items()}}


def evaluate(samples_dir: Path) -> dict:
    category_model, sentence_model = train_models()
    notices, sentences = ml_corpus.synthetic_corpus()

    # 5-fold CV on the synthetic corpus (deterministic folds).
    folds = 5
    cv_pairs = []
    for fold in range(folds):
        train = [d for i, d in enumerate(notices) if i % folds != fold]
        test = [d for i, d in enumerate(notices) if i % folds == fold]
        model = NaiveBayes().fit(train)
        cv_pairs += [(label, model.predict(text)[0]) for text, label in test]
    cv = _metrics(cv_pairs, ml_corpus.CATEGORIES)

    # Held-out real-style samples: category task.
    held_pairs = []
    held_details = []
    for filename, label, _ in ml_corpus.HELD_OUT:
        text = (samples_dir / filename).read_text(encoding="utf-8")
        predicted, probs = category_model.predict(text)
        held_pairs.append((label, predicted))
        held_details.append({"file": filename, "actual": label,
                             "predicted": predicted,
                             "confidence": round(probs[predicted], 3)})
    held = _metrics(held_pairs, ml_corpus.CATEGORIES)

    # Held-out sentence task: does the detector rank the hand-labeled
    # deadline sentence first? Reported two ways: raw top-1 over all
    # sentences, and top-1 restricted to date-candidate sentences
    # (the ranking the agent actually uses).
    def _hit(top: str, deadline_sentences: list[str]) -> bool:
        return any(d.lower()[:40] in top.lower() or top.lower()[:40] in d.lower()
                   for d in deadline_sentences)

    rank1 = 0
    rank1_candidates = 0
    sentence_details = []
    for filename, _label, deadline_sentences in ml_corpus.HELD_OUT:
        text = (samples_dir / filename).read_text(encoding="utf-8")
        ranked = rank_deadline_sentences(sentence_model, text)
        top = ranked[0]["sentence"] if ranked else ""
        candidates = [r for r in ranked if r["has_date_hint"]
                      and not r["low_evidence"]]
        top_candidate = candidates[0]["sentence"] if candidates else ""
        hit = _hit(top, deadline_sentences)
        hit_candidate = _hit(top_candidate, deadline_sentences)
        rank1 += 1 if hit else 0
        rank1_candidates += 1 if hit_candidate else 0
        sentence_details.append({
            "file": filename, "top_sentence": top, "hit": hit,
            "top_date_candidate": top_candidate,
            "hit_date_candidate": hit_candidate})

    # Sentence task, synthetic 5-fold CV.
    sent_docs = [(s, "deadline" if d else "other") for s, d in sentences]
    sent_pairs = []
    for fold in range(folds):
        train = [d for i, d in enumerate(sent_docs) if i % folds != fold]
        test = [d for i, d in enumerate(sent_docs) if i % folds == fold]
        model = NaiveBayes().fit(train)
        sent_pairs += [(label, model.predict(text)[0]) for text, label in test]
    sent_cv = _metrics(sent_pairs, ["deadline", "other"])

    return {
        "category_synthetic_5fold_cv": cv,
        "category_held_out_real_samples": held,
        "category_held_out_details": held_details,
        "sentence_synthetic_5fold_cv": sent_cv,
        "sentence_held_out_top1": {"hits": rank1, "n": len(ml_corpus.HELD_OUT)},
        "sentence_held_out_top1_date_candidates": {
            "hits": rank1_candidates, "n": len(ml_corpus.HELD_OUT)},
        "sentence_held_out_details": sentence_details,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", action="store_true", help="train and save ml_model.json")
    parser.add_argument("--eval", action="store_true", help="print evaluation metrics as JSON")
    parser.add_argument("--text", help="classify a single notice text")
    parser.add_argument("--sentences", help="score sentences of a notice file")
    parser.add_argument("--samples", default="samples", help="samples dir for --eval")
    args = parser.parse_args(argv)

    if args.train:
        save_models()
        print(f"Saved {MODEL_PATH} ({MODEL_PATH.stat().st_size} bytes)")
        return 0
    if args.eval:
        print(json.dumps(evaluate(Path(args.samples)), indent=2))
        return 0
    if args.text:
        category_model, _ = load_models()
        label, probs = category_model.predict(args.text)
        print(f"category: {label} (confidence {probs[label]:.3f})")
        print("top signals:", ", ".join(
            f"{t} (+{v:.2f})" for t, v in category_model.explain(args.text, label)))
        return 0
    if args.sentences:
        _, sentence_model = load_models()
        text = Path(args.sentences).read_text(encoding="utf-8")
        for row in rank_deadline_sentences(sentence_model, text):
            flags = ("DATE " if row["has_date_hint"] else "     ") + (
                "LOW-EVIDENCE " if row["low_evidence"] else "")
            print(f"{row['deadline_prob']:.3f}  {flags}{row['sentence']}")
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
