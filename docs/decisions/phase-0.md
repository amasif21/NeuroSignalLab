# Approved Phase 0 decisions

Status: approved by the project architect; Phase 1 implementation authorized.

- Local, single-user, offline educational/research application; 16 GB development RAM.
- Modular monolith. Thin FastAPI API; independently testable scientific Python.
- SQLite through sqlite3 for future structured state; managed filesystem artifacts.
- HTML/CSS/JavaScript frontend when needed. pytest throughout development.
- No speculative cloud/multi-user infrastructure or deep learning.
- Welch PSD is the primary planned research spectral workflow; FFT is exploratory.
- First candidate experiment: EEGMMIDB left-versus-right fist imagery for unseen
  participants, using a baseline and Logistic Regression.
- Candidate acquisition runs: 04, 08, 12. Map T1/T2 with run context. Actual EDF
  contents, event timing, participant identity, class/group counts, and epoch
  feasibility remain to be validated. Do not treat documentation review as a file audit.
- Lateralized visual cues and artifacts limit interpretation of imagery classification.
- Keep all participant samples together across evaluation boundaries. Exact split
  strategy, metrics, and final-test policy await data inspection and user approval.
- Filters, bands, reference, epochs, feature definitions, baseline policy, model
  settings, and resource caps are deliberately unresolved.
- Preserve source hashes, immutable versions, identities, configurations, splits,
  predictions, software/code provenance, and exclusions as those capabilities arrive.
- Testing, documentation, learning explanations, and scientific validation accompany
  every relevant phase. Stop for review between authorized phases.

The structural design permits Phase 1 without resolving later scientific choices.
No approved architectural change is required for Phase 1. Python 3.11, setuptools,
standard-library settings/logging, Uvicorn, and dependency constraints are routine
implementation choices. No persistence layer is needed for a health-only application.

Sources for the future audit:
- [PhysioNet EEGMMIDB v1.0.0](https://physionet.org/content/eegmmidb/1.0.0/)
- [MNE EEGBCI run definitions](https://mne.tools/stable/generated/mne.datasets.eegbci.load_data.html)

Technical references consulted for Phase 1:
- [FastAPI server startup](https://fastapi.tiangolo.com/deployment/manually/)
- [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [Starlette test client and HTTPX2 dependency](https://starlette.dev/testclient/)
- [Uvicorn settings](https://uvicorn.dev/settings/)
- [Python packaging configuration](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
