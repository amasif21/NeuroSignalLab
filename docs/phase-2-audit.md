# Phase 2: six-file EEGMMIDB feasibility audit

## Scope and provenance

Only S001 and S002, acquisition runs 04/08/12, were acquired with explicit approval.
These are a development/feasibility sample, not representative validation of the
109-participant cohort. No other recordings or companion event files were downloaded.
All six originals and the published SHA256SUMS.txt remain in the ignored workspace.
Their previously recorded hashes were rechecked after resuming the interrupted work.

The source is [EEGMMIDB v1.0.0](https://physionet.org/content/eegmmidb/1.0.0/),
Gerwin Schalk (2009), DOI [10.13026/C28G6P](https://doi.org/10.13026/C28G6P).
The stated file license is [Open Data Commons Attribution 1.0](https://physionet.org/content/eegmmidb/view-license/1.0.0/).
Credit the dataset contributors and cite Schalk et al., BCI2000: A General-Purpose
Brain-Computer Interface (BCI) System, IEEE TBME 51(6):1034–1043 (2004), DOI
[10.1109/TBME.2004.827072](https://doi.org/10.1109/TBME.2004.827072).
The current source page additionally requests the PhysioNet platform citation:
Pollard et al. (2026), [10.1038/s44360-026-00096-z](https://doi.org/10.1038/s44360-026-00096-z).
No real-data fixture is added to Git; synthetic fixtures are independently generated.

Source URLs, acquisition times and license/DOI are preserved in
`workspace/recordings/eegmmidb/1.0.0/acquisition.json`. Detailed metadata, all 180
annotations (including each onset/duration), source checksums, software versions,
code hashes and resource measurements are in `workspace/artifacts/phase2-audit.json`.
The code provenance identifies the Phase 1 base commit plus an uncommitted tree and
hashes of the audited source files; it does not mislabel Phase 2 as a committed revision.

## Documented expectations, separately from observations

Documentation describes 64-channel EEG at 160 Hz with participant/run-specific task
annotations. Candidate runs 04/08/12 use T0 rest, T1 left-fist imagery and T2 right-fist
imagery. Other runs use different task contexts. These meanings come from protocol
documentation, not information encoded in the text T1/T2 itself. See the dataset page
and [MNE's acquisition-run definitions](https://mne.tools/stable/generated/mne.datasets.eegbci.load_data.html).

## Actually verified in these six files

Every file matched its published SHA-256 entry. All are continuous EDF+C, with 64
signal channels plus one annotation channel. Signals use 160 samples per one-second
data record and uV units. The annotation channel has 80 samples of storage per record;
it is not an 80-Hz EEG channel. MNE's 64-channel/sample-count/rate view agrees with the
source header. No reader-warning or annotation-normalization finding arose here.

| File | Source bytes | Samples/channel | Seconds | T0 | T1 | T2 | Unlabeled tail, s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S001R04.edf | 2,596,896 | 20,000 | 125 | 15 | 8 | 7 | 0.5 |
| S001R08.edf | 2,596,896 | 20,000 | 125 | 15 | 8 | 7 | 0.5 |
| S001R12.edf | 2,596,896 | 20,000 | 125 | 15 | 7 | 8 | 0.5 |
| S002R04.edf | 2,555,616 | 19,680 | 123 | 15 | 7 | 8 | 0 |
| S002R08.edf | 2,555,616 | 19,680 | 123 | 15 | 8 | 7 | 0 |
| S002R12.edf | 2,555,616 | 19,680 | 123 | 15 | 8 | 7 | 0 |

All annotation lists are chronological, alternate rest/task, contain no unexpected
codes and have no overlapping or out-of-recording intervals. Task durations are 4.1 s
(656 samples at the source rate). S001 rest durations are 4.2 s; S002 rest durations
are 4.1 s. Onsets align with the 160-Hz sample grid. The last S001 task ends at 124.5 s,
leaving 80 samples without a task annotation; the last S002 task ends at 123 s, the
recording's exclusive duration boundary. Unlabeled tails are not reclassified as rest.
Counts are not forced equal: there are 46 T1 and 44 T2 annotations across this sample.
These are annotation counts, not constructed epochs or an ML class dataset.

All six have the same original channel order:

`Fc5., Fc3., Fc1., Fcz., Fc2., Fc4., Fc6., C5.., C3.., C1.., Cz.., C2.., C4.., C6.., Cp5., Cp3., Cp1., Cpz., Cp2., Cp4., Cp6., Fp1., Fpz., Fp2., Af7., Af3., Afz., Af4., Af8., F7.., F5.., F3.., F1.., Fz.., F2.., F4.., F6.., F8.., Ft7., Ft8., T7.., T8.., T9.., T10., Tp7., Tp8., P7.., P5.., P3.., P1.., Pz.., P2.., P4.., P6.., P8.., Po7., Po3., Poz., Po4., Po8., O1.., Oz.., O2.., Iz..`

MNE reports EEG types by default, but unprefixed file labels alone do not prove type.
The generic metadata keeps source types unknown; the dataset interpretation separately
records the documented EEG context. Units are uV, with a 1e-6 conversion to volts.
Source signal physical/digital limits are -8092/+8092, transducer text is BCI2000,
and prefilter text is `HP:0Hz LP:0Hz N:0Hz`; that literal text is not proof that no
acquisition filtering occurred. No reference/montage was inferred or assigned.
All six headers repeat `12.08.09` and `16.15.00`; these timestamps cannot establish
chronological acquisition-run identity. Participant/run identity is retained from
the canonical filenames, supported here by published file hashes.

Nominal two-minute task recordings are actually 123/125 s in this sample. This,
unequal event counts and the S001 tails are relevant differences, not a material
contradiction of the task protocol. No missing approved file, unexpected code,
unusable recording or timing discontinuity was found. Runs outside the six-file
selection were not inspected, so no claim about their completeness is possible.

## Feasibility and unresolved methodology

The annotation intervals and documented run mapping support defining an explicit
left/right imagery epoch rule later. None was selected or implemented. Preserved
participant IDs S001/S002 support future grouping. Two participants cannot establish
full-cohort eligibility, class/group feasibility for a final validation design, or
performance on unseen participants. The provisional research question is unchanged.

Reference, montage, channel quality, artifacts, cue/confound handling, epoch boundaries,
filters, bands, features, inclusion/exclusion criteria and evaluation details remain
unresolved. Successful parsing is not evidence of imagery-specific physiology or
medical usefulness. A broader cohort audit is required before a formal experiment.

## Resource observations

Each file was measured in a fresh subprocess. Inspection includes importing the
reader/scientific libraries. Full-read time includes a second lazy open and requesting
one complete raw array; it does not include processing. Windows peak working set is
an OS process high-water mark including interpreter/imports and temporary buffers,
not the array size or an exact measurement of Python heap allocations. OS filesystem
caches may be warm; these are one-run observations, not benchmark guarantees.

| File | Inspection, s | Full raw read, s | Array, MiB | RSS after metadata, MiB | Peak working set, MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| S001R04.edf | 0.661 | 0.018 | 9.77 | 57.78 | 72.66 |
| S001R08.edf | 0.649 | 0.019 | 9.77 | 57.64 | 72.51 |
| S001R12.edf | 0.659 | 0.018 | 9.77 | 57.72 | 72.51 |
| S002R04.edf | 0.672 | 0.019 | 9.61 | 57.80 | 72.37 |
| S002R08.edf | 0.642 | 0.019 | 9.61 | 57.70 | 72.36 |
| S002R12.edf | 0.641 | 0.019 | 9.61 | 57.93 | 72.47 |

The sample supports one-recording-at-a-time operation on the 16 GB development
computer; it does not justify whole-cohort preload. Source files total 15,457,536
bytes, excluding the manifest. Managed copies add the same content volume; arrays
are released and not persisted. Provisional configurable file/decoded budgets and
remaining resource limitations are documented in `phase-2-methodology.md`.

## Verified hashes

| Source file | SHA-256 |
| --- | --- |
| S001R04.edf | `3d161f88e1c00632585287d2ce584c2bc0f08862438eb255ea8723e00fac693d` |
| S001R08.edf | `358fb5189220725141968ae285fbe9e3f36210b834ffba71d940af308e3aca68` |
| S001R12.edf | `2b281c9b687b4c4176e83251d74743721f2d6ebd76656a972a3b9c44d9d88cd5` |
| S002R04.edf | `fcd37831378c411d50c223d97ffbc00949be2271d093f1d8e56bbe7c02bd1539` |
| S002R08.edf | `02d64941f6bcd1635bc7dd187a9553331b73933e9771f4e7c59249dfc5632c5a` |
| S002R12.edf | `a3d166b23375942a5ccf352924f7766f0ca9cfd1bac7951175e710d978f5239f` |

Published manifest SHA-256: `7f5d16957d8ee7bce86cc7ccba0e5994f63f33781607eb3f838392d49311a208`.

Latest local dataset snapshot: `8e19ee47d8204b588891c4a43fb89ec9`.
The audit was run twice while completing verification: the catalog retains 12 import
provenance records and two six-member versions, backed by only six unique managed
files. Each version selects six distinct files. These are repeated import events,
not extra participants or recordings in the scientific sample.

## Approved review fixes and read-only re-verification — 2026-09-28

Review findings 1–5 were corrected: manifest/filename identity binding, capture of
MNE warnings, atomic schema initialization, valid negative-gain calibration, and
expected-error diagnostics. All six originals and managed copies were rehashed
against the published manifest. Fresh metadata and dataset interpretations matched
the historical audit exactly; the corrected reader emitted no reader-warning findings.
No scientific observation changed. The existing import documents, IDs and snapshots
were not rewritten. The historical JSON retains its original code hashes and resource
measurements; it is not claimed to describe the patched code revision.

Finding 6 remains deferred: rerunning the audit adds import/snapshot history and
overwrites the single detailed audit JSON. This re-verification did not run that
history-producing command. Finding 7 (intermediate TAL token-list allocation) also
remains deferred; the existing local-file budgets still apply.
