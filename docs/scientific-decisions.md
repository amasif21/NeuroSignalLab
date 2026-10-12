# Scientific decision register

Historical Phase 0 and Phase 2 decisions remain in their original documents.
This register records the completion work authorized in the master prompt and
the user's subsequent approval of a participant-level final holdout.

## SD-001 — Reserved participant test cohort

- Date/stage: 2026-10-07, before expanded-cohort acquisition or model development.
- Status: APPROVED by the user in this conversation.
- Question: How will the first case study assess unseen-participant generalization?
- Choice: Reserve approximately 20% of eligible participants for final testing;
  the proportion is provisional until structural feasibility is known. S001/S002
  remain on the development side. All runs/epochs of a participant stay together.
  Use participant-aware cross-validation within development. Fit learned
  transformations only inside the appropriate training partition.
- Rationale: Separate development decisions from the final performance estimate.
- Alternative: Prespecified grouped cross-validation without a separate final set.
- Tradeoffs: A holdout reduces development data and a small test cohort gives an
  uncertain estimate, but provides an assessment separate from development CV.
- Impact: The partition and its participant count affect uncertainty and performance.
- Timing: No model outcomes have been inspected. No assignments are frozen yet.
- Configuration/implementation: See `evaluation-specification.md`. Assignment and
  model execution are not implemented yet.
- Tests: Pending implementation; require disjoint groups, immutable assignments,
  development-only fitted transforms and a methodology freeze before final access.
- Change policy: Changing holdout philosophy requires approval. Never move people
  based on difficulty or model scores. Any outcome-informed change after final
  testing creates a separately labelled exploratory experiment, retaining the
  original primary result.

## SD-002 — Initial expanded structural audit

- Date/stage: 2026-10-07, before expanded acquisition or outcome inspection.
- Status: PROVISIONAL Level B bounded cohort default.
- Question: What data should the first bounded case study audit?
- Choice: S001 through S030 inclusive, runs 04/08/12: exactly 90 candidate files.
  Reuse the six originals. Download only the remaining 84 files. Ascending IDs
  provide a transparent convenience selection, not a random population sample.
- Rationale: Expand from two to thirty potential participant groups without
  acquiring all 327 candidate recordings or other task conditions.
- Alternatives: All 109 participants; a seeded random subset; a smaller pilot.
- Tradeoffs/impact: Bounded acquisition and serial inspection fit the local
  workflow, but selection bias and limited test-participant count restrict claims.
  No claim about uninspected participants or demographic representativeness.
- Source: https://physionet.org/content/eegmmidb/1.0.0/
- Pre-model criteria: Published identity-bound checksum, readable supported EDF,
  64 distinct signal labels, 160 Hz, voltage units uV, all three candidate runs,
  original T0/T1/T2 text, positive nonoverlapping in-bounds event intervals, and
  both task conditions. Record sample-grid alignment and channel-order agreement.
  These assess structural compatibility, not artifact absence or task compliance.
  Do not select by signal appearance, model score, or apparent task difficulty.
  Unexpected contradictions are review findings, not silent repairs/exclusions.
- Timing: No expanded-cohort waveform/features/model outcomes inspected.
- Configuration/code: `scripts/audit_cohort.py`; no partition is created by it.
- Tests: Downloader integrity/path bounds and offline audit tests accompany code.
- Change policy: Record any expanded/revised selection before outcomes; preserve
  earlier audit reports and selection history. Recheck eligibility before freezing
  counts. Structural inspection of candidate test recordings is permitted; it
  must not become preprocessing/feature/model selection using their signals.

Dataset attribution: Schalk (2009), EEGMMIDB v1.0.0, DOI 10.13026/C28G6P,
Open Data Commons Attribution License v1.0. Full citations remain in
`phase-2-audit.md`. Real data and generated artifacts stay outside Git.

## SD-003 — Bounded source display

- Date/stage: 2026-10-07, exploration; no model outcomes inspected.
- Status: PROVISIONAL Level B operational/display default.
- Choice: At most 16 channels, 30 seconds, 250,000 input values and 2,000 output
  points per channel. Min/max bins retain original sample timestamps; this is
  a display envelope, never a resampled analysis signal. Display volts as µV.
- Why: The source files measured in Phase 2 need about 10 MiB when fully decoded;
  these smaller bounds cap browser payloads and selected arrays (2 MB of float64
  input values), though MNE/interpreter overhead is additional. Requests are lazy.
- Alternatives: Full arrays; simple stride reduction; antialias scientific resampling.
- Tradeoffs/impact: Min/max retains spikes but connecting selected samples can
  distort apparent shape. Independent vertical axes prohibit visual amplitude
  comparison without reading numeric scales. No effect on scientific arrays.
- Policy: Mixed-rate files retain metadata but waveform access is rejected pending
  an explicit rate policy. MNE documents implicit upsampling and lazy-slice edge
  artifacts: https://mne.tools/stable/generated/mne.io.read_raw_edf.html
- Code/config: `ingestion/waveform.py`, `WaveformLimits`; API exposes stricter
  channel count validation. Original labels/source sampling are preserved.
- Tests: `test_waveform.py` tests calibration, boundaries, impulses, budgets,
  unit/rate rejection, API integrity and local assets. Rebenchmark before raising
  limits; no clinical-quality claim follows from displaying a waveform.

## SD-004 — Initial offline signal, epoch and feature definitions

- Date/stage: 2026-10-07, before cohort assignment and before all model outcomes.
- Status: PROVISIONAL Level B; not yet a frozen formal experiment.
- Prediction unit: One completed, known-cue T1/T2 trial. Fixed epoch [1,4) seconds
  after annotation onset. This does not claim continuous intention detection or
  online operation. Original annotations and all rejected events stay in a ledger.
- Epoch rationale: Avoid the immediate cue onset and use a fixed three-second
  interval contained in the six verified files' 4.1-second tasks. Cue confounding
  remains; delay does not prove its elimination. Short/off-grid/out-of-bounds
  trials are explicitly reported, not clipped. Broader feasibility is pending.
- Reference: Preserve the as-recorded unknown reference. Do not invent a source
  reference. Common average is an available explicit operation, not the default.
- Candidate case-study channels: exact source labels C3.., Cz.., C4..; small central
  selection limits dimensionality and focuses on the documented motor task.
  Missing labels require review. No outcome-based channel selection.
- Filter proposal: 8–30 Hz Butterworth, order 4 prototype, SOS forward/backward,
  odd edge padding, per recording before epoch extraction. Double-pass magnitude
  response differs from a single pass; future recording context is used. Record
  boundaries may have transients. This is an offline setting only.
- Notch/resampling: None by default; original 160 Hz supports the chosen band.
  Explicit configurable notch and antialias polyphase resampling are available
  for exploration, not automatically enabled for the primary experiment.
- PSD: Welch, periodic Hann, 160-sample segments, 80-sample overlap, constant
  detrending, mean averaging, density V²/Hz, no zero padding (1-Hz bins at 160 Hz).
  https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html
- Features: Per channel log10 integrated power relative to 1 V² in [8,12] and
  [13,30] Hz, trapezoidal integration with interpolated band endpoints. Six
  proposed primary features. Floor at 1e-24 V² prevents log(0), is numerical,
  and is not a physiological threshold. These bands are conventions, not facts
  about universal rhythm boundaries. No baseline subtraction or amplitude-based
  artifact rejection; retain artifacts as an explicit limitation.
- Alternatives: Full event, different cue delay, more/all channels, common average,
  other filter designs, unfiltered band powers, relative powers, time features,
  different Welch resolution. Each could materially change numerical results.
- Tradeoffs: A narrow fixed feature set is understandable but may underfit; the
  chosen passband attenuates its edge frequencies. Missing low/high-frequency
  information and unknown reference may limit transfer between participants.
- Config/code: ProcessingConfig (`processing.py`), EpochConfig (`samples.py`),
  WelchConfig (`spectral.py`), FeatureConfig (`features.py`). Time-domain statistics,
  relative powers, peak frequency and entropy are exploratory functions only.
- Tests: `test_processing_spectral.py`, `test_samples_features.py`; controlled
  tones, calibration units, antialias behavior, half-open sample boundaries,
  explicit exclusions and stable duplicate-content sample identity.
- Change policy: Before freeze, record new choices and rerun numerical/feasibility
  tests. After outcome inspection preserve this entry and identify any replacement
  as outcome-informed. Never replace an original primary result with a tuned one.

## SD-005 — Fixed model and primary metric

- Date/stage: 2026-10-07, before any real EEG model outcome or partition assignment.
- Status: PROVISIONAL Level B numerical/evaluation settings within approved SD-001.
- Choice: Primary score is the arithmetic mean of each evaluated participant's
  balanced accuracy (mean recall across left and right). Give participants equal
  weight rather than giving longer recordings more influence. Require both
  retained classes per participant. Report individual scores and sample SD;
  do not present epoch-based uncertainty as independent-participant uncertainty.
- Secondary: pooled balanced accuracy, accuracy, right-class precision/recall/F1,
  right-class ROC-AUC and confusion matrix ordered left/right. Zero undefined
  precision/F1 when no right prediction is made; retained labels are both present.
- Models: DummyClassifier(strategy='prior') versus StandardScaler fitted inside
  each training partition followed by L2 Logistic Regression, C=1, lbfgs,
  max_iter=1000, tolerance=1e-6, class_weight='balanced', seed 20261007.
  No hyperparameter search, model selection or outcome-based filter selection.
- CV: Five GroupKFold splits, shuffle=True, random_state=20261007, within
  development only. Every participant is validated once. Aggregate participant
  scores across all folds, not an unweighted mean of unequal-sized fold means.
- Assignment proposal: Rank eligible non-S001/S002 participants by ascending
  SHA256('neurosignal-primary-20261007:' + participant ID); reserve ceil(0.2*N).
  Record exact IDs and timestamps. Hash ordering uses no signal/class scores.
- Rationale: Simple baseline, regularized linear model, bounded feature count,
  explicit group weighting and no tuning. Balanced class weights use training
  labels only. S001/S002 remain development by user instruction.
- Alternatives: pooled scores, uniform training class weights, other C values,
  stratified grouped CV or leave-one-participant-out. All could change results;
  the fixed choices are not claimed optimal. Five folds trade compute against
  training-set size; participant SD is descriptive, not a confidence interval.
- Evidence: https://scikit-learn.org/stable/modules/cross_validation.html and
  https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html
- Code/config/tests: `ml.py`, `experiments.py`, `test_ml.py`,
  `test_experiments.py`. Tests explicitly reject metadata column names, overlap,
  duplicate content/identity, crossed participants and reserved-cohort CV access.
- Change policy: Frozen primary settings cannot be overwritten. If outcome-informed
  changes are later requested they require a separately labelled exploratory run.

## SD-006 — Cohort feasibility confirmed before formal execution

- Date/stage: 2026-10-08, resumed implementation, before real EEG model outcomes.
- Status: PROVISIONAL Level B defaults SD-002/004/005 ready for formal freeze;
  approved SD-001 holdout policy is unchanged. Earlier entries describe their
  historical state, not the current implementation status.
- Evidence: completed audit `c3b37e01de104436a996822b4be16c92.json` inspected all
  90 prespecified S001–S030 files. All hashes were independently rechecked on
  resumption. No missing recordings, unexpected codes or review findings.
- Observed: 64 signal channels, same original label order, 160 Hz and uV for all
  90. Sample counts 19680/19840/20000 correspond to 123/124/125 seconds. Every
  task annotation lasts 4.1 seconds. There are 683 T1, 667 T2 and 1350 T0 events.
  All 30 participants retain both task classes under [1,4) seconds. No participant
  exclusion or signal-quality selection is made. Reference/montage/timezone and
  unprefixed source channel types remain unknown.
- Choice: freeze all 30 eligible participants, with 24 development and six final
  participants (20%). Seeded hash ordering yields final S004, S008, S009, S010,
  S016, S024. S001/S002 remain development. No model score informed this choice.
- Rationale/alternatives/tradeoffs: SD-001/002/005 still apply. A convenience cohort
  and six final participants provide limited generalization evidence; expanding
  the study requires a new prespecified protocol, not replacing this result.
- Implementation: `PrimaryCase.prepare` rechecks source hashes, metadata, candidate
  channels and class feasibility before an exclusive protocol publication. Source
  code hashes and Python/NumPy/SciPy/MNE/scikit-learn versions are frozen too.
  UI exploration rejects reserved participant IDs and reserved content hashes,
  including generic duplicate imports. Local owner access remains possible; this
  is an experiment safeguard, not access control against the workspace owner.
- Verification: complete 248-test suite passed before freeze (32.33 s), including
  a synthetic 90-file lifecycle and source-to-prediction replay. Synthetic scores
  are not EEG findings. The formal freeze and actual results will be recorded in
  the Evaluation Specification and research report after execution.

## SD-007 — Preserve the completed primary result

- Date/stage: 2026-10-08, after formal execution; this records outcomes, not a new
  method choice. Status: APPROVED holdout discipline applied; provisional numeric
  defaults remain available for user critique in a future, separate study.
- Assignment/method freeze: 2026-10-08T22:28:55.289981+00:00, protocol digest
  `29f85032bace94462f1d7e15dd37c5fae9bd4b56d1f98f63f86d1d01518421c9`.
- Development began 22:29:08.186794 UTC; final access began 22:29:46.192354 UTC.
  Primary participant-mean balanced accuracy: development LR 0.529023, final
  LR 0.587086, prior baseline 0.5 in both. No training warnings. No post-outcome
  changes to preprocessing, features, model, metric or participant membership.
- Reproduction rebuilt source-derived features and refit/rechecked CV/final
  predictions under the same frozen configuration. It is explicitly verification,
  not a second tuned primary evaluation. Both source/managed hashes remain intact.
- Interpretation: modest classification of instructed conditions in this bounded
  cohort. Six final participants, cues, artifacts and unknown reference prevent
  stronger physiological/population conclusions. Alternatives now require a new
  labelled experiment; retain the original result even if future methods improve.
- Evidence and review: `research-report.md`, `evidence/case-study-summary.json`,
  `final-decision-review.md`, and local immutable primary artifacts.
