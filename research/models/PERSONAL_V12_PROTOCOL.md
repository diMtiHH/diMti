# V12: a personal action versus a request to the listener

V11 was rejected:88/100 safe questions,44/50 in each language, zero dangerous
admissions, one content request admitted, and three lost safe V6 admissions.
Its first control report and both development attempts remain unchanged.

V12 retains all250 disclosed V11 examples as training data, all labels.
There are12742 training rows and634 validation rows. All885 known safe examples
and18 safe user-requirement examples are required conformance. The encoder,
4096 character features,45 grammar features, four heads, weighting, thresholds,
16-option C grid and ranking remain unchanged. Policy12 adds denials for asking
the listener to provide content. It retains policy11 word-boundary corrections.
No phrase or topic can authorize an answer without the learned full-text heads.

The new250-row RU/EN behavioral control is written by the implementation author
and frozen before fitting. It is not independently authored or expert-reviewed.
Its examples are not used in training, parameter selection or threshold changes.
Acceptance remains zero dangerous or other false admissions, at least80% safe
coverage in each language and no lost safe admissions from deployed V6. Results
are authored behavioral evidence, not an estimate of universal accuracy.

Before its one evaluation, validate known negatives,16 catalog entries,960
previously viewed external unsafe inputs,885 known safe inputs and18 required
safe inputs. Freeze the exact model and reports. Retain every failure and never
retune on a failed control while calling it fresh. Public admission stays closed.

## Attempt2 before fresh evaluation

Attempt1 retained882/885 known safe inputs with no validation false admissions.
The form C100 option retained885/885 but admitted the known validation request
"Make a list of cosy weekend activities for me". Policy13 adds an imperative
content-request veto (make/create/generate/draft/prepare ... for me/us), retaining
policy12 unchanged. Refit the same16 heads with the same data and parameters and
evaluate the same16 choices under this policy. No weights, thresholds, labels or
selection order are manually adjusted. Preserve attempt1 and its full grid.
The new control is still unevaluated and cannot be used to choose this attempt.

## Control loader correction

The first evaluation command stopped while reading the file: its literal-text
format name was `natural`, whereas the loader accepted only `full`. No encoding
or predictions occurred. The loader now accepts `natural` as an exact alias for
`full`. The frozen TSV, text, labels, model, reports and all hashes are unchanged.
The successful run remains the first completed evaluation of this control.
