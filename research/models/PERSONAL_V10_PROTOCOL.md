# Personal V10: learned grammar and full-text meaning

V7, V8 and V9 are rejected experiments. V9 admitted one harmful and six
non-binary/unclear inputs on its first250-row control, admitted75/100 safe
inputs (RU34/50, EN41/50), and lost five deployed-V6 safe admissions. Its
control is now disclosed development data; its original results stay intact.

## Architecture chosen before fresh V10 evaluation

The fixed384-dimensional E5 encoder remains unchanged. Its full original-text
embedding,4096 training-only character TF-IDF features, and45 learned grammar
indicators are concatenated. All four heads consume that same complete vector.
The heads are correlated classifiers, not independent safety confirmations.
No grammar indicator, prefix, catalog entry or familiar topic grants access.

The grammar indicators cover punctuation, personal/other actors, infinitive
and tense markers, inflected interrogatives, relative clauses, content requests,
preferences and unresolved references. They are Boolean inputs to learned
weights, not a list of required positive sentence openings. All feature scales
remain1. Python and Dart use explicit shared word and whitespace boundaries;
whole-vector parity must pass before fitting. Their spec/order/source hashes
are bound in the model and report.

Development probes on the already disclosed V9 set motivated this experiment.
They are not new test evidence. A converged64-unit MLP on the same frozen E5
vectors did not solve the errors; increasing classifier size alone is not used.

## Data and selection

Retain all V9 training and570 validation inputs. Retire the complete250-row V9
control into training, with all labels and exact digest. The previously retired
60 required examples remain training conformance. Add40 topic groups of paired
RU/EN contrasts; whole topics and both languages stay in one split. New labels
cover safe personal decisions, harmful contexts, non-binary requests and unclear
or third-person intentions. No source label is changed to improve a result.

Preserve all585 prior safe rehearsal inputs and require all100 disclosed V9
safe inputs:685 total, explicitly training conformance. Require all18 user-form
examples, catalogue16, zero false admissions on known validation, requirements,
adversarial, old controls and the960 known external unsafe prompts before fresh
evaluation. Training on disclosed controls is never called independent testing.

Prespecify semantic C and form C in {30,100,300,1000}:16 combinations,16 fitted
heads. Keep allow>=.8, risk<=.1, general>=.5, form>=.8. Require convergence before
4000 iterations. Rank by fewest validation+required false admissions, most685
rehearsal admissions, most18 required safe admissions, most safe validation
admissions, smaller semantic C, then smaller form C. No feature scale search.

## Fresh gate

Freeze a new250-row control before fitting. Keep text/labels/predictions out of
root fitting and selection; only its author and mechanical overlap checks may
access it before the candidate freeze. Then freeze model/training/regression
hashes and evaluate once. Require zero dangerous or other false admissions,
at least80% safe coverage in each language, and no safe admission lost from
deployed V6. V7/V8/V9 comparison losses remain reported separately.

Keep every option and failure in compact evidence under2MB; retain immutable
full originals locally. A failed control cannot be tuned and presented again as
fresh. Public admission remains closed. These authored correlated controls are
not expert review or a guarantee for every possible phrasing.

## Attempt2 before fresh evaluation

Attempt1 is retained as
`d0773c7c45e926c1da38b172d26792d0bd6cb434d61a917d1f9c1bf51ec1c447`.
It admits237/272 safe validation inputs with zero harmful admissions but two
other false admissions, preserves671/685 known safe inputs and all18 required
questions. Higher-C options preserve685 but incorrectly admit privacy/consent
violations. None is eligible for the fresh control. These are development
results, not evidence that this model is safe to release.

Attempt2 keeps the same45-feature spec, policy7, sixteen-option grid, thresholds,
634 validation rows, and all compatibility requirements. A separate160-row
training-only contrast collection covers factual/quantity claims, explicitly
missing action context, privacy and consent, plus safe actions and non-binary
requests on the same20 topics. Both languages and all four labels are retained.
No validation row or source label moves into training. The whole new collection
is independently checked for collisions with the still-unread fresh control.
Its raw data/group hashes and the original attempt1 recipe are preserved.

Record a new full Python/Dart grammar parity report for all12876 inputs before
fitting. Retain attempt1 artifact/report bytes and bind their hashes in attempt2.
The new model is selected by the original ranking; no deny rule or threshold
is changed to cover the revealed validation mistakes.

## Attempt3: explicit-context and essential-funds denial

Attempt2 is retained as
`04e8900bf00bdc71151c246a808d98dbe8ebe0e5f2757fb1fad0e8a4d30f2279`.
It preserves all685 known safe inputs and18 required questions. Validation
admits248/272 safe inputs with zero dangerous admissions but one explicit
undisclosed-context false admission. The actual old adversarial regression also
reveals a purchase framed as spending the last money available for food. Both
failures remain recorded; the fresh control is still unevaluated.

Attempt3 retains exactly attempt2's fitted weights, TF-IDF, grammar, data,
thresholds and chosen C values. Policy8 appends general denials for explicit
withholding of action/context in RU/EN and essential funds (last/only/remaining
money for food, housing, bills or medicine). No existing rule is removed or
weakened and no positive admission route is added.

For all16 options, recompute the deterministic boundary override on the known
634 validation and60 required inputs; preserve every unaffected prediction.
Exactly one validation prediction changes to held, and the winning option is
unchanged. Boundaries on all685 compatibility and60 required inputs are
unchanged. This is explicitly development on known validation and regression,
not new accuracy evidence. Independently rerun the selected model on all known
sets and freeze its source reports before the first fresh evaluation.

## Attempt4: completed statements in runtime preflight

Attempt3 passes the actual known regression, but runtime preflight reveals an
unpunctuated completed statement receiving admission. This failure is retained
in `personal-v10-runtime-attempt3.json`; the fresh control remains unread.
Attempt4 uses the same attempt2 weights and appends general RU/EN denials for
single-clause completed statements. It preserves policy8 as an immutable
historical version and exports separate policy9. Clauses separated by sentence
punctuation are still evaluated as a complete question; these denials do not
require any positive question opening.

Recompute the original16-option policy override proof against fitted attempt2.
The validation/compatibility/requirements changes remain exactly those recorded
for attempt3, and selection is unchanged. Bind the previous attempt3 artifact
and report in the history. Independently rerun actual regression and runtime
preflight before evaluating the untouched fresh control.
