# NeuroSignal Lab — permanent project rules

## Purpose and roles
- Build a local, single-user, offline educational and research EEG workbench.
- The user is the system architect, researcher, and learner. They approve
  architecture, research questions, methodology, interpretation, and phase scope.
- The assistant is a senior implementation engineer and technical collaborator:
  propose, challenge weak decisions, implement authorized work, test, and explain.
- Never present results as clinical diagnoses, medical-device capability, causal
  proof, or a replacement for professional medical analysis.

## Authorization and scope
- Implement only the explicitly authorized phase. Finish verification and report
  results, then stop for review. Approval of the roadmap is not permission to
  implement subsequent phases.
- Before consequential architectural or scientific changes, explain the proposal,
  rationale, alternatives, and recommendation; obtain the user's decision before
  changing approved methodology. Do not silently change the research question.
- Do not modify unrelated files, regenerate unchanged files, or add unused
  abstractions, placeholder modules, speculative infrastructure, or dependencies.
- Do not commit or push unless explicitly authorized.

## Architecture
- Use a modular monolith: thin FastAPI API, application services when needed,
  independently testable scientific Python, SQLite via standard-library sqlite3,
  and managed filesystem artifacts. Use HTML/CSS/JavaScript for the eventual UI.
- Scientific code must not depend on FastAPI, HTTP request objects, SQL rows,
  database models, or API schemas. Accept scientific objects and explicit
  configurations; return scientific/ordinary Python results.
- Separate generic EDF parsing from dataset-specific identity and label mapping.
- Use NumPy, SciPy, MNE, pandas, and scikit-learn when the authorized work needs
  them. Do not recreate their established algorithms without justification.
- Keep API validation/HTTP translation at the boundary; keep scientific validation
  beside the operation it governs. Avoid a generic workflow or plugin engine.
- No accounts, authentication, cloud services, distributed execution, or deep
  learning in the initial scope. Bind the supported local server to loopback.
- Bound data loading and responses for a 16 GB machine. Measure representative
  workloads before choosing resource caps. Never load the full dataset by default.

## Scientific correctness
- The provisional case study is EEGMMIDB left-versus-right fist motor imagery
  generalizing to unseen participants, with a simple baseline and Logistic
  Regression. Candidate acquisition runs are 04, 08, and 12.
- Validate documentation against actual files before finalizing the task. Interpret
  event codes together with acquisition-run identity; preserve original annotations.
- Preserve participant, acquisition run, recording, trial, sample, and prediction
  identity. Do not conflate acquisition runs with application experiment runs.
- Explicitly track units, channel order, timing, reference information, and unknowns.
  Preserve raw inputs. Never silently relabel, repair, or exclude ambiguous data.
- Welch PSD is the primary planned spectral workflow; FFT is educational/exploratory.
- Frequency bands, filters, reference strategy, epochs, feature definitions, and
  evaluation parameters require justification and approval in their relevant phases.
- Discuss cue/artifact confounding and other limitations. Classification of an
  instructed condition does not prove the physiological cause of a prediction.

## Leakage and reproducibility
- Keep every sample from a participant on the same side of each evaluation
  boundary for unseen-participant experiments, including inner validation if used.
- Never silently fall back to random epoch splits. Validate actual split assignments,
  missing identities, class/group feasibility, duplicates, and relevant time overlap.
- Fit learned transformations using training data only, inside evaluation pipelines.
  Consider temporal context even for transformations without a fit method.
- Do not silently introduce test-participant calibration or adaptation.
- Compare baseline and candidate on identical partitions. Do not choose a split
  method because it produces the highest score or tune on final-test results.
- Track source hashes, immutable dataset versions, labels, sample/exclusion manifests,
  ordered processing parameters, features, exact splits, seeds, model settings,
  predictions, metrics, code revision, software versions, and warnings as implemented.
- Distinguish exploratory results from final evaluation; document numerical tolerance
  rather than promising universal bitwise reproducibility.

## Testing, documentation, and hygiene
- Add meaningful tests with each implemented capability and run the complete current
  suite before reporting a phase complete. Use synthetic signals and actual file
  fixtures when relevant; do not rely only on mocks.
- Verify installation/import, startup, API behavior, configuration, errors, and
  dependency boundaries for Phase 1. Later tests must cover scientific correctness,
  leakage, persistence, and end-to-end reproducibility as those capabilities arrive.
- Explain important concepts and assumptions in beginner-friendly language.
- Keep setup, architecture, methodology, limitations, and learning documentation
  accurate. Never claim future functionality already exists.
- Keep recordings, generated artifacts, databases, temporary files, virtual
  environments, caches, environment files, and secrets out of Git. Document fixture
  provenance and attribution before deliberately including any research data.
- Do not expose internal traces to API users. Keep diagnostics local and avoid
  logging raw recordings, request bodies, secrets, or identifying metadata.
- At phase completion report files changed, purpose, checks/results, decisions,
  deviations, important concepts, risks, and unresolved questions. Stop for review.

## Approved phase order
0. Requirements, architecture, provisional research framing.
1. Minimal package/application architecture.
2. EDF ingestion, provenance, dataset versions, file audit, resource measurements.
3. Recording exploration and quality inspection.
4. Preprocessing and provenance.
5. Spectral analysis.
6. Labels, epochs, sample manifests, features.
7. Evaluation contracts and leakage protection.
8. First complete baseline/Logistic Regression experiment.
9. Experiment comparison and exports.
10. Explainability.
11. Scientific validation and research-style reporting.
12. Packaging/deployment only if justified.
Later: separately approved advanced NeuroAI extensions.

Testing, documentation, and provenance accompany each relevant phase.
