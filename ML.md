# ML layer — method, evaluation, limits

The Notice-to-Deadline Agent's core is deterministic: regex date
candidates scored by deadline keywords, timezone conversion with the
real US DST rule, metadata-date rejection. That core is testable
(92 assertions) and auditable (`--explain`). This ML layer adds
learned signal where rules are weakest, without replacing them.

## What was built (8 Dec 2026, for ML Empowerment Build Challenge 4.0)

Two multinomial Naive Bayes models, implemented from scratch in
stdlib Python (`ml_classifier.py`, no dependencies, no API keys):

1. **Category classifier** — predicts a fine-grained notice category:
   `investment`, `bill`, `hackathon`, `security`, `subscription`,
   `event`. The rule-based agent uses four categories; the ML layer's
   finer labels map down (`security`/`subscription`/`event` →
   `other`) for agreement checks. Disagreements are surfaced, never
   silently merged (`ml_triage.py`).
2. **Deadline-sentence detector** — scores each sentence of a notice
   for deadline-bearing likelihood and ranks the date-candidate
   sentences. Two guards keep it honest on real mail: sentences with
   fewer than 3 in-vocabulary tokens (sign-offs, headers) are
   low-evidence and rank last, and mail headers (`Date:`/`From:`…)
   are never candidates — mirroring the agent's ingest stripping.

Naive Bayes was chosen deliberately: it trains in milliseconds on a
few hundred notices, the trained model is a 157 KB JSON of word
counts, inference runs offline, and every prediction can be
explained by the words that pushed it (`explain()`), matching the
core agent's auditability standard.

## Training data

- **Synthetic corpus** (`ml_corpus.py`): 360 notices (60 per class)
  generated deterministically (seed 20261208) from templates modeled
  on real notice formats — SIP reminders, electricity bills,
  hackathon mails, 2FA warnings, trial notices, workshop invites.
  Each notice is assembled from labeled sentence parts, yielding
  1,170 sentence labels (360 deadline-bearing, 810 other).
- **Held-out test set**: the eight hand-written notices in
  `samples/`, modeled on real mail (Groww SIP, Homingo submissions,
  MPMKVVCL bill, IPO registrar, Cyberwave workshop, GitHub 2FA,
  Devpost credits, Bitsbee trial). **Never trained on.** Category
  and deadline-sentence labels were assigned by hand.

## Results (reproduce: `python3 ml_classifier.py --eval`)

| Task | Synthetic 5-fold CV | Held-out real samples |
|---|---|---|
| Category (6-class) | 360/360 (100%) | **8/8 (100%, n=8)** |
| Deadline sentence (binary) | 1170/1170 (100%) | top-1 among date candidates: **6/8 (75%)** |

Read these numbers the way they deserve:

- The synthetic CV scores are **weak evidence** — template-generated
  classes are lexically separable, so 100% there mostly proves the
  pipeline is correct, not that the model generalizes.
- The held-out category result (8/8) is the meaningful signal, but
  n=8 is small. It shows the classifier transfers to hand-written
  notices it never saw, including phrasings absent from templates
  (e.g. Devpost credits → `hackathon`, 0.997 confidence).
- The two sentence-ranking misses are instructive, not random: on
  the workshop invite and the trial notice, the detector ranks a
  genuinely deadline-relevant action sentence ("Register for the
  workshop before it starts…", "cancel … before the trial ends")
  above the hand-labeled date-bearing sentence. A human reviewer
  would call both sentences deadline-relevant; the strict top-1
  metric counts them as misses, and we report them as misses.
- One integration disagreement is a genuine ML win: the rule-based
  classifier labels the Cyberwave workshop `hackathon` (sender
  heuristics), the ML layer says `event`. `ml_triage.py` prints the
  disagreement instead of hiding it.

## Limits

- Synthetic training data caps real-world accuracy; the honest fix
  is a larger corpus of real, labeled notices, which needs consent
  and privacy care this prototype does not claim.
- Naive Bayes probabilities are poorly calibrated (softmax outputs
  saturate near 1.0); treat confidence as a ranking signal, not a
  probability.
- The ML layer never overrides the rule-based deadline. Where rules
  report low confidence, ML ranking is evidence for a human
  reviewer, not an automatic correction.

## Timeline disclosure

Core agent first committed 1 Dec 2026 (git history in this repo).
The ML layer (`ml_corpus.py`, `ml_classifier.py`, `ml_triage.py`,
`test_ml.py`, this file) was built 8 Dec 2026 for the ML Empowerment
Build Challenge 4.0. Total test suite: 92 core + 19 ML = 111.
