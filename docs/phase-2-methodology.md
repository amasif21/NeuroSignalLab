# Phase 2 methodology and learning notes

## What these data mean

EEG records small voltage differences over time using scalp electrodes. A channel
is one recorded signal, usually associated with an electrode and a reference; it
is not a direct measurement of an isolated brain region. Eye, muscle, movement and
equipment artifacts can contribute. This phase does not assess signal quality.

Sampling frequency counts measurements each second: 160 Hz means 160 samples per
second per channel. A channel's sample count divided by its rate gives duration.
N samples cover N/fs seconds, but the final sample timestamp is (N-1)/fs.

EDF contains fixed-width metadata and calibrated integer samples in data records.
EDF+ adds timestamped annotation lists (TALs), including record timekeeping. An
annotation contains text, onset and sometimes duration. It is not automatically an
ML target, trial, epoch or proof that a participant performed an action correctly.
An acquisition run is an original dataset recording; a future application experiment
run will be a separate analysis/training execution.

MNE is the scientific library that reads the signal representation. We use its lazy
reader for compatibility checks. A small header/TAL inspector preserves facts MNE
can normalize: labels, sampling grids, order and out-of-recording annotations.
[MNE reader documentation](https://mne.tools/stable/generated/mne.io.read_raw_edf.html).

## Source facts and limitations

- Preserve source channel order/indices, trimmed original labels, per-channel
  rates/counts, physical/digital calibration, units, transducer and prefilter text.
  EDF padding is removed; original bytes remain in the immutable recording.
- V/mV/uV have explicit conversion factors to volts. Unknown units retain their text
  with a null factor. This is metadata interpretation, not preprocessing. Tests verify
  actual MNE calibration against synthetic known digital sample values.
  Reversed physical endpoints are valid negative-gain calibration; equal physical
  endpoints remain invalid. Digital maximum must exceed digital minimum and both
  must fit signed 16-bit samples. Negative gain is tested with a non-unit scale and offset.
- Unprefixed labels do not establish physiological channel type. MNE's default EEG
  type is recorded separately from source knowledge. Supported explicit label prefixes
  provide evidence; documented EEGMMIDB EEG identity is a separate dataset fact.
- Reference and montage remain null. Documented electrode placement does not establish
  per-file reference or coordinates. Preserve date/time text with timezone unknown;
  timestamps are not participant/session IDs. Patient free text is not structured
  identity; original header bytes remain available for a later justified audit.
- Preserve annotation descriptions, order, source record, source onset and onset
  relative to the first signal sample. Missing duration stays null, distinct from zero.
  Fractional start offsets are explicit. Out-of-bound/nonchronological annotations
  generate findings, not automatic repairs.
- Mixed signal rates remain visible; MNE's logical grid uses the highest rate. Import
  never requests signal arrays or resampling. Future waveform access requires its
  own policy. An annotation channel's sample count is storage capacity, not an EEG rate.
- Support plain EDF and continuous EDF+C with one annotation channel, positive declared
  record counts/durations and consistent exact byte length. EDF+D, unknown record counts
  (-1), multiple annotation channels, malformed TALs and unsupported headers are rejected.
  This is a supported subset, not a claim that all rejected files are scientifically
  invalid. See the [EDF+ specification](https://www.edfplus.info/specs/edfplus.html).
- Successful import establishes readable structure, not biological validity, artifact
  absence, correct electrode placement, task compliance or clinical usefulness.

## Dataset-specific interpretation

The explicit `eegmmidb` option selects source version 1.0.0 and requires a checksum
manifest. Its selected entry must match the canonical participant/run filename, and
the recording's bytes must match that entry's hash. Generic imports without dataset
interpretation remain available. In candidate runs 04/08/12, T0 means rest,
T1 left-fist imagery and T2 right-fist imagery according to the protocol. Other runs
keep identity but receive null task interpretations in this phase. No global mapping
is applied. [Dataset documentation](https://physionet.org/content/eegmmidb/1.0.0/),
[MNE run definitions](https://mne.tools/stable/generated/mne.datasets.eegbci.load_data.html).

Candidate-run unexpected codes, missing conditions, nonpositive/missing durations,
overlaps, out-of-range timing or departures from current 64-channel/160-Hz/uV audit
expectations require review. Dataset-specific import stops; it never rewrites the
source or invents an inclusion policy. Generic inspection remains available. These
checks are current audit expectations, not approved cohort-wide exclusion criteria.

Checksums verify matching bytes, not imagined movement. Cue direction is confounded
with condition, and artifacts could later drive a classifier. The research question
remains provisional. Two participants preserve a grouping key but cannot validate a
robust unseen-participant evaluation protocol.

## Provenance and versions

SHA-256 is a content fingerprint: changed bytes produce a different hash with
overwhelming probability. Comparing a local hash to the published manifest verifies
byte identity. Hashing that manifest records which manifest was used; it is not a
digital signature or an independent authenticity guarantee.

Provenance records where a recording came from and how it entered the application:
source URL/name, checksum, import time, reader/application versions and findings.
Acquisition metadata also records the dataset DOI, license and verification times.
New imports retain the exact matched manifest entry. Existing immutable import
documents are not rewritten or backfilled by the audit fixes; older documents may
lack that field. The published manifest and historical acquisition/audit records
continue to identify the six original recordings.
Keeping originals immutable preserves the evidence underlying later analysis.

Local dataset versions freeze selected import IDs and hashes. Subsequent imports
cannot silently change earlier selections. This differs from PhysioNet's upstream
version and future experiment tracking. Later reproducibility also requires approved
preprocessing, epochs, features, exact participant partitions, fitted transforms,
seeds, numerical tolerances and software/code provenance.

## Bounded resources

The six files are about 2.44–2.48 MiB each. A decoded float64 recording uses 9.61–9.77
MiB. Fresh-process measurements including a full raw read were about 73 MiB peak
working set on the development computer; see the audit report.

Adjustable operational defaults are 16 MiB source bytes and 128 MiB estimated decoded
bytes, roughly 6x and 13x the measured sample. `ReadLimits` also bounds channels to
256 and annotations to 10,000, leaving room beyond 64/30 without unbounded responses.
Lists are limited to 100 records and version manifests to 10,000 members. These are
administrative budgets, not measured maximum safe capacities, scientific eligibility
criteria or permanent restrictions. File/decoded budgets have environment settings;
other read budgets are supplied through the Python service. Measure larger workloads
before raising budgets.

Imports copy/hash in 1 MiB blocks and open one recording lazily. Source annotation
scanning uses one annotation record at a time. MNE may still read internally for
annotations: lazy is not zero allocation or a hard memory ceiling. The array estimate
excludes library overhead, intermediates and parallel processes. No waveform endpoint,
whole-cohort preload or scientifically unjustified signal chunking is implemented.
Only the audit allocates one full raw array per fresh subprocess, then releases it.
Deferred review finding 7: TAL parsing still materializes split-token lists before
the annotation-count guard. The file-size bound remains in force, but intermediate
allocations can exceed the annotation payload size. Incremental token scanning is
a future consideration before raising file budgets or adding uploads.

## Decisions still unresolved

Final research question, full-cohort eligibility, channels/reference, artifact policy,
filters, bands, explicit epoch boundaries and cue handling, features, baselines,
grouped evaluation, metrics and model settings await their authorized phases. No
epoching, processing, ML or splitting has been implemented.
