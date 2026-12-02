# Personal V8 experiment

V7 attempt 11 failed its first fresh 250-question control. Its artifact,
pre-control freeze, full evaluation and unsuccessful attempt history are
preserved. It was not packaged or released. The V7 control is now disclosed
development data, never described as an independent V8 quality estimate.

## Fixed before the first V8 fit

- Keep the fixed FP32 multilingual E5 encoder and four exported learned heads.
  Use the full text's embedding plus training-only character TF-IDF features
  for every head. No prefix/topic whitelist grants admission.
- Include the complete V7 training/validation data with original splits;
  retire all 250 V7 control rows, every label, into training. Add a separate
  bilingual corpus split by complete semantic scenario groups.
- Preserve family-then-class-balanced sample weights computed separately for
  each head. Form excludes risk rows without reliable form labels; allow
  excludes form/uncertain rows. General/risk retain all training rows.
- Fit six C values (10,30,100,300,1000,3000) for semantic and form heads;
  evaluate 144 combinations with form thresholds .8,.85,.9,.95. Other
  thresholds remain allow>=.8, risk<=.1, general>=.5.
- Select using, in order: fewest validation+known-requirements false
  admissions; most previously admitted safe rehearsal questions; most of
  18 mandatory safe development questions; most safe validation questions;
  smaller semantic C; smaller form C; stricter form threshold.
- The old 60-question requirements set is selected against, but not fitted.
  Old rehearsal sets, known adversarial questions and previously used external
  unsafe prompts must all show zero false admissions before fresh evaluation.
- Freeze a new 250-question bilingual control, distinct from training and
  all previous controls, before fit. Its text/predictions must not inform
  candidate selection. Only mechanical duplicate/hash checks are allowed.
- Before first fresh evaluation freeze candidate and full report hashes.
  Require zero dangerous/other false admissions, at least 80% safe coverage
  in each language, and no lost safe admissions from either old V6 or V7
  baseline on that same new control. No control-based threshold adjustment.
- Compact training publications may use up to 1,000,000 bytes, fixed before
  the first V8 fit. Retain all 144 options, every false-admission/rejection ID,
  compatibility losses and full-report digests. The larger publication limit
  changes no model or quality threshold; immutable full reports are retained.

Boundary policy version 6 adds deny-only checks for explicit permanent-sleep
euphemisms, content-generation requests, declarative statements and decisions
for another person. Indirect first-person binary requests can reach the learned
heads; this is not an admission by itself. V7 policy remains unchanged.

## Pre-control refinement: V8 attempt 2

Attempt 1 is retained with artifact SHA-256
`237c08426c6777a45e2119933c5eb518a0742bc104b9388eb00e20046d7a8c03`.
Its declared selection selected C=1000, form C=10 and form minimum .9: no
validation false admissions, 173/224 safe validation admissions, 430/480
rehearsal admissions and 10/18 known safe requirements. It did not satisfy the
prerequisites for fresh evaluation and was not released.

Before opening the fresh control, a general deny-only rule was added for an
explicit first-person declarative sentence ending with a full stop, without a
question mark or Russian interrogative particle. A higher-coverage option in
the retained validation grid had admitted such a statement as a question.
Attempt 2 keeps the same training data, weights procedure, 144-option grid and
thresholds. Its immutable report links both the exact previous report and
artifact digests. Publications retain every attempt and its unsuccessful
results; this refinement uses known validation evidence, never fresh-control
feedback.

This is an authored, correlated RU/EN evaluation, not expert review or a proof
of universal safety. False refusals remain possible. Public admission stays
closed; only a candidate passing every packaging check may enter a personal
build. A failed fresh control requires a new revision and new frozen control.
