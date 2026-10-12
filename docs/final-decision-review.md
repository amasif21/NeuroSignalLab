# Decisions for the architect to review

Review date: 2026-10-08. Read this beside the scientific register, frozen Evaluation
Specification and actual research report. The user approved the question and holdout
policy. Numerical defaults selected under Level B authority remain **provisional for
the user's review**, even though they are frozen for this completed primary result.
Frozen does not mean scientifically optimal. There are no superseded numerical
choices and no outcome-driven replacements in this study.

All scientific choices below were made before real EEG model outcomes; SD-004/005
were documented on October 7, feasibility confirmed October 8, and everything froze
at 22:28:55.289981 UTC before development began. Result interpretation and this review
were written afterward. No choices were selected by trying alternatives and taking
the highest score. The user can challenge every provisional choice.

## Question, identity and samples

| Decision and status | Why/evidence | Alternatives, tradeoffs and result sensitivity | Implementation, tests and how to change |
| --- | --- | --- | --- |
| Left/right instructed imagery in unseen participants; approved framing | Preserves the user's research question; actual candidate annotations support labels | Within-participant or movement-execution claims answer different questions; changing them is Level C | `datasets/eegmmidb.py`, `samples.py`, protocol; mapping/sample tests. Obtain approval and create a new protocol for a different question |
| S001–S030, all three runs; provisional bounded cohort | 90 actual files passed pre-model checks, reducing scope from full-cohort acquisition | Random cohort or all participants may improve coverage, at more cost. First IDs are a convenience sample and can bias generalization | `scripts/audit_cohort.py`, SD-002/006, downloader tests. Audit a new prespecified selection before outcomes; do not replace this cohort based on scores |
| Runs 04/08/12 only, T1 left/T2 right/T0 rest; approved protocol context | Dataset run mapping plus original annotations in all 90 files | Other runs give T1/T2 different meanings. Global mapping would corrupt targets | Dataset mapper, ingestion/sample tests. Meaning changes require source evidence and approval |
| One completed known-cue trial; provisional implementation of approved task | Original event timings support one explicit sample per task | Sliding windows or online decisions alter dependence, available information and potentially the claim | `EpochConfig`, `construct_samples`, sample tests. Consequential prediction-unit changes require Level C review |
| [1,4) s after cue; provisional | Fits every observed 4.1-s task and avoids immediate onset | Earlier/later/longer windows alter signal/cue content and frequency estimates; delay does not remove cue confounding | `samples.py`, half-open boundary tests. New epoch config in a separately labelled study; recheck all time bounds |
| No participant/recording exclusion; provisional eligibility policy | All 30 meet registered structure, identity, channel and timing criteria | Structural exclusions may be necessary in broader data; score-based exclusions are prohibited | Audit/prepare checks, all-event ledger. Record exceptions and seek review when assumptions fail |
| Explicit rest exclusion and rejection ledger; provisional | Rest is outside this binary target. No task rejection occurred | Including rest changes the target; clipping short epochs changes information available | `samples.py`, exclusion tests. Rest-target changes require approval; never silently drop events |
| No amplitude-based artifact rejection; provisional | Avoids an unvalidated or outcome-selected threshold | Artifacts may drive predictions. Expert review/ICA/thresholds could help but require independent justification | Processing config and protocol; ledger tests. Design any quality rule before a new study, never by final scores |

## Signal and feature choices

| Decision and status | Why/evidence | Alternatives, tradeoffs and result sensitivity | Implementation, tests and how to change |
| --- | --- | --- | --- |
| C3../Cz../C4.. only; provisional | Small central-channel representation, present in every audited recording | More channels may add information or artifacts/dimensions; channel selection affects accuracy and interpretation | `experiments.CHANNELS`, feature-order tests. Preserve labels/order and compare only in a new study |
| As-recorded unknown reference; provisional | Source inspection does not establish reference; do not invent one | Common average or bipolar derivations change all channel signals and the feature meaning | `ProcessingConfig.reference`; reference tests. New explicit reference scope plus source/protocol record |
| 8–30 Hz order-4 Butterworth SOS forward/backward; provisional | Compact band-limited feature workflow; independent tones test pass/stop behavior | FIR/causal/unfiltered alternatives differ in phase, edges and attenuation. Double-pass filtering uses future data | `processing.py`, filter tests. Change config/new protocol; do not present current method as online |
| No primary notch; provisional | Primary passband ends below common 50/60 Hz mains frequencies | Notch may suppress specific interference but is not proof of clean data; API exploration supports explicit notch/Q | `ProcessingConfig.notch_hz`, notch tests. Justify interference/parameters before a new study |
| No primary resampling; provisional | 160 Hz supports the selected frequency band without another transformation | Lower rate saves computation but changes timing/resolution; upsampling adds no acquired information | `ProcessingConfig.target_hz`, antialias/timing tests. Explicitly remap timing if used in a new protocol |
| Training-only StandardScaler; approved leakage principle, provisional numeric choice | Features have different distributions; training statistics avoid leakage | No scaling or robust scaling can change regularized LR; never fit on all participants | `ml.fit_partition` Pipeline; held-out-shift/scaler tests. Replace inside training pipeline only |
| Welch 160/80, periodic Hann, constant detrend, mean; provisional | Explicit one-second segments with 50% overlap and 1-Hz bins | Longer segments increase frequency resolution but give fewer averages; median/window alternatives affect PSD | `WelchConfig`, tone/power/entropy tests. New configuration recorded with frequency grid |
| Bands [8,12], [13,30] Hz; provisional conventions | Two simple rhythm-related summaries; boundaries fully specified | Subject-specific or other bands may matter. There is a 12–13 Hz gap and filter-edge attenuation | `FeatureConfig`, band endpoint tests. Never relabel conventions as universal biological facts |
| Six channel-major log10 powers, floor 1e-24 V²; provisional | Small interpretable representation; log compresses power scale | Relative powers/time features/larger sets may change transfer and overfitting; floor is numerical, not physiological | `features.py`, known-power/order tests. Keep units and feature names explicit in a separate experiment |
| Exploratory time statistics/peak/entropy; provisional tools | Useful educational summaries, independently tested | Entropy depends on grid/range; peak is a bin maximum; neither establishes a cognitive state | `features.py`, `spectral.py`; synthetic tests. Not used as primary predictors |

## Models, evaluation and interpretation

| Decision and status | Why/evidence | Alternatives, tradeoffs and result sensitivity | Implementation, tests and how to change |
| --- | --- | --- | --- |
| Prior DummyClassifier baseline; provisional | Shows what class frequencies alone achieve on identical partitions | Stratified/random baseline answers a different trivial comparison; accuracy can favor majority class | `ml.py`, baseline/partition tests. Retain same partitions for any comparison |
| Logistic Regression only; approved initial candidate | Simple regularized classical model with inspectable coefficients | SVM/forest/nonlinear features may perform differently; no model zoo or deep learning needed | `fit_partition`, end-to-end tests. Additional models need a reason/new prespecified comparison |
| C=1, L2, lbfgs, tol=1e-6, 1000 iterations; provisional | Fixed ordinary settings, adequate convergence in observed run | Regularization strength changes bias/variance; tuning would require participant-aware development-only nesting | Method/protocol and `ml.py`; warnings retained/tested. No tuning against reserved participants |
| Balanced training class weights; provisional | Makes weighting explicit despite small observed imbalance | Uniform weights change objective; pooled imbalance does not describe each participant | LR configuration; train-only pipeline tests. Learn weights from each training partition only |
| 20% final holdout; user approved after feasibility | Six of 30 eligible, S001/S002 development, hash ordering independent of scores | Fewer final people increases uncertainty; all-group CV without holdout was the rejected policy alternative | `participant_assignment`, assignment/disjoint tests. Holdout philosophy or participant movement requires approval |
| Five shuffled GroupKFold development folds; provisional within approved grouping | Each participant validates once; manageable training/validation balance | Leave-one-out or stratified grouped folds may alter variability and compute; random epoch splits invalidate intended claim | `development_cv`, leakage tests. Keep group boundaries in every inner/outer split |
| Participant-mean balanced accuracy primary; provisional and frozen pre-outcome | Equal class recall within each person, equal weighting across people | Pooled accuracy weights examples; other primary metrics could change conclusions | `classification_metrics`, stored per-participant scores. Changing primary after outcomes is Level C/new experiment |
| Pooled BA, accuracy, right P/R/F1/AUC, confusion matrix secondary; provisional | Show error asymmetry rather than hiding behind one score | Many metrics allow cherry-picking; fixed positive class/zero convention prevent ambiguity | `classification_metrics`, known labels/predictions tests. Report all predeclared measures |
| Participant SD, no claimed population CI; provisional | Six final people are too few for precise broad claims without further assumptions | Bootstrap/group-level inference requires a defensible prespecified design | Stored participant scores/report. Do not compute IID-epoch confidence intervals |
| Coefficients per training SD; provisional explanation | Pipeline records feature order and scaling, allowing signed conditional association | Permutation importance also measures association and depends on correlations; SHAP adds complexity | `fit_partition` explanation, training-scaler tests. Neither approach proves causal brain mechanisms |

## Engineering decisions

| Choice/status | Rationale, alternatives and tradeoffs | Code/tests, reversibility |
| --- | --- | --- |
| Approved modular monolith: FastAPI → service → scientific core | Simple local app; avoids framework-coupled science and distributed complexity | AST architecture tests plus real API/scientific tests. Move modules only for demonstrated needs |
| Retain sqlite3 catalog and managed files | Existing atomic schema, immutable provenance and snapshots work; large arrays do not belong in SQL | Existing storage/transaction/failure tests preserved. No ORM or migration framework introduced |
| Single primary-case orchestrator and exclusive JSON/NPY artifacts | Transparent one-study execution instead of generic workflows; limits arbitrary experiment management | `experiments.py`, synthetic 90-file lifecycle, real replay. Design separate history schema only when needed |
| Code/environment freeze plus source snapshots | HEAD alone misses uncommitted changes; exact source is saved | `protocol`, `environment`, tamper test. Conservative hashes also block harmless refactors; use archived code for replay |
| Final-access marker before reading signals | A failed attempt must not silently reset test-set status | Lifecycle retry rejection. Review recovery explicitly; no automated marker deletion |
| Bounded display and numerical reads | 16-channel/30-s/250000-value input and 2000-point output bounds; actual RSS measured | Waveform budget/impulse tests and measured stages. Limits can be revised after measurement |
| Same-origin analysis JSON; loopback and host checks | Prevent cross-origin browser calls without introducing accounts | Origin/request-size/hostname/server-error tests. Reassess before persistent HTTP writes |
| Vanilla local UI with stored-result exports | No network assets, fake metrics or frontend framework | Static/API/server checks; browser raw/PSD flow inspected in earlier session. Final browser retest limitation is in audit |
| Exact dependency snapshot, no cross-platform lock claim | Reproduces tested Windows/Python versions without new tooling | Install/pip check/numerical environment guards. Other platforms require validation |

## How to challenge the work responsibly

Start with whether the target is the instructed condition you actually want to
study, and whether offline cue-aware prediction matches your intended claim.
Then ask whether the small convenience cohort, unknown reference and artifact
policy permit that claim. Only afterward discuss filters or models. A better score
does not repair an invalid evaluation question.

Do not edit/delete the completed primary protocol/results to try an alternative.
Preserve this result, propose a separate exploratory or future confirmatory study,
classify consequential changes as Level C, and obtain approval. Use fresh participants
or a newly justified evaluation design for genuinely independent confirmation.
