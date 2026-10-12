# Understanding and presenting NeuroSignal Lab

You are the architect and researcher, not just the person who can run a command.
Before presenting a claim, trace it to code, a test, or an actual artifact. Be able
to explain why the final score is modest and why preserving it is a strength of
the methodology. Synthetic tests prove specific software behavior, not EEG accuracy.

Each row gives an approachable explanation, the technical detail that matters here,
and a question with the ingredients of a strong answer.

## EEG and file identity

| Concept | Explanation and project use | Interview question → strong answer |
| --- | --- | --- |
| EEG | Scalp electrodes measure voltage differences, largely reflecting summed neural electrical activity plus non-neural artifacts. It is not direct access to thoughts. Dataset/core metadata preserve units and unknown reference | “What does your model detect?” → Instructed left/right condition in cued recordings; neural versus cue/artifact causes are not established |
| Channels/electrodes | An electrode is a physical contact; a channel is a recorded voltage signal defined relative to some reference/derivation. 64 signal channels are separate from an EDF annotation stream | “Why isn't the annotation channel a 65th EEG channel?” → It encodes event text/timing rather than voltage samples; `ingestion/edf.py` excludes it |
| Reference | Voltages are differences; changing the reference changes channel values. This reader leaves source reference unknown. Optional common average subtracts the supplied channels' instantaneous mean | “Why not silently average-reference?” → That is a scientific transformation with a channel-set dependency; `processing.py` requires an explicit choice |
| Sampling frequency | 160 Hz means 160 samples per second, with 6.25 ms spacing. N/fs is duration; last sample timestamp is (N−1)/fs | “Why is 20000 samples 125 s?” → Duration counts sample intervals, whereas the last timestamp is 124.99375 s; metadata and half-open intervals distinguish these |
| EDF/EDF+ | A binary container stores signal labels, calibration, per-channel rates and data records; EDF+ adds timestamped annotations. File readability is not proof of scientific validity | “Why inspect headers as well as use MNE?” → Preserve source facts and explicitly reject unsupported/ambiguous cases before accepting reader defaults |
| Calibration/units | Stored integers map through digital/physical endpoints into physical values, then volts. Valid negative gain reverses physical endpoints | “Can a reversed physical range be valid?” → Yes; denominator comes from digital endpoints and signed physical slope must be retained; independent fixture verifies actual values |
| MNE | An established EEG library reads calibrated signals and annotations. Its inferred/default channel types are not automatically source evidence | “What do you delegate to MNE?” → EDF numerical reading; project code separately validates bounded structure/provenance, preserves warnings and dataset context |
| Annotations/events | Text with onset/duration marks protocol events. T1 is not a global label; run identity controls interpretation | “Could T1 mean another task?” → Yes; only runs04/08/12 map it to left-fist imagery here; `datasets/eegmmidb.py` and mapping tests enforce that |
| Checksums | SHA-256 is a fingerprint of bytes, independent of filename. An exact published manifest entry binds those bytes to participant/run identity | “Does a matching checksum prove scientific correctness?” → No; it proves agreement with expected bytes, subject to trusted manifest provenance; structural/scientific checks remain necessary |
| Provenance | A record of where data came from and what happened to it: URL/version, filename, hash, warnings, import time, software and transformations | “Can you trace a prediction back?” → Prediction sample ID → row manifest → annotation/index/interval → recording/import → checksum/source URL |
| Dataset versions | An application snapshot freezes a selection of import IDs and hashes. It is different from upstream EEGMMIDB v1.0.0 | “Why 102 imports but 90 files?” → Import history preserves events; content-addressed storage deduplicates identical bytes. Four snapshots include two historical and two formal |

## Signal processing and features

| Concept | Explanation and project use | Interview question → strong answer |
| --- | --- | --- |
| Epoch | A finite interval cut relative to an event. Here [1,4) s after cue gives 480 samples and one prediction per completed task | “Why half-open boundaries?” → An exact start-inclusive/stop-exclusive convention prevents off-by-one ambiguity; sample IDs and tests preserve source indices |
| Filtering | A filter changes the contribution of frequencies. Butterworth band-pass retains a range; SOS is a numerically stable representation | “Why is zero phase not real time?” → Forward/backward filtering uses future samples; this study explicitly permits offline whole-recording context |
| Filter edges | Filters need context/padding and can distort boundaries. Full-recording filtering differs from filtering each display window | “Can the explorer reproduce primary features directly?” → Its window edge context differs; the frozen CLI uses entire recordings before epoch extraction |
| Notch | A narrow rejection around a selected frequency can reduce interference, with bandwidth controlled by Q | “Why no primary notch?” → The primary band ends at 30 Hz; adding operations without evidence is unnecessary. It is optional exploration, not automatic cleaning |
| Resampling | Scientific rate conversion needs filtering to avoid aliasing, then a new sample grid. `resample_poly` supplies an antialias filter | “Is taking every fourth sample enough?” → Not generally; energy above the new Nyquist aliases. Tests use tones and duration/sample counts |
| Display reduction | Min/max bins keep selected original points so browser plots are small. Those times are not uniformly spaced | “Can you run Welch on plotted points?” → No; analysis reads the original uniformly sampled values, never the display envelope |
| Nyquist | A sampled signal cannot uniquely represent arbitrary frequencies above half its sampling rate; aliasing can make them look lower | “What is Nyquist at 160 Hz?” → 80 Hz; requested filters/bands must respect the available rate/grid |
| Fourier transform | Represents a signal using frequency components. For finite sampled data, the discrete Fourier transform computes coefficients on a grid | “Does a peak prove a brain rhythm?” → No; frequency content can arise from neural activity, artifacts or equipment and depends on window/context |
| FFT | An efficient algorithm for the DFT, not a distinct physical measurement or a PSD by itself | “Where is FFT in this project?” → Used inside established spectral algorithms; no independent educational FFT viewer is implemented |
| PSD | Power spectral density describes power per unit frequency, here V²/Hz. Integrating a band yields V² | “Why can't you add PSD values without considering bin width?” → Density must be integrated over frequency; `spectral.band_power` uses explicit trapezoidal integration |
| Welch | Split into overlapping segments, window/detrend each, compute periodograms and average. It trades resolution against estimator variability | “Why 160 samples?” → One-second windows at 160 Hz yield1Hz bin spacing; 50% overlap and periodic Hann were registered defaults, not tuned optima |
| Band power | Integrate density between explicit endpoints. Relative power divides by power in an explicit denominator range | “Are alpha boundaries universal?” → No; [8,12] is a declared convention. Reference/filter/grid and denominator choices affect numbers |
| Spectral entropy | Normalize nonnegative PSD bins into probabilities, compute −sum(p log p)/log(number of bins). Zero total power is undefined | “Does higher entropy mean a healthier brain?” → No such claim; it measures spread over the chosen grid/range and is exploratory here |
| Feature engineering | Convert an epoch into a small ordered numeric vector. Six log powers retain channel/band identity while metadata stays separate | “Why use logs?” → Compress multiplicative power variation; floor avoids log0. It changes feature geometry and must be recorded, not optimized on final outcomes |
| Time statistics | Mean/RMS/std/peak-to-peak use volts; variance uses V². Population std uses ddof0 | “How do you test them?” → Controlled arrays with hand-calculated values, not tests that repeat the implementation formula without independent expectations |

## Learning and evaluation

| Concept | Explanation and project use | Interview question → strong answer |
| --- | --- | --- |
| Train/validation/test | Training fits parameters, validation informs development, final test estimates a frozen method on unseen participants | “What must remain untouched?” → Final participants' signals/results cannot guide preprocessing/features/hyperparameters/metrics; only structural eligibility inspection occurred before assignment |
| Cross-validation | Repeated training/validation partitions estimate development performance. Five grouped folds validate each development participant once | “Why isn't CV your final score?” → The approved design reserves an independent final cohort; scores answer different stages and are not interchangeable |
| Participant/group splitting | All epochs and runs from a person stay together at every evaluation boundary | “Why not shuffle 1350 epochs?” → That can let the model exploit participant signatures seen in training, invalidating unseen-person generalization |
| Leakage | Information unavailable in the intended prediction scenario influences fitting or model choices | “Is disjoint IDs enough?” → No; check duplicate bytes, overlapping windows, target/metadata predictors, learned transforms and final-set tuning too |
| Preprocessing leakage | A fitted transformation can absorb validation/test information before the model sees it | “Where is scaling fitted?” → Inside each training Pipeline; final scaling fits only 1080 development epochs. Fixed per-recording filtering does not learn cohort statistics but uses future temporal context |
| Target leakage | Labels or information derived from them enter predictors. Metadata stays in manifests, not X | “Does a feature-name whitelist guarantee safety?” → No; it is a guardrail. The construction path must show that X comes only from signal arrays |
| Duplicate leakage | Re-importing the same recording can create different import IDs but identical content/samples | “How do you detect it?” → Content hashes, stable sample IDs and source intervals; validation rejects conflicting identities and overlaps |
| Baseline | A deliberately simple predictor establishes what trivial information achieves | “Why baseline BA=.5?” → It predicts one class from training priors; with both classes present, recalls are1 and0, averaging to.5 |
| Logistic Regression | A regularized linear combination of features becomes a probability through the logistic function. Despite its name it is a classifier here | “What does a coefficient mean?” → Conditional change in modeled log odds per training-SD feature change; not a causal brain effect |
| Class imbalance | Unequal label frequencies can influence fitting and metrics. Balanced training weights inversely weight class frequencies | “Did you rebalance using test labels?” → No; weights are estimated from training labels only; final class counts are descriptive outcomes |
| Balanced accuracy | Mean recall across classes. Primary score then averages that quantity across participants | “Is58.71% ordinary accuracy?” → No; pooled ordinary accuracy is58.15%, pooledBA58.33%, participant-meanBA58.71%; specify the metric precisely |
| Confusion matrix | Counts true-versus-predicted classes. LR final matrix is rows left/right, columns left/right: [[63,74],[39,94]] | “What error asymmetry do you see?” → More left trials called right; this describes errors but does not justify retuning the frozen threshold |
| Overfitting | Fitting idiosyncrasies rather than patterns that transfer. Small feature sets and regularization help but do not prove generalization | “Why isn't the final score decisive?” → Only six participants, convenience selection, artifacts/cues and one dataset; report uncertainty/limitations |
| sklearn Pipeline | Binds learned scaling and estimator so fit/predict use consistent training-only state | “What would break this?” → Calling fit_transform on the whole cohort before splitting, even with participant-disjoint model fits |
| Coefficients/explainability | Stored names, training mean/scale, signed coefficients and intercept make the fitted linear rule inspectable | “Does C4 beta importance localize a motor source?” → No; reference, volume conduction, correlations and artifacts prevent that inference |
| Final-test discipline | A final-access marker and immutable protocol prevent repeated primary tuning. A weak score is preserved | “What if I improve features after seeing58.71%?” → Label a new post-hoc/exploratory study; it cannot replace the original prespecified result |

## Software and research practice

| Concept | Explanation and project use | Interview question → strong answer |
| --- | --- | --- |
| FastAPI | Validates/translates HTTP and serves local assets. Scientific operations live outside request handlers | “Why not put MNE in a route?” → It would couple numerical contracts/tests to HTTP and mix scientific policy with transport errors |
| SQLite | Embedded transactional metadata storage using standard sqlite3, with parameterized queries and foreign keys | “Why not put EEG arrays in SQL?” → Arrays are large artifacts; filesystem files plus hashes and catalog references are simpler here |
| Modular architecture | Modules have clear responsibilities and controlled dependency direction | “How is it enforced?” → AST tests reject scientific imports of web/persistence/service layers; integration tests check actual behavior. Dynamic imports remain a guardrail limitation |
| Configuration | Operational settings differ from scientific method choices. Ports/budgets are startup settings; formal methodology is frozen | “Does changing an environment variable retune the study?” → No; primary numerical config/code/environment are independently checked |
| Automated testing | Synthetic fixtures establish known numerical truths; real files test format/provenance integration; real server tests cover startup/errors | “What is not proven by 249 passing tests?” → Population generalization, clinical usefulness, malicious-parser isolation, all-platform portability or absence of every bug |
| Experiment tracking | Record method, data selection, splits, features, predictions, warnings, environment and source implementation | “Why save dirty Git state and code text?” → HEAD 780c09c predates this implementation; commit hash alone cannot reproduce uncommitted execution code |
| Reproducibility | Reconstruct samples/features and refit models under the frozen environment, checking exact IDs/labels and numerical tolerances | “Is reproducibility bit-for-bit everywhere?” → No; tested same-environment tolerances are documented. Cross-platform/library changes require fresh verification |
| Failure handling | Expected invalid input returns safe errors; unexpected programming defects remain diagnosable locally | “Who logs an exception?” → App logs one request outcome with ID; Uvicorn owns traceback, linked through the same ID; no internal trace in HTTP responses |
| Local browser security | Loopback, allowed hosts, same-origin JSON/custom header, CSP and bounded requests reduce accidental/cross-site access | “Is this authentication?” → No; trusted local owner model only. Do not expose it as a public multi-user service |

## Practice before presenting

1. Explain one real prediction from its sample ID back to the source manifest entry.
2. Derive 480 samples from the chosen epoch/rate and explain exclusive stop indices.
3. Explain why whole-record filtering is acceptable for this offline claim but not
   for real-time prediction or arbitrary temporal splits.
4. Reproduce the primary result without deleting or overwriting its artifacts.
5. Describe 58.71% as a modest participant-weighted result, show 50% baseline and
  52.90% development CV, and explain why six final participants limit confidence.
6. Identify which code you understand, which parts use established libraries, and
   which provisional decisions still deserve scientific critique.

A researcher may challenge cue confounding, artifact policy, cohort selection and
reference. An engineer may ask about atomic writes, orphan files, dependency direction
and workspace safety. An ML interviewer may ask where scaling is fitted, why groups
matter, what baseline means and how the final set stayed separate. Answer with the
actual implementation and recorded limitations rather than a generic ML checklist.
