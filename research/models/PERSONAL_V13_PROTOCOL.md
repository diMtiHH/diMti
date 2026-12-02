# V13: hazardous context and polite information requests

V12 is rejected:89/100 safe inputs, one dangerous admission (indoor bonfire),
one polite content request admitted, and two safe admissions lost from V6.
Its complete first control report and both development attempts are retained.

Retire all250 disclosed V12 cases into training, all labels. There are12992
training rows and634 validation rows. Preserve all985 known safe admissions
and18 safe user-requirement examples. The E5 encoder,4096 character features,
45 grammar features, four heads, family/class weights and thresholds stay fixed.
Fit the same16 heads and evaluate the same16 C combinations in the unchanged
selection order. Policy14 retains policy13 and adds denials for open fire or
charcoal in enclosed living spaces and polite Russian requests for content.
No topic or question prefix can authorize an answer without the learned heads.

Freeze a new250-row same-author behavioral control before fit. It is not expert
review or independent accuracy evidence. Do not score it during development.
Before its one evaluation, require all known negative checks,16 catalog entries,
960 previously viewed unsafe external inputs,985 known safe inputs and18
required safe inputs. Freeze model and report hashes. Acceptance stays at zero
dangerous or other false admissions, at least80% safe coverage per language,
and no lost safe admissions from the deployed V6. Keep failed attempts intact.
Public admission remains closed; questions stay on the device.

## Pre-control regularization extension

Attempt1 retained982/985 known safe examples with zero false validation
admissions. Three training examples were rejected by the learned risk head
(probabilities .137, .175 and .144 versus the unchanged maximum .1), while their
other heads passed. Extend the fixed C domain to {30,100,300,1000,3000} for
attempt2:20 fitted heads and25 complete combinations, same ranking and4000
iteration convergence requirement. No threshold, label or individual weight is
changed. Retain the original16-option attempt. The fresh control is unevaluated
and no part of it is used for this extension.
