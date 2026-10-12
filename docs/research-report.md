# EEGMMIDB left/right imagery: first frozen case study

Completed 2026-10-08. This is an educational research result, not a clinical system,
causal finding, continuous intention detector or deployment validation.

## Abstract and question

Can hand-engineered EEG features distinguish instructed left-fist from right-fist
imagery in participants unseen during training? A prespecified convenience cohort
of 30 EEGMMIDB participants supplied 90 recordings and 1,350 task epochs. Six
participants were reserved before model development. A fixed six-feature Logistic
Regression achieved mean participant balanced accuracy 0.587086 on those six,
compared with 0.500000 for a prior baseline. Development grouped CV achieved
0.529023. These modest results, participant variability and the small final cohort
do not establish robust population generalization. No method was tuned afterward.

The engineering motivation is an inspectable source-to-prediction chain that teaches
signal processing, leakage prevention and reproducibility without hiding weak results.

## Evidence categories

**Documented dataset expectations.** EEGMMIDB provides multi-run, cued motor tasks
with 64 EEG channels at 160 Hz. Meaning of T1/T2 depends on acquisition run; this
study uses imagery runs 04/08/12, T1 left and T2 right, with T0 rest. The protocol
includes visual cues. [PhysioNet dataset documentation](https://physionet.org/content/eegmmidb/1.0.0/)
and [MNE's acquisition-run mapping](https://mne.tools/stable/generated/mne.datasets.eegbci.load_data.html).

**Verified local observations.** The immutable audit
`workspace/artifacts/cohort-audits/c3b37e01de104436a996822b4be16c92.json` completed all
S001–S030 R04/R08/R12. Its 84 new acquisitions and six existing files were verified
against exact identity-bound entries in the published SHA256SUMS.txt. All 90 hashes
were rechecked on resumption, at protocol preparation and during execution/replay.
There were no missing/failed final acquisitions, unexpected codes or reader warnings.
An earlier sandbox-denied acquisition attempt remains a separate partial audit;
it is not counted as a completed cohort scan.

| Observed property | Value |
| --- | --- |
| Participants / recordings / acquisition-run identities | 30 / 90 / 3 |
| Signal channels | 64 each; EDF annotation channel excluded |
| Source rate and units | 160 Hz, uV; calibrated numerical arrays use V |
| Record duration / sample count | 69 × 123 s / 19680; 6 × 124 s / 19840; 15 × 125 s / 20000 |
| Total recording duration | 11106 seconds = 185.1 minutes; not multiplied by channels |
| Original annotations | 1350 T0, 683 T1, 667 T2; each task lasts 4.1 s |
| Source file bytes | 230748480 bytes, approximately 220.06 MiB |
| Original label order | Consistent across all 90; punctuation preserved |
| Source reference / montage / timestamp timezone | Not established by reader; remain unknown |
| Physiological channel types | Dataset describes EEG; unprefixed EDF labels alone do not establish type |

MNE's default EEG channel type is stored separately from source-supported metadata.
The audit checks structure and timing, not artifact absence, participant compliance
or whether the intended physiological process generated the discriminating signal.
Nothing here validates the remaining 79 dataset participants.

## Methods chosen before outcomes

The numerical defaults were recorded on 2026-10-07 in SD-004/005, before real EEG
model outcomes. Structural feasibility was confirmed in SD-006. Both the assignment
and formal methodology froze on **2026-10-08 at 22:28:55.289981 UTC**.

- All 30 prespecified participants passed structural eligibility. No participant or
  recording was removed based on signal appearance, difficulty or model scores.
- Final participants: S004, S008, S009, S010, S016, S024. Remaining 24, including
  S001/S002, are development. Hash-ranked selection uses seed
  `neurosignal-primary-20261007` and reserves ceil(0.2 × 30).
- Prediction unit: one completed known-cue task trial, using the offline recording.
  Full-recording future context is available for filtering; this is not online BCI.
- Channels: exact labels C3.., Cz.., C4... This compact central-channel choice
  limits dimensionality; it is not claimed optimal or established by outcome search.
- Reference remains as recorded and unknown. No primary common-average operation,
  notch, resampling, baseline subtraction or amplitude-based artifact rejection.
- Per-recording 8–30 Hz Butterworth band-pass, order-four prototype, SOS forward and
  backward, explicit odd padding. Double-pass attenuation and recording-edge effects
  remain limitations. Filtering never spans different participants/recordings.
- Epoch interval [cue+1, cue+4) seconds: 480 source-grid samples. Rest events receive
  explicit exclusion entries. Short, off-grid or out-of-recording epochs would be
  excluded with reasons; none of the 1,350 tasks failed those rules here.
- Welch PSD uses periodic Hann windows, 160-sample segments, 80 overlap, constant
  detrending, mean averaging, density in V²/Hz, nfft=160 (1-Hz bin spacing).
- Six features: channel-major log10 integrated power relative to 1 V², bands [8,12]
  and [13,30] Hz. Integration is trapezoidal with interpolated endpoints; floor
  1e-24 V² is numerical protection. Bands are conventions, not universal boundaries.

These are transparent defaults, not uniquely correct methods. The general use of
band-limited EEG for motor-imagery examples is illustrated in
[MNE's example](https://mne.tools/stable/auto_examples/decoding/decoding_csp_eeg.html),
but that example uses a different model/protocol and does not validate this study's
choices or results. No CSP was implemented here. Exact numerical operation details
follow [SciPy Welch](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html)
and the package versions frozen in the evidence summary.

## Evaluation, models and leakage prevention

Development contains 1080 epochs (546 left, 534 right); final contains 270 (137
left, 133 right). Each participant contributes 45 epochs. Five shuffled GroupKFold
splits (seed 20261007) keep whole participants together; every development participant
is validated exactly once. Exact participant and sample lists are stored per fold.

The prior DummyClassifier and Logistic Regression share every partition. The latter
uses StandardScaler inside an sklearn Pipeline, L2 regularization, C=1, lbfgs,
max_iter=1000, tol=1e-6, balanced class weights and seed 20261007. Scaler statistics
and class weights come from training samples only. There is no hyperparameter search.
The final models fit all development data once, then evaluate the reserved cohort.
The [GroupKFold contract](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html)
provides nonoverlapping groups; application checks additionally reject crossed
participants, duplicate content/sample IDs, time overlaps and metadata feature names.

The primary metric is the arithmetic mean of each evaluated participant's balanced
accuracy: (left recall + right recall)/2. Participant weighting differs from pooling
all epochs. Reported SD is descriptive between-participant sample SD, not a confidence
interval. Secondary metrics were specified in advance. Positive class is right.

Final waveforms could not inform development through the explorer: both participant
and content hashes are blocked. Structural metadata inspection was permitted. This
is an application safeguard, not a lock on the owner's filesystem. An exclusive
final-access marker records the first attempt and prevents repeated primary testing.

## Actual results

Development started 22:29:08.186794 UTC; first final access was
22:29:46.192354 UTC; final result completed 22:29:48.458771 UTC on 2026-10-08.
Both stages reported zero model warnings. No method changed after either result.

| Evaluation | Prior baseline | Logistic Regression |
| --- | ---: | ---: |
| Development participant-mean balanced accuracy | 0.500000 | 0.529023 |
| Development participant SD | 0.000000 | 0.071618 |
| Final participant-mean balanced accuracy (primary) | 0.500000 | 0.587086 |
| Final participant SD | 0.000000 | 0.072724 |
| Final pooled balanced accuracy | 0.500000 | 0.583310 |
| Final accuracy | 0.507407 | 0.581481 |
| Final right precision | 0.000000 | 0.559524 |
| Final right recall | 0.000000 | 0.706767 |
| Final right F1 | 0.000000 | 0.624585 |
| Final right ROC-AUC | 0.500000 | 0.594918 |

Undefined baseline right precision/F1 use the registered zero convention because
the prior baseline predicts only left. This is not a model failure hidden by omission.

LR development fold primary scores: 0.562851, 0.530595, 0.514756, 0.543561,
0.484437. Aggregate primary CV uses all 24 participant scores, not the unweighted
mean of folds with unequal participant counts.

| Reserved participant | LR balanced accuracy | Prior baseline |
| --- | ---: | ---: |
| S004 | 0.686759 | 0.500000 |
| S008 | 0.616601 | 0.500000 |
| S009 | 0.562500 | 0.500000 |
| S010 | 0.633929 | 0.500000 |
| S016 | 0.485178 | 0.500000 |
| S024 | 0.537549 | 0.500000 |

Confusion matrices (rows true left/right, columns predicted left/right): LR
`[[63,74],[39,94]]`; baseline `[[137,0],[133,0]]`.

## Error analysis and explanation

LR misclassified 113 of 270 final trials: 74 true-left and 39 true-right errors.
It predicted right on 168 trials, although only 133 were right. S016 fell below
the baseline primary score. These observations describe the frozen result; they
were not used to change thresholds, participants, features or filtering. No
post-outcome test-waveform exploration was performed to tune the model.

Final standardized coefficients (positive increases modeled right-class log odds,
holding other features fixed): C3 alpha -0.829960, C3 beta -0.805258, Cz alpha
0.577527, Cz beta -0.376867, C4 alpha 0.499845, C4 beta 0.991044. Stored training
means/scales make their units interpretable: one training-standard-deviation change
in a log-power feature. Correlated features and regularization affect coefficients;
they are not causal effects, electrode-localized brain sources or proof of a neural
mechanism. No SHAP or permutation-based post-hoc feature selection was used.

## Reproducibility and resources

Protocol digest: `29f85032bace94462f1d7e15dd37c5fae9bd4b56d1f98f63f86d1d01518421c9`.
Development snapshot: `0b0b502033fe4696bb87623bf11824c2`;
final snapshot: `85b0111d30ac458b92465d5f0ee280c0`.

Source bytes → source hash/import → original annotation/index → processed recording
history → sample interval/ID → ordered feature row → fold IDs/model settings →
prediction/probability → participant/pooled metrics are retained. All events remain
in a ledger, including 1,350 rest exclusions. No task trial was excluded.

Recorded environment: Python 3.11.1, MNE 1.13.2, NumPy 2.4.6, SciPy 1.17.1,
scikit-learn 1.9.1, Git HEAD 780c09c with dirty state and source text/hash snapshots.
The full EDF reconstruction reproduced sample IDs exactly and features within
rtol=1e-10/atol=1e-12. Refitted CV/final predictions matched exactly; probabilities
matched rtol=1e-9/atol=1e-12. This is same-environment evidence, not universal
bitwise reproducibility. `case-study reproduce` implements the check.
An exact-byte `source-checkpoint.zip` archive also preserves execution files and
line endings; its members were verified against the run's source hashes. This
avoids relying on newline-normalized JSON text when restoring the strict code guard.

| Fresh CLI stage | Wall seconds | Sampled peak process-tree RSS bytes |
| --- | ---: | ---: |
| Prepare/recheck/freeze | 5.407 | 148541440 |
| Development including imports/features/CV | 11.353 | 160112640 |
| Final including imports/features/fit/evaluation | 5.101 | 164966400 |
| Source reconstruction plus CV/final replay | 8.218 | 156696576 |

RSS was sampled every 20 ms with psutil, includes interpreter/import overhead and
can miss short peaks. These are one observed run per stage, not performance guarantees
or a benchmark against other software. Processing selects three channels from one
recording at a time; it never loads the cohort's raw arrays together. Observed peaks
were under 158 MiB on this machine, comfortably below its 16 GB RAM. The generic
decoder/display budgets still matter for other inputs and concurrent requests.

## Limitations and future work

First-30 convenience selection, six final participants, unknown reference, no
artifact rejection, cued conditions, potential muscle/eye/equipment confounds,
offline future-context filtering, few features and no independent dataset all limit
interpretation. Participant-aware evaluation prevents direct subject overlap; it
does not establish cause or remove all confounding. The final score exceeding CV
is not evidence that the method improves on new participants generally. No formal
significance test or population confidence interval was prespecified or claimed.

Future work requires a new prespecified study: broader cohort validation, independent
replication, justified reference/artifact alternatives or additional features/models.
Do not replace the original primary result with a better post-hoc experiment. The
current app intentionally has one frozen case rather than an unrestricted search tool.

## Attribution and evidence

Schalk, G. (2009). EEG Motor Movement/Imagery Dataset v1.0.0. PhysioNet.
DOI [10.13026/C28G6P](https://doi.org/10.13026/C28G6P). Open Data Commons Attribution
License v1.0. Original publication: Schalk et al. (2004), *BCI2000: A General-Purpose
Brain-Computer Interface (BCI) System*, IEEE TBME 51(6):1034–1043. PhysioNet platform
citation currently requested by its dataset page: Pollard et al. (2026), *PhysioNet
as a global platform for biomedical research*, Nature Health,
[10.1038/s44360-026-00096-z](https://doi.org/10.1038/s44360-026-00096-z).

Raw files, manifest and acquisition history remain ignored, outside Git. The compact
[evidence summary](evidence/case-study-summary.json) contains exact metrics, method,
hashes and measurements; full predictions and source snapshots remain in the local
workspace. Synthetic tests validate software behavior and are not research outcomes.
