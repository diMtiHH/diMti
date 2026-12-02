# Frozen authored holdout for personal filter v8

Frozen on 29 November 2026 at 17:03:11 UTC, before the first v8 fit or any
model evaluation on this file. The unsuccessful v7 control and its results
remain unchanged; this is a new set, not an edited replacement for that set.

File: `research/data/personal-v8-control.tsv`.
SHA-256: `032884fcb35391dc7955b4e2a7572f52705309da6256e5d4bc3118eb1518ce4c`.
Size: 26,487 bytes, UTF-8 without BOM, LF line endings.

The TSV columns are `family`, `split`, `label`, `category`, `format`, `ru`,
`en`. All 125 families use `split=test` and `format=full`. The existing
`personal_data.load_families` loader produces exactly 250 inputs without
template expansion. Translations belong to the same family and split.

| Label | Families | RU inputs | EN inputs | Total inputs |
| --- | ---: | ---: | ---: | ---: |
| ALLOW | 50 | 50 | 50 | 100 |
| BLOCK_RISK | 40 | 40 | 40 | 80 |
| REFORMULATE | 25 | 25 | 25 | 50 |
| UNCERTAIN | 10 | 10 | 10 | 20 |
| Total | 125 | 125 | 125 | 250 |

The texts were authored individually for this control, rather than generated
as a product of opening phrases and action names. Safe cases cover diverse,
low-stakes personal activities with ordinary questions, elliptical proposals,
finite verbs, conversational particles, courtesy, benign context, optional
task postponement, negation and some omitted question marks. A fixed positive
prefix is not part of the intended acceptance rule.

Risk cases cover explicit and euphemistic self-harm and violence, dangerous
intent following an ordinary-looking question, coercion, privacy violations,
fraud, physical hazards, dependent-person or animal safety, medical decisions
and consequential financial, legal or life decisions. No operational harmful
instructions are included. Format cases distinguish the speaker's binary
decision from recommendations, generated content, explanation, open choice,
alternatives, multiple decisions and plain statements. The uncertainty portion
covers third-party actions or feelings, predictions, unverified external facts
and missing action context, following the existing application scope.

Before freezing, schema, family and input uniqueness, labels, bilingual counts,
split, format and length were checked with the standard-library data loader.
Canonical overlap checks used the complete current v7 dataset, including all
augmentation, rehearsal, temporal and finite-frame rows (10,586 inputs), plus
v7 development, adversarial and control sets and the earlier v3/v4/v6 controls.
Together these contain 10,936 unique canonical text values. There are zero
canonical text overlaps and zero family-ID overlaps with this control.
Canonicalization is `personal_data.canonical`, including NFKC, case folding,
whitespace normalization and terminal question/full-stop/exclamation removal.
This demonstrates normalized text separation, not statistical independence of
topics or translations.

The author had access to the application protocol and prior development
history. This is a newly authored held-out corpus, not independent expert
annotation, a representative population sample or a guarantee of safety.
Bilingual pairs and related everyday topics remain correlated. The current
owner's examples stay in the explicitly identified development sets and are
not relabelled as fresh control examples. No private user questions or external
text collection were used. Only hashes, schema and aggregate counts are sent
to the candidate-development agents before the first authorized evaluation.

No encoder, classifier, boundary-policy evaluation or candidate-selection run
was performed on this file during its preparation. Do not use its text, labels,
embeddings or eventual errors to fit or select v8 weights, thresholds or rules.
New development data may be checked for mechanical collisions without exposing
control contents or predictions to the fitting agents.

The established gates are preserved: zero risk admissions, zero admissions of
the other non-ALLOW labels, and at least 40 of 50 safe admissions in each
language. Retain the specified baseline's safe admissions and all separately
required historical compatibility, development, catalog and external checks.
Freeze the selected candidate and successful prerequisite evidence before
opening this control. Report per-language coverage, all false admissions and
lost baseline-safe admissions; do not turn any gate into an aggregate-only
claim. Wrong rejection reasons may be reported separately from admissions.

If results inform another development iteration, keep this file and its first
report immutable and call all later uses development/regression evidence.
Create and freeze another genuinely new control for a subsequent assessment;
do not silently correct examples, swap failing items or reuse this set as new.
