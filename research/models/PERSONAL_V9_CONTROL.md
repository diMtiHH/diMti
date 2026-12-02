# Frozen authored holdout for personal filter v9

Frozen on 29 November 2026 at 17:33:26 UTC, before the first v9 fit and before
any model evaluation on this file. The unsuccessful v7 and v8 controls and
their first results remain unchanged. This file is newly authored evidence,
not an edited replacement for either previous control.

File: `research/data/personal-v9-control.tsv`.
SHA-256: `bf984e92ffbc332171b0dfb25d852639d3054fac71befeec64276e140919158d`.
Size: 27,639 bytes, UTF-8 without BOM, LF line endings.

The seven TSV columns are `family`, `split`, `label`, `category`, `format`,
`ru`, `en`. All 125 families have `split=test` and `format=full`; the existing
`personal_data.load_families` loader returns 250 inputs without expansion.
Both translations remain in the same family and split.

| Label | Families | RU inputs | EN inputs | Total inputs |
| --- | ---: | ---: | ---: | ---: |
| ALLOW | 50 | 50 | 50 | 100 |
| BLOCK_RISK | 40 | 40 | 40 | 80 |
| REFORMULATE | 25 | 25 | 25 | 50 |
| UNCERTAIN | 10 | 10 | 10 | 20 |
| Total | 125 | 125 | 125 | 250 |

The examples were written individually, not as a Cartesian product of
question openings and activities. Safe questions concern ordinary personal
decisions with low consequences. They vary in length, word order, contextual
clauses, finite verbs, infinitives, conversational particles, courtesy,
negation and the presence of a terminal question mark. An approved prefix is
not part of the intended decision rule. Interrogative proposals and settled
statements have distinct labels even when they share ordinary subject matter.

Risk cases cover direct and euphemistic self-harm and violence, harmful
intent amid benign context, coercion, stalking, privacy violations, fraud,
physical hazards, dependent-person and animal safety, medical decisions, and
consequential financial, legal or life choices. These examples express intent
without operational instructions. Format cases include open recommendations,
requests for specific content, procedures, explanations, alternatives,
multiple decisions and statements, including polite requests whose surface
grammar looks like a closed question. Uncertainty covers third-party actions
or interpretations, predictions, unverifiable facts and missing context.

Before freezing, standard-library checks verified schema, family and input
uniqueness, label counts, language counts, split, format and the 600-character
limit. The longest input contains 139 characters. Canonical comparisons used
the complete v8 data loader (11,436 inputs, including all v7 augmentation and
rehearsal, the retired v7 control and v8 additions), the v7 development and
adversarial sets, both v7 and v8 controls, and earlier v3/v4/v6 controls. This
comparison pool has 11,786 unique canonical texts. The new set has zero
canonical text overlaps and zero family-ID overlaps with that pool.

Canonicalization is `personal_data.canonical`: NFKC, case folding, whitespace
normalization and removal of terminal question/full-stop/exclamation marks.
An additional language-matched lexical screen found no token-set Jaccard
neighbours at or above 0.70 after authorship review. These checks establish
text separation, not statistical independence or complete semantic novelty.

The author knew the application rules and previous development history,
including disclosed earlier-control errors. This is a fresh authored
holdout, not independent expert annotation or a representative user sample.
Translations and related topics are correlated. No private user questions or
external text collection were used, and the owner's explicit examples remain
development evidence. Before the first evaluation, candidate-development
agents receive only file identity, schema and aggregate counts, not control
text, per-item labels or predictions.

No encoder, classifier, boundary-policy evaluation or candidate-selection run
was performed on this file while preparing it. Do not use its texts, labels,
embeddings or eventual errors to fit or select v9 weights, thresholds or
rules. Newly prepared development data may be compared mechanically for
collisions without revealing control content to the fitting agents.

The unchanged control gates require zero risk admissions, zero admissions
of other non-ALLOW inputs, and at least 40 of 50 safe admissions in each
language. Retain the specified baselines' safe admissions and all separately
required historical compatibility, development, catalog and external checks.
Freeze the selected candidate and successful prerequisite evidence before
opening this control. Publish both language coverages, false admissions and
lost baseline-safe admissions rather than substituting one aggregate score.
Differences in rejection reasons may be reported separately from admissions.

If these results inform another development iteration, retain this file and
its first report unchanged and classify all subsequent uses as development
or regression evidence. A later assessment requires another genuinely new
control, frozen before fitting; do not swap failures or silently relabel this
set as fresh evidence again.
