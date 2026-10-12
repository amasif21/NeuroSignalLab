# Portfolio and resume evidence

Verified 2026-10-08. These are repository/workspace measurements, not estimates of
clinical utility, production scale or population performance. Exact machine-readable
results and artifact hashes are in [case-study-summary.json](evidence/case-study-summary.json).
Full methods and cautions are in the [research report](research-report.md).

## Measured claims

| Claim/metric | Verified value | Evidence and limits |
| --- | --- | --- |
| Automated suite | 249 passed, 0 warnings, 0 skips; 27.90 s | Complete pytest invocation on this machine; includes synthetic numerical, architecture, API, storage and real-server tests. Runtime is one observation, not a speed guarantee |
| Dependency health | No broken requirements | `python -m pip check` after editable install. Does not establish security/vulnerability freedom |
| Python source modules | 22 package .py files, including package initializers | Counted under src/neurosignal_lab; size is not a quality score |
| Actual data scope | 30 participants, 90 recordings, acquisition runs04/08/12 | Completed prespecified S001–S030 cohort audit; not all 109 participants |
| Source structure | 64 signal channels/file,160 Hz | Actual metadata plus reader verification; annotations excluded from channel count |
| Total source duration | 11106 s =185.1 min =3.085 h | Sum of90 recording durations, not multiplied by channels or import duplicates |
| Task samples | 1350 epochs of3 s/480 samples;1080 development,270 final | Actual all-event/sample manifests; no task exclusions;1350 rest annotations explicitly excluded |
| Feature matrix | 6 columns from3 channels ×2 bands | Log10 integrated Welch powers; time/entropy tools exist but were not primary predictors |
| Models | 2: prior baseline and standardized Logistic Regression | One fixed comparison; do not count CV fits or replay as new model types |
| Formal experiment | 1 frozen protocol,2 evaluation stages | Five-fold participant-aware development CV and one reserved final evaluation; replay is verification |
| Final cohort | 6 people,20% of 30 | Hash-ranked before modeling; S001/S002 retained for development; IDs and freeze time recorded |
| Development result | LR participant-mean BA 0.529023; participantSD 0.071618; baseline 0.5 | Aggregate24 validation-participant scores; fold scores retained |
| Final primary result | LR participant-mean BA 0.587086; participantSD 0.072724; baseline 0.5 | Six participants only; descriptive SD is not a confidence interval |
| Final secondary results | Accuracy 0.581481, pooledBA 0.583310, rightF1 0.624585, right AUC 0.594918 | All specified before outcomes; none replaces the primary metric |
| Final confusion matrix | [[63,74],[39,94]], rows/columns left,right |113/270 misclassifications; no threshold retuning after inspection |
| Formal snapshots | 2 new;4 total catalog snapshots | Historical two are retained.102 import events reference90 unique managed recordings; do not inflate unique data count |
| Integrity |90/90 source hashes match published entries;90/90 managed hashes match names | Verified on resumption/execution/completion; SHA agreement does not prove physiological validity |
| Leakage checks | Participant/content/sample disjointness; no overlapping source intervals; train-only fitted scaling; metadata separate; final access lock | `test_ml.py`, `test_experiments.py`, actual fold manifests. Guardrails are not an exhaustive proof against every misuse |
| Reproduction | Rebuilt all 1350 source-derived feature rows; exact sample IDs/predicted labels; probability tolerances checked in CV and final | Unchanged same-environment replay, source-to-prediction; not a claim of universal bitwise reproducibility |
| Resources | Development11.353s/160112640  RSS bytes; final 5.101s/164966400  RSS bytes | Fresh process-tree20 ms sampled peaks; interpreter overhead included, transient peaks may be missed |
| Architecture | Thin FastAPI, scientific array functions, sqlite3 metadata, managed files, local HTML/CSS/JS | Code and dependency tests; local single-user scope, not cloud/production infrastructure |
| Package/UI verification | Editable install, wheel with3 static assets, JS syntax, real-server/API tests | Earlier visual waveform/PSD smoke passed; latest results/exports visual retest blocked by browser tool environment, as disclosed in final audit |

The working implementation remains uncommitted at HEAD 780c09c. Execution artifacts
record dirty state and source text/hashes. Research data are not bundled in Git.
Attribution: Schalk 2009 EEGMMIDB v1.0.0, DOI 10.13026/C28G6P, ODC Attribution 1.0;
full dataset/platform citations are in the research report.

## A. Conservative resume-ready claims

- Built a local EEG research workbench with FastAPI, MNE, SQLite and scikit-learn,
  separating scientific processing from API and persistence layers.
- Implemented checksum-bound EEG provenance, participant-aware evaluation and
  source-to-prediction reproduction across 90 recordings from 30 participants.
- Validated signal-processing and application behavior with 249 passing automated
  tests, including synthetic signals, real EDF fixtures and server integration tests.

Use these only when you can explain the code and methodological choices yourself.
Do not imply that file/test counts establish medical usefulness.

## B. GitHub/portfolio-ready claims

- A frozen first study used six log-power features and24 development/6 reserved
  participants. Logistic Regression reached 58.71% participant-mean balanced
  accuracy versus a 50.00% prior baseline; grouped development CV was 52.90%.
- Exact source identities, original annotations, sample indices, exclusions,
  feature order, partitions, predictions, warnings, code/environment and two formal
  dataset snapshots are preserved. Source reconstruction reproduced the results.
- The browser displays bounded source waveforms, explicit window processing and
  Welch PSD, with JSON exports and stored baseline/model results. Reserved sources
  remain unavailable for exploratory signal access.
- Observed formal-run peak RSS stayed below 158 MiB on the tested 16 GB computer by
  processing selected channels one recording at a time. This is a measurement,
  not a worst-case memory guarantee.

## C. Claims not to make

- “Clinical AI,” disease diagnosis, thought reading, neural causality or real-time BCI.
- “Validated the complete 109-participant dataset.” Only 30 were structurally audited.
- “58.71% accuracy.” Name the participant-mean balanced-accuracy metric precisely;
  ordinary accuracy was 58.15%.
- “Reliable generalization to the population” or “statistically significant improvement.”
  Only six final participants were evaluated and no significance claim was established.
- “102 unique EEG recordings,” “four formal experiments,” or counting replay as a new
  primary result. Those would confuse import/snapshot history with unique data/studies.
- “Artifact-free EEG,” “known source reference,” “causal feature importance,” or
  “zero leakage proven.” Preserve the documented unknowns and limits of checks.
- “Production-ready secure multi-user platform,” exhaustive UI compatibility, full
  cohort support, arbitrary experiment editor or cross-platform bitwise reproducibility.
