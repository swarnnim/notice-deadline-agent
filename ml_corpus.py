#!/usr/bin/env python3
"""Labeled corpora for the Notice-to-Deadline ML layer.

Two corpora, kept strictly separate:

1. SYNTHETIC TRAINING CORPUS — generated from templates modeled on real
   notice formats (SIP reminders, electricity bills, hackathon mails,
   security warnings, trial notices, workshop invites). Every notice is
   assembled from labeled sentence parts, so the same generation pass
   yields (a) a notice-level category label and (b) sentence-level
   deadline-bearing / not-deadline labels. Generation is seeded and
   deterministic.

2. HELD-OUT REAL-STYLE SAMPLES — the eight hand-written notices in
   ``samples/`` (modeled on real mail: Groww SIP, Homingo submissions,
   MPMKVVCL bill, IPO registrar, Cyberwave workshop, GitHub 2FA,
   Devpost credits, Bitsbee trial). These are NEVER trained on. Their
   category labels and deadline-sentence labels below were assigned by
   hand. They are the honest test set: small (n=8 notices), so results
   on them are reported with that caveat, alongside 5-fold
   cross-validation on the synthetic corpus.

Stdlib only. No network, no API keys.
"""

from __future__ import annotations

import random
import re

# --------------------------------------------------------------------------
# Fine-grained ML categories. The rule-based agent uses four categories
# (investment / bill / hackathon / other); the ML layer predicts six and
# maps down for agreement checks.
# --------------------------------------------------------------------------

CATEGORIES = ["investment", "bill", "hackathon", "security", "subscription", "event"]

AGENT_CATEGORY = {
    "investment": "investment",
    "bill": "bill",
    "hackathon": "hackathon",
    "security": "other",
    "subscription": "other",
    "event": "other",
}

# --------------------------------------------------------------------------
# Synthetic templates. Slots: {sender} {amount} {date} {date2} {days}
# {name} {product}. Each template is (subject, [sentence parts]) where a
# part is (kind, text) and kind is "deadline", "metadata" or "body".
# --------------------------------------------------------------------------

_DATES = ["4 Dec 2026", "16 Nov 2026", "6 Dec 23:59 IST", "1 December 2026",
          "25/11/2026", "9 Jan 2027", "30 Dec 2026", "12 Jan 2027",
          "3 Dec 2026", "20 Dec 2026", "15 Dec 2026", "28 Nov 2026"]
_AMOUNTS = ["Rs 1,000", "Rs 89.00", "Rs 14,960.00", "Rs 499", "Rs 2,500",
            "Rs 750", "Rs 10,000", "Rs 199"]
_NAMES = ["Sam", "Swarnnim", "applicant", "consumer", "participant"]

_TEMPLATES = {
    "investment": [
        ("AutoPay reminder: your SIP instalment is coming up",
         [("body", "This is a reminder about your stock SIP in the {product} fund."),
          ("deadline", "Your next SIP instalment of {amount} is due on {date}."),
          ("body", "Please set up AutoPay, or add funds to your balance before the instalment date, so the order does not fail."),
          ("metadata", "Statement period covered by this reminder: {date2} to {date}.")]),
        ("IPO allotment advice and unblocking intimation",
         [("body", "Thank you for applying to the {product} IPO."),
          ("metadata", "Your application was submitted on {date2} through your broker."),
          ("body", "Shares allotted: 0. Amount unblocked: {amount}."),
          ("deadline", "Date of Refund: {date}."),
          ("body", "Please verify the refund has landed in your bank account after the refund date.")]),
        ("Your dividend payout is scheduled",
         [("body", "A dividend of {amount} has been declared for your {product} holding."),
          ("deadline", "The payout will be credited to your bank account by {date}."),
          ("metadata", "Record date for eligibility was {date2}.")]),
        ("Margin call: add funds to your trading account",
         [("body", "Your derivatives position has moved against you and your margin is below the required level."),
          ("deadline", "Please add funds of {amount} before {date} to avoid square-off of your positions."),
          ("metadata", "This notice was generated on {date2}.")]),
    ],
    "bill": [
        ("Your electricity bill is ready",
         [("metadata", "Your electricity bill for the billing cycle has been generated on {date2}."),
          ("body", "Bill amount: {amount}. Units consumed: 41 kWh."),
          ("deadline", "Please pay the bill amount due on {date} to avoid a late-payment surcharge."),
          ("body", "You can pay through the online portal, your bank app, or any authorised collection centre.")]),
        ("Broadband bill due this week",
         [("body", "Your monthly broadband bill of {amount} is ready."),
          ("deadline", "Pay by {date} to keep your connection active."),
          ("metadata", "Invoice generated on {date2} for the previous billing cycle.")]),
        ("Credit card statement generated",
         [("metadata", "Your credit card statement was generated on {date2}."),
          ("body", "Total amount due: {amount}. Minimum amount due is lower."),
          ("deadline", "Payment due date: {date}. Pay the total amount to avoid interest charges.")]),
        ("Water tax demand notice",
         [("body", "Property water tax of {amount} is payable for this quarter."),
          ("deadline", "Pay on or before {date} to avoid penalty."),
          ("metadata", "Assessment order issued on {date2}.")]),
    ],
    "hackathon": [
        ("Submissions close soon: final checklist",
         [("metadata", "The build phase started on {date2}, and you are at the midpoint."),
          ("body", "Before the submission window opens, run this quick check on your project."),
          ("deadline", "Submissions close {date}. Submit your project with the repo link and a demo video."),
          ("body", "Good luck to all participants.")]),
        ("Registration for {product} is now open",
         [("body", "Registrations are open for our national hackathon with prizes worth {amount}."),
          ("deadline", "Register your team before {date} to confirm your slot."),
          ("metadata", "This announcement was published on {date2}.")]),
        ("Your project was shortlisted",
         [("body", "Congratulations, your hackathon project has been shortlisted for the final round."),
          ("deadline", "Upload your final presentation by {date} to stay in the competition."),
          ("metadata", "Shortlist announced on {date2}.")]),
        ("Hackathon results announced",
         [("body", "The judges have completed evaluation of all hackathon submissions."),
          ("metadata", "Results were declared on {date2}."),
          ("deadline", "Winners must claim their prizes and certificates by {date}.")]),
    ],
    "security": [
        ("Action required: enable two-factor authentication",
         [("metadata", "We first wrote to you about this on {date2}."),
          ("deadline", "Your account must enrol in two-factor authentication (2FA) by {date}."),
          ("body", "After that time, access will be limited until enrolment is complete."),
          ("body", "Open your account security settings and add an authenticator app or security key.")]),
        ("Unusual sign-in attempt blocked",
         [("body", "We blocked a sign-in attempt from an unknown device."),
          ("metadata", "The attempt was recorded on {date2}."),
          ("deadline", "Review your account activity and change your password before {date} to keep your account secure.")]),
        ("Your password expires soon",
         [("body", "Your account password is about to expire under our security policy."),
          ("deadline", "Reset your password by {date} to avoid being locked out."),
          ("metadata", "Password last changed on {date2}.")]),
        ("Verify your identity to continue",
         [("body", "We need to verify your identity before enabling withdrawals."),
          ("deadline", "Complete identity verification by {date} or your account will be restricted."),
          ("metadata", "Verification request created on {date2}.")]),
    ],
    "subscription": [
        ("Your free trial ends soon",
         [("body", "A quick heads-up: your free trial of {product} ends in {days} days."),
          ("deadline", "Cancel from your billing settings before {date} and you will not be charged."),
          ("body", "When the trial ends, your plan moves to the paid tier and the first charge is taken from your saved payment method.")]),
        ("Your subscription renews this week",
         [("body", "Your {product} subscription of {amount} renews automatically."),
          ("deadline", "Renewal date: {date}. Cancel before renewal if you do not want to continue."),
          ("metadata", "Subscription started on {date2}.")]),
        ("Price change for your plan",
         [("body", "We are updating the price of your {product} plan to {amount} per month."),
          ("deadline", "The new price applies from {date} unless you cancel or change plans before then."),
          ("metadata", "Notice issued on {date2}.")]),
        ("Your storage is almost full",
         [("body", "You have used 92 percent of your cloud storage."),
          ("deadline", "Upgrade or delete files by {date} to keep uploads working."),
          ("metadata", "Usage measured on {date2}.")]),
    ],
    "event": [
        ("Live workshop today: build your first agent",
         [("body", "We are running a free live workshop for participants."),
          ("deadline", "The workshop runs on {date}, live on Discord. Register before it starts."),
          ("body", "No hardware or robotics experience needed. If you can write a little Python, you are ready.")]),
        ("You are invited: product launch webinar",
         [("body", "Join us for the launch of {product} with a live demo and Q and A."),
          ("deadline", "The webinar is on {date}. Save your seat before registrations fill."),
          ("metadata", "Invitation sent on {date2}.")]),
        ("Community meetup this Saturday",
         [("body", "Our developer community meets this weekend for talks and networking."),
          ("deadline", "RSVP by {date} so we can plan seating and refreshments."),
          ("metadata", "Meetup announced on {date2}.")]),
        ("Conference early-bird tickets ending",
         [("body", "Early-bird tickets for the {product} conference are selling fast."),
          ("deadline", "Book before {date} to lock the early-bird price of {amount}."),
          ("metadata", "Ticket sales opened on {date2}.")]),
    ],
}

_PRODUCTS = ["Nippon India Silver ETF", "Tree Pro", "Crystal Crop", "DevCloud",
             "Pixel Suite", "CodeFest", "StreamPlay", "DataWorks"]


def _fill(text: str, rng: random.Random) -> str:
    return (text.replace("{date}", rng.choice(_DATES))
                .replace("{date2}", rng.choice(_DATES))
                .replace("{amount}", rng.choice(_AMOUNTS))
                .replace("{days}", str(rng.randint(2, 14)))
                .replace("{product}", rng.choice(_PRODUCTS))
                .replace("{name}", rng.choice(_NAMES)))


def synthetic_corpus(n_per_class: int = 60, seed: int = 20261208):
    """Return (notices, sentences).

    notices:   list of (text, category)
    sentences: list of (sentence_text, is_deadline_bearing)
    """
    rng = random.Random(seed)
    notices, sentences = [], []
    for category in CATEGORIES:
        templates = _TEMPLATES[category]
        for i in range(n_per_class):
            subject, parts = templates[i % len(templates)]
            subject = _fill(subject, rng)
            filled = [(kind, _fill(text, rng)) for kind, text in parts]
            # Shuffle body order slightly for lexical variety, but keep
            # labels attached to their sentences.
            body_parts = filled[:]
            rng.shuffle(body_parts)
            text = subject + "\n\n" + "\n".join(t for _, t in body_parts)
            notices.append((text, category))
            for kind, sentence in filled:
                sentences.append((sentence, kind == "deadline"))
    rng.shuffle(notices)
    rng.shuffle(sentences)
    return notices, sentences


# --------------------------------------------------------------------------
# Held-out real-style samples (samples/*.txt). Labels assigned by hand.
# The deadline sentences are quoted exactly as they appear (whitespace
# normalized) so evaluation can match them inside each notice.
# --------------------------------------------------------------------------

HELD_OUT = [
    ("01-groww-sip-autopay.txt", "investment",
     ["Your next SIP instalment of Rs 1,000 is due on 4 Dec 2026."]),
    ("02-hackathon-deadline.txt", "hackathon",
     ["Submissions close 6 Dec 23:59 IST."]),
    ("03-electricity-bill.txt", "bill",
     ["Please pay the bill amount due on 16 Nov 2026 to avoid a late-payment surcharge."]),
    ("04-ipo-allotment.txt", "investment",
     ["Date of Refund: 25/11/2026"]),
    ("05-workshop-invite.txt", "event",
     ["Build your first Physical AI agent: Tuesday 1 December, 4:30 to 5:30 PM IST, live on the Cyberwave Discord."]),
    ("06-2fa-warning.txt", "security",
     ["Your account must enrol in two-factor authentication (2FA) by 1 December 2026, 00:00 UTC."]),
    ("07-credits-close-pt.txt", "hackathon",
     ["Last call: free Kiro credit requests close on 1 Dec at 12:00 PM PT."]),
    ("08-trial-relative.txt", "subscription",
     ["A quick heads-up: your free trial of Tree Pro ends in 3 days."]),
]


def split_sentences(text: str) -> list[str]:
    """Sentence split for the deadline-sentence task.

    Splits on line breaks first (headers, list items and sign-offs are
    their own units in real notices), then on sentence punctuation.
    Header lines (From:/Subject:/Date:) are kept as separate units so
    they never merge into the first body sentence.
    """
    units = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        for part in re.split(r"(?<=[.!?])\s+", line):
            part = part.strip(" -*")
            if len(part) > 12:
                units.append(part)
    return units
