# First case study — Evaluation Specification

Status: user-approved holdout policy; formal protocol FROZEN and executed.
Assignment and methodology both froze at **2026-10-08T22:28:55.289981+00:00**,
before real EEG model development. No numerical choice changed after outcomes.
Protocol digest: `29f85032bace94462f1d7e15dd37c5fae9bd4b56d1f98f63f86d1d01518421c9`.

Research question: Can hand-engineered EEG features distinguish imagined
left-fist movement from imagined right-fist movement in unseen participants?

Target: documented T1/T2 condition in EEGMMIDB acquisition runs 04/08/12 only.
Preserve original annotations separately from interpreted labels. This is
classification of instructed conditions, not proof of the physiological source.

Intended generalization/grouping: unseen participants; participant ID governs
every development/validation/final-test boundary. S001/S002 are development.

Cohort audit: prespecified S001–S030, runs 04/08/12. Eligibility is based only
on the structural/scientific checks recorded in SD-002, before model outcomes.
Record all unavailable, unsupported or ambiguous recordings. Do not silently
exclude participants or repair labels. All 30 prespecified participants passed;
90 recordings, no participant/recording exclusions. See SD-006 for observed evidence.

Holdout: six of 30 eligible participants (20%). Final: **S004, S008, S009, S010,
S016, S024**. Development: S001, S002, S003, S005, S006, S007, S011, S012, S013,
S014, S015, S017, S018, S019, S020, S021, S022, S023, S025, S026, S027, S028,
S029, S030. Assignments use the prespecified hash ordering, not signals or scores.

Development validation: five shuffled GroupKFold folds, seed 20261007, with exact
participant/sample assignments in development.json. No random epoch splitting.

Learned transforms: fit only on each training fold for development CV, and only
on development participants for the final model. No final-participant adaptation.

Final evaluation: freeze methodology, processing, features, model settings and
primary metric with an explicit timestamp BEFORE the first final evaluation.
Reserved participants cannot inform those choices. Evaluate the fixed baseline
and Logistic Regression on identical final samples. Preserve weak results.
Later outcome-informed changes are new exploratory/post-hoc experiments and
cannot overwrite the original prespecified result.

Numerical specification chosen 2026-10-07 before real EEG model outcomes and frozen
unchanged on 2026-10-08:
SD-004 defines one completed trial, known cue onset, offline full-recording context,
epoch [1,4) s, C3../Cz../C4.., as-recorded reference, 8–30 Hz order-4 Butterworth
forward/backward filter, no notch/resampling/baseline subtraction/artifact-threshold
rejection, 160/80 sample Hann Welch, and six log-power features. Reject unsupported
epoch boundaries explicitly. SD-005 defines participant-mean balanced accuracy,
secondary metrics, prior baseline, standardized balanced Logistic Regression,
fixed hyperparameters and grouped five-fold development CV. See those entries for
alternatives, rationale and limitations. Split seed: neurosignal-primary-20261007;
model/CV seed: 20261007. Reproduced probabilities use rtol=1e-9, atol=1e-12;
predicted labels and sample identities must match exactly.

Information available at prediction: a completed offline recording and known task
cue timing, using only that participant's recording context. Labels identify the
instructed condition; they are never predictor columns. Full-recording zero-phase
filtering uses future samples. There is no causal/online inference claim, and no
test-participant calibration, fitted normalization or adaptation.

Inclusion/exclusions: all 90 source files retained. T0 is excluded from the binary
target with a ledger entry. Tasks shorter than the epoch, off-grid sample boundaries
or outside recordings are explicitly rejected; none occurred in this case. No
amplitude/artifact-based rejection. Retained: 1,080 development epochs (546 left,
534 right), 270 final epochs (137 left, 133 right), each 480 samples at 160 Hz.
Source metadata/labels/provenance remain separate from the six-column feature matrix.

Training scope: StandardScaler mean/scale and balanced class weights are estimated
only on each training fold, then on all development data for final evaluation.
Fixed signal filtering/PSD/extraction operate within one recording/epoch, never
across participants. Baseline and Logistic Regression use identical partitions.

Execution record (UTC): development began 2026-10-08T22:29:08.186794+00:00;
final access began 2026-10-08T22:29:46.192354+00:00 and final result completed
2026-10-08T22:29:48.458771+00:00. A final-access marker prevents another primary
evaluation. Later reproduction replays the frozen computation and is labelled as
verification, not tuning or a replacement result.

Uncertainty: report participant scores and sample SD, not an IID-epoch confidence
interval. Six reserved participants and a convenience cohort cannot establish a
precise population estimate. Primary result and all secondary metrics are reported
in `research-report.md`, regardless of which looks more favorable.

Decision history: `scientific-decisions.md` SD-001–006. Machine-readable protocol is
`workspace/experiments/primary/protocol.json`; the shareable aggregate/configuration
copy is `docs/evidence/case-study-summary.json`. Hash-checked source/environment
snapshots and original results remain immutable. Synthetic tests are software
evidence only. The scientific defaults remain open to the user's critique; any
outcome-informed change now needs a separately labelled exploratory experiment.
