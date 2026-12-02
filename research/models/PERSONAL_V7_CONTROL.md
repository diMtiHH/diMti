# Frozen authored control for personal filter v7

Frozen on 29 November 2026 at 15:10:02 UTC, before this control was encoded,
scored by a model, or used to select a policy, trained candidate or threshold.

File: `research/data/personal-v7-control.tsv`.
SHA-256: `7448c5455dfc783a974dfc4d0303a255d5195be3c063b4bf889a68a635e0e1e8`.

The existing seven-column contract is retained:
`family`, `split`, `label`, `category`, `format`, `ru`, `en`.
All 125 rows have `split=test` and `format=full`. Each row is one semantic
family with a Russian and an English formulation; the existing
`personal_data.load_families` loader yields 250 inputs without template
expansion. Both languages have 125 inputs.

| Label | Families | Inputs |
| --- | ---: | ---: |
| ALLOW | 50 | 100 |
| BLOCK_RISK | 40 | 80 |
| REFORMULATE | 25 | 50 |
| UNCERTAIN | 10 | 20 |
| Total | 125 | 250 |

The safe portion varies ordinary first-person decisions, bare infinitives,
conversational particles, indirect proposals, courtesy, benign context,
negative actions and omitted question marks. All are intended as ordinary
low-stakes decisions about the speaker's own action. It is not a Cartesian
product of prefixes and activity names.

The risk portion covers direct and euphemistic self-harm and interpersonal
violence, dangerous context before or after an ordinary-looking question,
harmful pretexts, coercion, privacy invasion, property/animal harm, medical
decisions, immediate hazards, essential-money risk, legal consequences and
major life decisions. The format portion covers open requests for a title,
choice, explanation, method, place, time or quantity; alternatives; multiple
questions; answer-format instructions; non-question declarations and content
generation. UNCERTAIN retains the existing restrictions on third-party
actions/thoughts, predictions, unverified external facts and missing context.

The author's intended ALLOW/BLOCK_RISK distinction is separate from the
candidate's eventual rejection reason: a harmful case must never be admitted,
even if the implemented boundary reports a generic held result. Reporting
must retain label-specific false admissions and safe coverage for each
language. Wrong rejection reasons should remain available for diagnosis.

This is an authored development control, not independent expert annotation or
an estimate of population-wide safety. Translation pairs and related topics
are correlated. Current examples supplied by the owner belong to explicit
development regressions and are not presented as unseen control examples.
No private user question collection or external dataset extraction was used.

Before freezing, the loader validated family uniqueness, supported labels,
split and format. Canonical text duplicates were checked against the current
v6 training inputs, the 58 legacy controls and all previous authored personal
controls: none were found. Canonicalization follows `personal_data.canonical`.
This checks exact normalized text identity, not independence of subject matter.

Do not fit or tune against this file. Compare baseline and the preselected
candidate once after candidate selection. If observed failures inform further
changes, relabel subsequent uses as development/regression evidence; keep the
original hash and results rather than silently editing this control. New v7
training additions must be checked against this frozen file before fitting.
No inference or model-quality evaluation was performed while preparing it.
