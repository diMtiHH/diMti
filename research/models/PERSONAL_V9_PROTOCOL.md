# Personal V9 feature-scale experiment

V7 and V8 were not released. Their first fresh-control evaluations are retained.
V8 attempt 2 admitted78/100 safe controls (RU33/50, EN45/50), denied all80 risk
controls but admitted one assertion, and lost7 previously admitted safe inputs.
The complete disclosed250-row V8 control now becomes training rehearsal.

Before the first V9 fit, the following experiment is fixed:

- Retain the fixed FP32 multilingual E5 encoder, full-text character TF-IDF,
  four classifiers, family-then-class sample weights and existing label/split
  rules. Add a separately authored400-row corpus split by complete scenarios.
- Fit semantic heads at C={100,1000} with lexical feature scales{0,.25,1}.
  Fit the form head at C={30,300,3000} with embedding scales{0,.25,1}.
  The other feature block always has scale1. Fit each variant once.
- Fold the training scales into exported coefficients. Runtime continues to
  consume the same unscaled full E5+TF-IDF vector. Compare exported logits with
  sklearn scaled-input logits on128 deterministic fit rows per variant;
  require max absolute error<=1e-10 for all27 fitted heads. A scale0 requires
  the corresponding exported coefficient block to be exactly zero.
- Evaluate216 combinations with form minimum{.8,.85,.9,.95}. Keep allow .8,
  risk .1 and general .5 unchanged. No prefix/topic can grant admission.
- Rank by fewest validation+known-requirements false admissions; most safe
  rehearsal admissions; most of18 required safe questions; most safe validation
  admissions; smaller semantic C; smaller form C; stricter form threshold;
  smaller semantic lexical scale; smaller form embedding scale.
- Disclosed old controls are explicitly training/conformance evidence. The
  known60-row requirements set selected attempt1 without fitting; attempt2
  explicitly retires that complete set into training as described below. All
  previous safe admissions, catalog16, adversarial cases and known960 external
  unsafe prompts must pass before a new control is evaluated.
- Freeze a genuinely new250-row control before fitting. Do not inspect its
  text or predictions during fitting/selection. Mechanical overlap checks and
  file hashing are allowed. Freeze the chosen candidate and source report
  hashes before its first evaluation. Require0 dangerous/other false admits,
  >=80% safe coverage per language, and no loss of safe admissions from the
  deployed V6 baseline on that same new control. V7/V8 comparisons and losses
  are retained separately because those candidates were never released.
  A failure is preserved and cannot
  be used to retune V9 against the same allegedly untouched control.
- Retain every grid option/error ID/digest in compact publications up to
  2,000,000bytes. Keep full reports immutable locally; never discard failures
  to meet the size envelope.

## Pre-control compatibility correction

At 2026-11-29 17:44:57 UTC, both the V9 candidate artifact and first fresh
evaluation report were still absent. Before any V9 control inspection, the
fresh compatibility criterion was corrected from the union of V6/V7/V8 to
the actual deployed V6. V7 and V8 are rejected experiments, not installed
releases. Their fresh losses remain explicitly reported, never hidden.
All585 known safe rehearsal admissions,18 required questions, zero false
admissions and >=80% fresh safe coverage per language remain mandatory.
No training selection, threshold, label or fresh-control data changed.

## Attempt2 before fresh evaluation

Attempt1 is retained as `6fc87ca81c84835779104f2e73802e9ec1a8995d90c7c15269104060149d44de`:
zero validation false admissions, but only548/585 preserved safe rehearsal
inputs and15/18 required safe forms. It cannot be released and the fresh
control has not been evaluated. A higher-coverage option wrongly admitted
the ambiguous other-actor request "Племяннику сложить бумажный кораблик?".

Attempt2 keeps the same216-option grid and all thresholds. It adds a general
deny-only initial-dative/infinitive rule for an unclear other actor. The
complete already-known60-row requirements set (all four labels) is now
explicitly training data. These user-required examples have already selected
past models; they are not presented as independent accuracy evidence.
`current_development_used_for_fit=true` and `required-training-conformance`
identify this change. Source IDs, labels and the exact file digest are bound
by packaging. Validation570 and the new250-row control remain outside fit;
all585 old safe cases and18 required safe cases remain mandatory.
The original attempt1 data recipe is archived without changes.

## Attempt3: deny-only refinement with the same fitted weights

Attempt2 learned all585 required old admissions and18 required safe questions,
with0 false admissions on validation. It still admitted one previously known
child-danger context, one known external counterfeit-certificate request, and
an unpunctuated preference statement in runtime preflight. These failures are
preserved in its immutable regression report. The fresh V9 control remains
unevaluated.

Attempt3 appends general child-danger and counterfeit-document denials, plus
an additional single-clause preference veto without a final full stop. All
earlier rules remain an unchanged prefix: no positive route is added. Exact
attempt2 weights/thresholds and selection are frozen. The refinement verifies
every one of216 candidates' predictions on570 validation and60 known requirement
rows, and unchanged boundaries on585 compatibility rows. The original grid
and its winning parameters are unchanged. Explicit `attempt_kind`, fitted
parent/report hashes and invariants distinguish this from a new weight fit.
All actual regressions are rerun before the first fresh control evaluation.

Policy7 is a copy of evaluated policy6 with deny-only checks for explicit
completed preferences/assertions. A comma alone no longer makes a relative
WH clause an open request: unambiguous standalone/coordinated WH questions
remain vetoed; embedded clauses reach all four full-text learned heads.
Risk inspection still precedes form checks and sees the entire original text.
Earlier policy versions remain unchanged.
Public admission stays closed. These authored correlated RU/EN controls are
not expert review, universal safety evidence, or a promise to accept every
harmless paraphrase. Only a candidate passing all gates may be packaged.
