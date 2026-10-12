"""Plain, immutable Phase 2 data contracts; no web or persistence dependencies."""

from dataclasses import dataclass


class IngestionError(ValueError):
    """A safe, fixed diagnostic for unsupported or invalid input."""


class ScientificError(ValueError):
    """An explicitly validated scientific configuration or protocol is invalid."""


@dataclass(frozen=True)
class ReadLimits:
    # Provisional operational budgets, not scientific inclusion criteria.
    file_bytes: int = 16 * 1024 * 1024
    decoded_bytes: int = 128 * 1024 * 1024
    channels: int = 256
    annotations: int = 10000

    def __post_init__(self):
        if any(type(value) is not int or value <= 0 for value in vars(self).values()):
            raise ValueError("Read limits must be positive integers.")


@dataclass(frozen=True)
class Finding:
    code: str
    message: str


@dataclass(frozen=True)
class Channel:
    index: int
    original_label: str
    physical_unit: str
    volts_per_physical_unit: float | None
    sampling_hz: float
    sample_count: int
    physical_min: float
    physical_max: float
    digital_min: int
    digital_max: int
    transducer: str
    prefilter_text: str
    channel_type: str | None
    type_evidence: str | None


@dataclass(frozen=True)
class Annotation:
    index: int
    source_record: int
    source_onset_seconds: float
    onset_seconds: float
    duration_seconds: float | None
    description: str


@dataclass(frozen=True)
class RecordingMetadata:
    format: str
    duration_seconds: float
    data_record_count: int
    data_record_seconds: float
    start_date_text: str
    start_time_text: str
    start_offset_seconds: float
    timezone: str | None
    reference: str | None
    montage: str | None
    channels: tuple[Channel, ...]
    annotations: tuple[Annotation, ...]
    reader_channel_names: tuple[str, ...]
    reader_channel_types: tuple[str, ...]
    reader_sampling_hz: float
    reader_sample_count: int
    estimated_decoded_bytes: int
    mne_version: str
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class Interpretation:
    annotation_index: int
    original_description: str
    meaning: str | None


@dataclass(frozen=True)
class DatasetIdentity:
    dataset: str
    source_version: str
    participant_id: str
    acquisition_run_id: str
    documented_channel_type: str
    documentation_url: str
    interpretations: tuple[Interpretation, ...]


@dataclass(frozen=True)
class Provenance:
    source_filename: str
    source_reference: str | None
    sha256: str
    size_bytes: int
    imported_at: str
    published_sha256: str | None
    checksum_manifest_reference: str | None
    checksum_manifest_sha256: str | None
    application_version: str
    checksum_manifest_entry: str | None = None


@dataclass(frozen=True)
class ImportedRecording:
    recording_id: str
    provenance: Provenance
    metadata: RecordingMetadata
    dataset_identity: DatasetIdentity | None
