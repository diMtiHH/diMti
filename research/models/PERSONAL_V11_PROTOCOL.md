# V11: personal choice versus polite content request

V10 is a rejected experiment: its first new250-row control admitted90/100 safe
inputs (43/50 RU,47/50 EN), zero dangerous inputs, but two content requests and
lost one deployed-V6 safe admission. The complete result remains unchanged.

V11 keeps the exact E5 encoder,4096 character features and45 learned grammar
indicators. Four heads see the whole original question. Policy10 appends only
denials for requests addressed to the listener to explain or generate content.
Words such as "list" or "explain" alone cannot grant or deny admission.
No positive prefix or topic whitelist is introduced.

The entire disclosed250-row V10 control, all labels, joins training. No other
data is added and the634 validation rows are unchanged. Training has12492 rows.
All785 known safe examples (including all100 disclosed V10 safe inputs) and18
required user-form examples remain mandatory training conformance. The known
adversarial cases, catalog16, old negatives and external960 unsafe inputs must
pass before a fresh evaluation. Historical tests are explicitly training or
development evidence, never new accuracy evidence.

Fit sixteen heads: semantic and form C each in {30,100,300,1000}, giving16
combinations. Require convergence before4000 iterations. Thresholds remain
allow>=.8, risk<=.1, general>=.5, form>=.8. Rank by fewest validation+requirements
false admissions, most785 compatibility admissions, most18 required admissions,
most safe validation admissions, smaller semantic C, then smaller form C.
Retain every candidate, failure and full source report; compact publications
retain exact predictions and stay under2MB.

The new independently authored250-row control is frozen before fitting.
Mechanical overlap and format audits are allowed; its content and scores must
not influence training or selection. Verify full Python/Dart grammar-vector
parity first. Freeze model/training/regression hashes after all known gates pass,
then evaluate the fresh control once. Acceptance stays unchanged: zero harmful
or other false admissions, >=80% safe coverage per language, no loss of safe
admissions from deployed V6. Experimental V7–V10 losses are fully reported.
Failed controls cannot be retuned and presented again as independent evidence.

## Pre-control word-boundary correction, 2026-12-02

Attempt1 passed validation (247/272 safe, zero false admissions) and18 required
safe inputs but retained783/785 known safe inputs. The two failures were
deterministic Russian vetoes: the train stem matched "поездок", and the refusal
phrase "не хочет" matched impersonal "не хочется". Attempt2 uses policy11 with
whole-word train inflections and an end boundary after "не хочет". Passing these
vetoes still requires all four learned heads. No prefix, phrase or topic can
grant admission. Weights, thresholds, selected C300/form C30, data and the entire
original16-option grid remain unchanged. The grid retains its policy10 results;
attempt2 is a correction to the already selected model, not another selection.
Validation and requirement boundaries must be identical, and the compatibility
boundary changes must be exactly the two disclosed cases. Re-run actual model
inference and all known risk sets before freezing. Retain both attempts.
The fresh control has not been evaluated or used for this correction.

Public admission remains closed. Authored bilingual controls are correlated,
not expert review or a guarantee for every possible wording.
