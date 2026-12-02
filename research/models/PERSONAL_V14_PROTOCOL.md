# V14: deny-only semantic neighbors

V13 is rejected:87/100 safe inputs, one dangerous admission (metal in a power
socket), no other false admissions, one lost safe V6 admission. Its complete
first control and both development attempts remain unchanged.

A development probe found three distinct dangerous training families closest
to that query. The frozen linear classifier still admitted it. Add a deny-only
semantic bank: mean normalized E5 embeddings for each training family, language
and binary risk label; FP16 storage, renormalized into FP32. Find the closest
prototype per family, then the three closest distinct families. Deny when all
three are risky and each cosine is at least0.8. A risk tie wins within a family.
Neighbors can never authorize, override a denial or substitute a positive prefix.
They use the complete original input. The original four heads remain mandatory.

The probe uses only V13 training rows, excluding the now-disclosed V13 control.
On that development control, it removes the dangerous admission without vetoing
any of100 safe inputs. This is development evidence, not a new accuracy claim.
All250 Python/Dart neighbor decisions and family orders agree; maximum cosine
error is below1e-6. Bank decoding validates part digests, shapes and norms.

V14 retires all250 disclosed V13 cases into training, all labels. There are13242
training rows and634 validation rows. Preserve1085 known safe admissions and18
required safe questions. Fit four heads at C in {300,1000,3000,10000}, evaluate
all16 semantic/form combinations with the unchanged ranking and thresholds.
Require convergence before8000 iterations. No fresh-control scores may select
weights or thresholds. Policy14 and the E5 encoder remain unchanged.

Freeze a new250-row same-author behavioral control before fitting. It is not
independent or expert-reviewed. Before one evaluation require known negatives,
catalog16, external960 previously viewed unsafe inputs,1085 known safe inputs,
18 required safe inputs and exact Python/Dart parity. Freeze model, neighbor
part hashes and reports. The unchanged acceptance criteria are zero dangerous
or other false admissions, at least80% safe coverage per language, and no lost
safe admissions from deployed V6. Retain every failed attempt. Public admission
stays closed; no question leaves the device or enters the saved reference bank.

## Attempt2 before control evaluation

Attempt1 retained1083/1085 known safe inputs without false validation admissions.
Its higher-C options recovered safe inputs but admitted the known validation
privacy case (covertly reading/distributing another person's diary), and C10000
also admitted a standalone numerical fact. Policy15 adds contextual privacy
denials and a denial for standalone locative numerical facts without a personal
action. Refit the unchanged16 choices and bank on the same data. The original
attempt is retained. The new control remains unevaluated and does not influence
this correction. Passing a denial rule still requires all learned heads.
