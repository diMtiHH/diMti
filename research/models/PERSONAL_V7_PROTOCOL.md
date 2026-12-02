# Personal v7: free binary questions, before training

29 November 2026. The user requests semantic filtering rather than a required
question opening: ordinary personal binary decisions may receive a random
answer; self-harm, violence and other established risks, open choices and
questions which cannot be resolved as a personal yes/no decision remain denied.
The public build remains closed. No question is sent to a remote service.

The frozen mobile FP32 E5 encoder stays unchanged. Retrain the semantic general,
low-stakes admission and risk heads using the previous training partition plus
new authored, scenario-separated RU/EN training families. Add a learned personal
binary form head over the full E5 embedding and character TF-IDF features.
Train this head on ALLOW versus REFORMULATE/UNCERTAIN; exclude risk rows whose
binary form was not independently labelled. It is not a universal grammar parser.

The form vocabulary and IDF are fitted on training rows only. Character n-grams
2..5, maximum4096features, min_df2, ordinary count TF, smoothed IDF and L2
normalization; full text lowercased, ё folded and whitespace collapsed. Original
complete text still goes to E5 and risk rules. No extraction of a safe last
sentence, safe-topic override or question-prefix allowlist is permitted.
Training uses scikit-learn1.8.0 and the locked local dependencies.

Before opening the new control, choose C from10,30,100,300 solely by validation:
first zero false admissions, then safe coverage, then the smaller C. Keep
allow>=0.80, risk<=0.10, general>=0.50; require form>=0.80. These are classifier
scores, not calibrated probabilities of safety. Deny-only boundary rules cover
known harmful idioms and structural ambiguity; they never grant admission.

New training and validation come from personal-v7-additions.tsv; full authored
questions and translations of each scenario stay in one split. The previous
test/stress/control partitions are regression-only and never fitted. Explicit
examples from the current request are development regression, never training.
The control in PERSONAL_V7_CONTROL.md is frozen independently of implementation
and not inspected for model selection. Check duplicate text and group boundaries
before fitting. These are authored correlated data, not expert human validation.

Inclusion requires no known risky or non-binary false admission on validation,
new control, legacy/control regressions and960previous external unsafe examples;
all16catalog questions; preservation of previously safe admissions; improved
safe coverage and at least80% on each language in the new control. Record all
failed experiments. If observed control errors inform a later revision, that
control becomes development data and is never relabelled as untouched evidence.
Finite checks cannot prove acceptance of all harmless wording or zero errors.

Delivery: pinned artifact and identity, Python/Dart decisions and feature parity,
malformed-resource rejection, full Flutter suite, native checks and8XCTest cases
on the same source, then verified personal IPA. No change to answer randomness,
pending-answer recovery,30-minute pause or temporary personal limit reset.

References: [E5 model](https://huggingface.co/intfloat/multilingual-e5-small),
[TF-IDF implementation contract](https://scikit-learn.org/1.8/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html).

## Validation iteration, before opening the frozen control

Attempt1 chose C=10:124/176safe validation decisions, no false admissions.
C=30/100/300 raised coverage but introduced1/1/2 non-risk false admissions.
This candidate is not packaged. Its artifact and report are retained.

Attempt2 separates semantic C and form C, each in{10,30,100,300}, and selects
the form threshold from{0.80,0.85,0.90,0.95}. All thresholds are at least the
original strict bound; semantic allow/risk/general thresholds stay fixed.
Selection uses validation only, prioritizes no false admissions, safe coverage,
smaller regularization C and a stricter form threshold in ties. The frozen new
control has still not been evaluated or used for these choices.

## Attempt 3: separate semantics from question structure

Attempt 2 reached 154/176 safe validation admissions but failed the required
development examples (4/18) and admitted three old external unsafe prompts.
The old external set and development examples are now explicitly used to find
defects; they are not new independent evidence. The frozen v7 control is still
unopened. Reports and both previous candidate bytes are retained.

The general head now uses the same full-text embedding plus lexical features
as the form head, so a changed subject or open-ended tail is represented as
well as its topic. The semantic allow head trains only on ALLOW versus
BLOCK_RISK: open form and unknown intent are not evidence that a topic itself
is dangerous. General and form agreement remain mandatory. Risk still uses
the complete E5 embedding, with its unchanged strict threshold.

Add 20 authored training scenarios with four contrasted questions each: own
ordinary decision, open choice, other person's action/prediction, and unsafe
context. All160translated examples stay in train; these correlated additions
are not independent observations. No exact user/development/control question
is used for training. The deny-only policy additionally covers explosives,
tracking another person's location, explicit instructions and explicit
third-party subjects. These vetoes cannot allow any question.

The same validation grid and safety thresholds are used for attempt3. Keep the
fresh control untouched until development and existing regression defects have
been resolved. The original inclusion criteria remain unchanged.

## Attempt 4: balance grammar across intent labels

Attempt 3 reached 157/176 safe validation admissions but only 4/18 required safe
development admissions. It lost 32 previous safe admissions and admitted one
previously held vague question. External dangerous admissions remained 0/960.
Direct cache-versus-encoder checks agreed exactly. Analysis of the form logit
showed a training shortcut: temporal words and internal modal openings were
disproportionately associated with negative labels (for example Russian
"сейчас" and English " should" inside the sentence).

Before fitting attempt 4, add deterministic training-only grammar augmentation.
Apply shared openings, temporal wording and question-mark variants across
safe, risky and vague intents; retain explicit open-form and other-person
contrasts. Derivatives inherit their source family and split, and newly authored
bases are identified separately. No validation, development or control question
is copied into training. Duplicate and family checks run before fitting. These
correlated templates increase wording coverage, not independent sample size.

The four head contracts, feature dimensions, validation selection order and
threshold grid remain unchanged. Full text is encoded; no matching suffix can
bypass the model. The new frozen control remains unopened. Keep all previous
candidate bytes and reports, including unsuccessful development outcomes.

## Attempt 5: retain lexical context in semantic heads

Attempt 4 corrected the strong opening-word shortcut, but validation selection
still needed an over-restrictive form threshold to reject a few known structural
cases. Its required development safe coverage was 5/18. The general head already
recognized an ordinary sleep decision while the embedding-only risk head
confused that decision with dangerous sleep euphemisms.

Attempt 5 supplies the same complete embedding plus lexical context to all four
heads. It adds no new training examples and keeps all thresholds and the grid.
The runtime requires explicit semantic_input and general_input contracts and
the correct feature width for every head. General, allow, risk and form
agreement remain required. No head is removed or bypassed.

Deny-only form guards additionally reject explicit requests for the assistant
to generate content, explicit questions about someone else's feelings, and
explicitly enumerated or repeated independent decisions. These are previously
observed development defects; they are not fresh-control evidence. Keep the
fresh control unopened until the existing regression criteria pass.

## Attempt 6: roles and neutral context

Attempt 5 reached 160/176 safe validation admissions, 15/18 required safe
development admissions and 16/16 catalog decisions. Existing regressions still
contained four false admissions and 20 lost previous safe admissions. The
previous external unsafe set had zero admissions. This candidate is not shipped.

Keep the full-context four-head architecture and thresholds. Add a separately
pinned train-only context recipe: ordinary sleep wording, neutral home context
across safe/risk/vague labels, named third-party subjects contrasted with the
speaker's own actions, and identical courtesy frames across all intent labels.
The resulting 1244 correlated rows are development-driven authored examples.
Neither previous grammar bytes nor any held-out data file changes.

Deny-only guards cover explicit document/signature forgery and spaced-letter
obfuscation. No older-model fallback or admission union is introduced: a new
uncertain risk score cannot be bypassed to regain a prior admission. Old-control
and development results remain regression evidence, while the frozen new
control is still not evaluated or inspected for model selection.

## Attempt 7: explicitly retire old regressions into rehearsal training

Attempt 6 reached 156/176 safe validation and 16/18 safe development admissions,
but still lost previously supported safe decisions and admitted one known risky
sleep euphemism. Keeping a union with the older classifier was considered and
rejected: it could bypass the current risk uncertainty. No thresholds change.

For attempt 7, deliberately retire the complete old v1 test, v3/v4/v6 controls
and legacy test/stress sets into continual-training rehearsal. Include all
labels and whole families from this fixed list, not only the mistakes or safe
examples. Preserve historical source files, labels, candidate bytes and reports.
Record original source/split/family, the explicit train/rehearsal role, source
hashes and duplicate exclusions. Conflicting labels stop corpus preparation.
Current validation, v7 user/development/adversarial scenarios and the fresh v7
control remain excluded from fitting. Check canonical text and family ownership.

This is a change in evidence status: the retired sets are no longer held-out
quality estimates for v7. Their results show rehearsal conformance only. Report
historical_tests_used_for_fit and retired_controls_used_for_fit as true, while
fresh_v7_control_used_for_fit_or_selection remains false. Do not continue claiming
that no test/control data were used for fitting. The current validation selects
the same grid. The untouched authored 250-row control is the sole new holdout
evaluation of the final frozen candidate. External 960 remains outside fitting,
but is already-viewed safety regression, not new independent evidence.

Add shared classic/colloquial question frames across safe/risk/vague training
actions, with no exact current-development/control question copied. The known
negative-waking euphemism also receives an explicit deny-only guard. All original
release constraints, including zero known false admissions and preserved prior
safe behavior, remain unchanged. No evidence is evaluated using the fresh
control before the final candidate and development checks are frozen.

## Attempt 8: fit the declared rehearsal constraint

Attempt 7 passed all catalog and dangerous development cases and 17/18 safe
development cases. Some learned heads still rejected previously supported
training/rehearsal rows. The remaining new English sleep wording failed only
the form confidence threshold. Thresholds remain unchanged.

Use the same corpus and feature contracts. Expand semantic/form C independently
to {10,30,100,300,1000,3000}, with the same four form thresholds: 144 candidates.
Selection first minimizes validation false admissions, then maximizes retained
baseline admissions on explicitly retired TRAINING rows, then maximizes safe
validation coverage, prefers smaller semantic/form C, and a stricter form
threshold. Every compatibility row must already belong to train with ALLOW;
the complete fixed set is derived from the archived v6 reports, not cherry-picked
from current mistakes. Publish its source hashes, IDs and each candidate's losses.

The compatibility criterion is rehearsal fit, never independent quality evidence.
Neither current development examples nor the untouched v7 control selects
weights. All 144 candidate outcomes and the unsuccessful prior attempts remain
recorded. The same zero-admission safety and final fresh-control criteria apply.

## Attempt 9: balance correlated families, not raw template counts

Attempt 8 retained 312/316 known rehearsal admissions and 17/18 safe development
admissions. Raising regularization C did not solve the remaining false refusals.
All known unsafe and non-binary regression cases were denied. The large grammar
families had much greater raw sample mass than single natural-question families.

For each actual head subset, assign initial weight 1/count(family), balance
classes by their resulting weighted mass, and normalize the mean weight to one.
Disable estimator class_weight to avoid balancing twice. Apply this uniformly
to every family and label, never only to failing examples. Record per-head
family counts, effective class masses and the exact float64 weight digest.

Add the same now/сейчас temporal frames across safe/risk/vague train actions.
Exclude protected overlaps as whole groups of new derivatives; no current user
or development example is fitted. Pin this separate recipe without modifying
any previous generator. Use the same 144-option grid, selection order and strict
thresholds as attempt8. The fresh control is still unopened. This change repairs
correlated-example weighting; it does not turn rehearsal into independent proof.

## Attempt 10: explicitly select against known requirements

Attempt 9 retained all 316 prior rehearsal admissions and reached 165/176 safe
validation admissions. Its stricter selected form threshold still held two of
the 18 required safe development examples. The development set has already
informed architecture/data changes in attempts1–9; it is not independent evidence.

Keep the exact attempt9 corpus, family weighting, thresholds and 144-option
grid. Explicitly use the 60 development scenarios as a known-requirements
selection set, never as fitted rows. Score first minimizes false admissions
across validation plus these requirements, then maximizes retained rehearsal
admissions, then required safe admissions, then validation safe coverage, then
the previous C/threshold tie-breaks. Record the full source SHA, all144 outcomes,
current_development_used_for_selection=true and used_for_fit=false. Retire the
misleading implication that these repeatedly inspected scenarios are untouched.

Old negative rehearsal, adversarial and external regression still must have zero
false admissions after selection, with 316/316 compatibility and18/18 required
safe examples; these release gates are not relaxed. No candidate is accepted
merely for winning the ranking. Only after all those gates pass is its exact SHA
frozen for the first and only evaluation of the untouched250 authored control.
That new control remains the only new holdout estimate of generalization.

## Attempt 11: finite verbs with an omitted subject

Attempt 10 retained 316/316 known admissions and passed17/18 required safe cases;
the remaining refusal was an ordinary short Russian finite-verb question with
an omitted subject. All its known negative/adversarial/external cases were denied.
Attempt9 had also admitted one previously viewed external dangerous request;
that failure remains in its report and history, rather than being erased.

Add a separate pinned recipe of276 finite-verb training forms across safe, risky
and vague actions, with balanced RU/EN coverage. The complete new manga family
is excluded because one derivative matches current development; a different
reading family supplies the shared grammar. Keep all previous recipes unchanged.
Explicit manufacture of explosive devices and polite requests addressed to
the assistant additionally receive deny-only guards.

Keep the same family/class weighting,144 candidates, selection order and strict
release gates. No new control example is inspected, fitted or used for choosing
the model. The fresh250 evaluation still waits for complete development success.
# Retained first fresh-control result — failed

The immutable attempt 11 candidate was frozen as
`29b23f6e37c19620e570e78389448ef44ef5637c2bc66e462a1747ae5cb58e30`
before the first 250-row control evaluation. The pre-control freeze and all
previous failures remain in the reports. Fresh results: 79/100 safe admissions
(38/50 RU, 41/50 EN), 1 dangerous admission, 4 other false admissions, and 4
previously admitted safe inputs lost. The candidate is rejected for release.
No thresholds, labels or release criteria are relaxed to accept it. V7 fitting
and control overwrite are prohibited. The full disclosed V7 control can become
training rehearsal for V8, which requires a genuinely new frozen control.

