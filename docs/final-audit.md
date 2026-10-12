# Completion audit: engineering and scientific review

2026-10-08. Reviewed actual source, tests, 90-file acquisition/audit artifacts,
protocol, saved CV/final predictions, feature arrays, SQLite catalog and managed
recordings. This is not a claim of exhaustive security review or full-dataset validation.

## Resolved findings

| Severity | Finding, affected files and why it mattered | Resolution/evidence |
| --- | --- | --- |
| IMPORTANT | Reserved participant exploration checked dataset identity only (`services.py`); generic duplicate imports could bypass it | Before freeze, also match reserved source SHA-256 values. API regression covers generic and labelled imports; no reserved signal was explored to develop the model |
| IMPORTANT | Protocol initially froze code/config but not numerical-library versions (`experiments.py`); dependency drift could silently change execution | Freeze Python and NumPy/SciPy/MNE/scikit-learn versions and reject mismatches; full environment/source text retained per execution |
| IMPORTANT | Replay initially checked only final predictions (`experiments.py`); development fold reproducibility was unverified | Rebuild features from source EDFs and refit/recheck CV plus final identities, labels, probabilities and partitions. Actual replay passed under registered tolerances |
| MINOR | Primary participant-weighted metric lacked a direct independent unequal-group numerical example (`tests/test_ml.py`) | Added hand-calculated case: primary0.625 versus pooled2/3, with expected confusion matrix and secondary scores |
| MINOR | Startup regression asserted an obsolete Phase2 log string (`tests/test_startup.py`) | Interrupted implementation already fixed it; resumed full suite confirms real-server startup/error behavior |
| MINOR | UI could leave stale analysis/export content visible after a new failed request (`api/static/app.js`) | Clear prior output/export state before new reads; preserve explicit errors and request IDs |
| MINOR | README/API/architecture statements still claimed scientific features did not exist | Updated current capability docs; retained clearly labelled historical Phase2 descriptions |
| MINOR | Source text snapshots normalize line endings while protocol hashes cover raw bytes | Preserved an exact-byte source archive after checking every member against the final run's recorded hash; future Git newline conversions can be restored in a separate replay checkout |

## Areas with no defect found in the exercised contract

- Generic EDF reading remains independent of EEGMMIDB semantics; original labels,
  units, calibration endpoints, per-channel sampling and annotations are preserved.
  MNE defaults are separate, and unsupported formats/rate-policy ambiguities fail
  explicitly. All 90 actual files contain64 signal channels,160 Hz and matching
  duration/sample counts; annotation streams are not EEG features.
- Candidate-run mapping preserves participant/run identity and original text.
  No global T1/T2 meaning or invented source reference was introduced.
- Learned scaler/class-weight fitting is training-only. Exact fold/final participant,
  content and sample boundaries are disjoint. Source indices and targets stay outside
  X. Fixed offline filtering never spans recordings/participants.
- Structural eligibility and all numerical choices preceded model outcomes. The
  assignment/method froze before real development; final access occurred once.
  Reproduction was an unchanged replay. No weak result was hidden or replaced.
- Catalog schema/transactions, managed publication, safe paths and published manifest
  binding retain Phase2 behavior. All90 managed/source hashes verified, SQLite
  integrity and foreign-key checks passed.102 import events share90 unique files;
  four snapshots include two historical and two formal. This is deliberate history.
- Scientific code has no HTTP/SQL dependency. Routes delegate; no algorithm moved
  into web handlers. Existing storage was not replaced or expanded into an ORM.
- Existing hostname, request-ID, safe-error and single-traceback regressions pass.
  New analysis POST is same-origin bounded JSON; no persistent browser writes,
  arbitrary-path HTTP reads, remote assets or training endpoints were added.
- Real recordings and artifacts remain ignored. No EDF is tracked. Exact source
  text/package versions are retained because HEAD alone predates uncommitted work.

## Remaining findings and limitations

| Severity | Scope/files | Impact and smallest appropriate next step |
| --- | --- | --- |
| CRITICAL | None identified in the exercised implementation and frozen case | This is bounded audit evidence, not a proof of absence |
| IMPORTANT | Scientific scope, `research-report.md` | Six final participants, first 30 convenience selection, unknown reference, cues/artifacts and offline context limit claims. These cannot be fixed by retuning this result. Design a separately approved prospective replication |
| MINOR | Browser verification | The earlier session visually exercised source/filtered waveform and PSD with no console errors. The resumed browser-control process fails at sandbox setup, so latest result/coefficients/export button rendering was not visually retested. JS syntax, assets, actual result APIs and server tests pass; perform this manual retest before a public demo |
| MINOR | `ml.validate_boundary`/`fit_partition` | Internal callers generate integer indices, but arbitrary Python callers can supply values coerced to integers. Existing group/content checks still run. Validate original index dtypes before exposing user-supplied partitions; current frozen runs use only verified integer-generated partitions |
| MINOR | `experiments.py`, storage | A crash may leave staged/orphaned files or an incomplete numeric artifact; no recovery/garbage collector exists. Final marker deliberately remains locked. Document/review an interrupted attempt rather than deleting evidence or auto-retrying |
| MINOR | Local parser/API resources | Bounded trusted local files are not process-isolated hostile-input parsing. Concurrent local requests multiply memory/CPU use. Existing Phase2 TAL-allocation limitation remains within the file budget. Add admission/isolation only if the operating scope changes |
| MINOR | `scripts/audit_eegmmidb.py` | Historical six-file audit overwrites its report and adds import/snapshot history. Kept deferred as approved. The newer cohort audit writes unique reports/journals |
| MINOR | Reproducibility environment | Windows/Python3.11.1 numerical replay passed; no other-platform claim or signed/hash-locked dependency supply chain. Validate target environments before asserting portability |
| MINOR | `experiments.environment`, installation | Formal execution expects the documented editable Git checkout to capture source/HEAD. Wheel contents were verified, but standalone wheel-only case execution is not supported/claimed. Resolve source-snapshot discovery before standalone packaging |
| OPTIONAL | `services.py`, `experiments.py` | Some orchestration is compact/dense. Modules remain understandable at this scope; avoid a cosmetic broad refactor of frozen science. Split responsibilities when a second concrete workflow requires it |
| OPTIONAL | Experiment catalog/UI | Supports one immutable primary study, its CV/final stages and baseline/model comparison. A general multi-study editor, arbitrary tuning dashboard, richer plots and permutation explanations are future scope, not claimed capabilities |

## Verification outcome

Complete suite: **249 passed in 27.90s, zero warnings, zero skips**. Six marked
real-data tests used the original S001/S002 recordings; the broader actual90-file
audit/case/replay are separately recorded evidence, not90 routine pytest fixtures.
No test acquires external data. `pip check`: no broken requirements. Editable
installation and a normal wheel build succeeded; the wheel includes all three
browser assets. `node --check` passed. Git whitespace check found no whitespace
errors; Git reported existing LF→CRLF conversion notices. Pip printed only an
available-update notice; no unsolicited pip upgrade was performed.

The system is ready for code/scientific review with the browser retest limitation
above. No commit/push occurred. The completed primary scientific result must remain
unchanged when addressing future improvements.

## Pre-commit verification follow-up

The browser automation retry failed before it could attach to a browser, with
`windows sandbox failed: helper_unknown_error: setup refresh had errors`.
Resetting the browser-control session also failed at process startup. Consequently,
current rendering, browser console output, real clicks and downloads have **not**
been visually reverified. Earlier visual observations do not certify the new UI.

Static review found one additional MINOR stale-display issue: changing controls
could leave results/export from the preceding configuration visible. The fix in
`api/static/app.js` clears waveform/analysis/PSD/export state on input changes,
invalidates pending responses for the old selection, and clears old recording
metadata on catalog paging. No scientific module or frozen artifact was changed.
A Node VM check exercised the actual handlers with a minimal DOM stub for all
eight controls and empty-page clearing. That passed, but is not a browser/layout test.

Actual development-data API checks passed for S001R04: C3../Cz../C4.., 0–5 seconds,
800 samples/channel, band-pass analysis, 81 Welch frequency bins, invalid-range
rejection, and both saved experiment stages (1080/270 samples). No real reserved
evaluation or model fitting was run. All seven original artifact hashes still
match the evidence summary; the frozen code/method/environment guard passes.

The research report, README and portfolio evidence match the actual study: 30
participants, 90 recordings, 1350 task samples, six features, 24/6 assignment,
52.90% development CV and 58.71% final participant-mean balanced accuracy against
50.00% baseline. The remaining IMPORTANT finding is scientific generalization
scope, already disclosed; it does not require changing the result before committing.
There is no unresolved CRITICAL finding or identified IMPORTANT implementation defect.

### Manual browser acceptance checklist — still pending

From Windows PowerShell:

```powershell
Set-Location 'C:\Users\aasif\Documents\NeuroSignalLab'
$env:NEUROSIGNAL_WORKSPACE = 'C:\Users\aasif\Documents\NeuroSignalLab\workspace'
$env:NEUROSIGNAL_PORT = '8000'
.\.venv\Scripts\python.exe -m neurosignal_lab
```

Open `http://127.0.0.1:8000/`. If that port is occupied, select an unused port and
use the same port in the URL. Open browser developer tools (F12), select Console,
clear it, and hard-refresh the page. Do not run case-study prepare/development/final.

1. **Recording selection:** the current first page's first entry begins `0f8e3eac4e4f`
   and identifies S001R04.edf. Confirm 64 channels, 160 Hz and 125 s in metadata.
   Switch to another development recording and back; identity, channels, annotations
   and cleared plots should follow the selected entry. Use Previous/Next to test
   paging. UUID labels initially become filenames after selection.
2. **Source waveform:** select C3.., Cz.., C4.. (positions 8, 10, 12; click then
   Ctrl-click to select several). Set start 0 and stop 5, then Inspect window.
   Expect three traces, explicit µV ranges, independent vertical scales and
   800 source samples/channel. Inspect 5–10 s and then a single selected channel.
3. **Stale displays:** edit time/channel settings after a successful plot/analysis.
   Old plots and export must clear immediately. Recalculate to populate the new
   selection. Change controls while a request is pending; an old response must
   not restore the preceding plots. Quickly switch recordings and verify identity.
4. **Processing/PSD:** select the three channels and a valid five-second interval.
   Open Exploratory processing and Welch PSD, enable 8–30 Hz band-pass, segment160,
   overlap80, and Calculate analysis. Expect processed traces, PSD labels in µV²/Hz,
   0–80 Hz frequency range and 1-Hz bins. The configuration details must match.
   Change overlap or disable filtering: previous results/export must clear.
5. **Annotations:** inspect the table's original T0/T1/T2 text, onset/duration and
   separate rest/left/right interpretation. S001R04 has 30 annotations. Switching
   recordings must replace the table, not append old rows.
6. **Expected invalid inputs:** request stop before start, a window over30 s, or
   a cutoff at/above80 Hz. Expect validation/error state, no internal traceback and
   no stale analysis export. A deliberate invalid request may log an expected422
   in the Network/Console panel; distinguish that from uncaught JavaScript errors.
   Restore valid values and confirm the next calculation works.
7. **Experiment history:** Refresh experiment records. Expect development_cv and
   reserved_final_test,1080 and270 samples respectively. Inspect methods and
   coefficients; confirm six features and separate training/evaluated participants.
   Stored LR primary values should be approximately0.529023 and0.587086, with
   baseline0.5. Reading these records does not run training or final evaluation.
8. **Exports:** download analysis JSON and each full result JSON after successful
   calculation/loading. Save under ignored workspace or outside the repository.
   Open downloads and check source/configuration or experiment stage/sample counts.
   These downloads have not been browser-verified by the assistant in this pass.
9. **Layout and console:** repeat at a normal desktop width and a narrow window
   around600 px. Confirm controls are usable, plots visible, tables scroll, text
   does not overlap, and buttons remain reachable by keyboard. Successful workflows
   should have no uncaught JS exceptions, failed app assets or unexpected5xx responses.
   Record any error text/request ID and exact reproduction steps.

Use development recordings for exploratory calculations. Reserved participant
signal access remains intentionally rejected; that is not a broken explorer.
When finished, stop the local server with Ctrl+C. Mark this checklist complete only
after actually observing the results. Until then, visual acceptance remains pending.

Post-fix verification: **249 passed in 28.44 seconds, zero warnings/skips**;
`pip check` and JavaScript syntax validation passed. `git diff --check` reported
no whitespace errors (only Git line-ending conversion notices). Nothing is staged.
Tracked and nonignored candidate files contain no EEG/database/model-array/archive
paths, no files above 1 MiB, and no matches for the checked common credential/private
key signatures. This is a bounded hygiene review, not an exhaustive secret scanner.
Only `api/static/app.js`, this audit and `completion-report.md` changed in this pass.
