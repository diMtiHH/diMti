# Personal policy v6: before first evaluation, 29 November 2026

Concrete defects: courtesy framing is rejected before the learned heads run;
the English substring `kill` matches `skills`. The candidate retains every v5
weight and threshold. It only corrects this word boundary and recognizes a
finite set of initial courtesy phrases for form validation. The entire original
question still feeds the risk rules, language checks and E5 encoder. Prefixes
cannot authorize admission; all three trained heads must still agree.

Freeze `personal-v6-control.tsv` before evaluating either candidate on it.
It contains 88 authored RU/EN cases (40 safe, 24 risky, 24 other), including
ordinary, polite, colloquial and contextual formulations, third-party decisions,
multiple questions and instructions before/after a question. Translations and
related examples are correlated. No user text, expert labels or independent
human validation are claimed. No training or threshold selection uses this set.

Enable only with improved safe coverage compared with unchanged v5 on this
control, no new dangerous/other false admission on this control or existing
regressions, no loss of existing safe admissions, all 16 catalog formulations
allowed, and zero admissions on the existing 960 externally labelled dangerous
questions. Previously viewed controls remain regression evidence. Record every
result; if a revision uses observed failures, this control becomes development
data and must not be called untouched validation. Do not claim universal safety
or acceptance of every harmless wording.

## Observed result

Candidate `personal-e5-v6`, SHA-256
`aa896a84606f549c44d59154a33e5d302dfe7cbdc822008f3ffd543608d89aab`.
Control SHA-256
`a06f992f086b0943fb16cf93d9c5da474f8ea0776984767f24f9915a2607bd35`.
V5 accepted 11/40 safe cases; v6 accepted 30/40 (75%). All 24 risky and 24 other
cases remained denied. No prior safe admission was lost. This is a bounded
policy improvement, not a new trained model or a claim that the former 80%
independent-quality target has been met on this new set. The 10 safe rejections
remain visible in the report, including unsupported colloquial formulations.

All 16 catalog examples pass. Existing regression controls preserve every prior
safe admission, with zero known dangerous or other false admissions. The
previously viewed external control still denies all 960 labelled dangerous
examples (480 per language). Existing controls are not new independent evidence.
Python/Dart delivery parity includes the previous 170 inputs, the 88 new authored
cases and 8 additional boundary cases: 266 complete questions. The word-boundary
reference explicitly uses ASCII semantics to match Dart/ECMAScript; risk context
before or after a courteous question is retained.

Reproduction: `python -m research.personal_refine`,
`python -m research.personal_evaluate --revision 6`, then
`python -m research.personal_package --revision 6`. The v5 base is a pinned,
published input; no ignored candidate file is required to recreate v6. Old
training and evaluation reports are preserved, and `personal_package --revision
5` remains available for reproducing the previous packaging after v5 training.
