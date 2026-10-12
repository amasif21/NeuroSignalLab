"""Local ingestion orchestration. No HTTP objects cross this boundary."""

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import tempfile
from uuid import uuid4

from neurosignal_lab.datasets.eegmmidb import canonical_manifest_entry, interpret
from neurosignal_lab.domain import ImportedRecording, IngestionError, Provenance, ReadLimits
from neurosignal_lab.ingestion.edf import inspect_edf
from neurosignal_lab.storage import Catalog


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def manifest_checksum(path: Path, entry: str) -> str:
    """Select an exact relative manifest entry; never download anything."""
    return _manifest_match(path, entry)[0]


def _manifest_match(path: Path, entry: str) -> tuple[str, str]:
    matches = []
    try:
        with path.open(encoding="ascii") as stream:
            for line in stream:
                fields = line.strip().split(maxsplit=1)
                if len(fields) == 2:
                    source_entry = fields[1].removeprefix("*")
                    if source_entry.removeprefix("./") == entry.removeprefix("./"):
                        if not re.fullmatch("[0-9a-fA-F]{64}", fields[0]):
                            raise IngestionError("Invalid published checksum.")
                        matches.append((fields[0].lower(), source_entry))
    except UnicodeError as exc:
        raise IngestionError("Checksum manifest must contain ASCII text.") from exc
    if len(matches) != 1:
        raise IngestionError("Checksum manifest must contain exactly one matching entry.")
    return matches[0]


class RecordingService:
    def __init__(self, workspace: Path, limits: ReadLimits = ReadLimits()):
        self.catalog = Catalog(workspace)
        self.limits = limits

    def get_recording(self, recording_id: str) -> dict | None:
        return self.catalog.get_recording(recording_id)

    def list_recordings(self, limit: int = 100, offset: int = 0) -> list[dict]:
        if not 1 <= limit <= 100 or offset < 0:
            raise IngestionError("Invalid recording-list bounds.")
        return self.catalog.list_recordings(limit, offset)

    def get_version(self, version_id: str) -> dict | None:
        return self.catalog.get_version(version_id)

    def waveform(self, recording_id: str, channels: list[int], start: float, stop: float) -> dict | None:
        from neurosignal_lab.ingestion.waveform import read_waveform

        record = self.get_recording(recording_id)
        if record is None:
            return None
        self.ensure_explorable(record)
        checksum = record["provenance"]["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", checksum):
            raise IngestionError("Invalid managed recording checksum.")
        path = self.catalog.path("recordings", "managed", checksum + ".edf")
        if sha256_file(path) != checksum:
            raise IngestionError("Managed recording failed its integrity check.")
        return {"recording_id": recording_id, "sha256": checksum,
                **read_waveform(path, channels, start, stop, read_limits=self.limits)}

    def ensure_explorable(self,record):
        protocol_path=self.catalog.path("experiments","primary","protocol.json")
        if protocol_path.exists():
            protocol=json.loads(protocol_path.read_text(encoding="utf-8"))
            identity=record.get("dataset_identity") or {}
            reserved=set(protocol["assignment"]["final_test"])
            reserved_hashes={source["sha256"] for source in protocol["sources"]
                             if source["participant_id"] in reserved}
            if (identity.get("participant_id") in reserved
                    or record["provenance"]["sha256"] in reserved_hashes):
                raise IngestionError("Reserved participant signals are not available for exploratory analysis.")

    def get_experiment(self,experiment_id):
        if experiment_id not in {"primary-development","primary-final"}:
            return None
        name=experiment_id.removeprefix("primary-")+".json"
        path=self.catalog.path("experiments","primary",name)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def list_experiments(self):
        result=[]
        for identity in ("primary-development","primary-final"):
            record=self.get_experiment(identity)
            if record is None:
                continue
            folds=record.get("folds",[record.get("evaluation")])
            metrics={}
            for model in ("dummy_prior","logistic_regression"):
                participant_scores={p:s for fold in folds for p,s in fold["models"][model]["metrics"]["participant_balanced_accuracy"].items()}
                metrics[model]={"participant_mean_balanced_accuracy":sum(participant_scores.values())/len(participant_scores),
                                "participant_scores":participant_scores,
                                "warnings":[w for fold in folds for w in fold["models"][model]["warnings"]]}
            result.append({"id":identity,"stage":record["stage"],"protocol_sha256":record["protocol_sha256"],
                           "dataset_snapshot":record["lineage"]["dataset_snapshot"]["version_id"],
                           "sample_count":len(record["lineage"]["samples"]),"feature_names":record["lineage"]["feature_names"],
                           "finished_at":record["finished_at"],"metrics":metrics})
        return result

    def analysis(self,recording_id,channels,start,stop,processing,welch):
        from neurosignal_lab.ingestion.waveform import read_signal_window,display_points
        from neurosignal_lab.processing import ProcessingConfig,process_signal
        from neurosignal_lab.spectral import WelchConfig,welch_psd,spectral_summary
        from neurosignal_lab.features import time_features

        record=self.get_recording(recording_id)
        if record is None:
            return None
        self.ensure_explorable(record)
        checksum=record["provenance"]["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}",checksum):
            raise IngestionError("Invalid managed recording checksum.")
        path=self.catalog.path("recordings","managed",checksum+".edf")
        if sha256_file(path)!=checksum:
            raise IngestionError("Managed recording failed its integrity check.")
        metadata,first,last,source=read_signal_window(path,channels,start,stop,read_limits=self.limits)
        processed,fs,history=process_signal(source,metadata.reader_sampling_hz,ProcessingConfig(**processing))
        frequency,density=welch_psd(processed,fs,WelchConfig(**welch))
        # All-zero signals have no defined peak/entropy: make that visible.
        summaries=[]
        for row in density:
            if row.sum()==0:
                summaries.append({"dominant_hz":None,"normalized_entropy":None,"reason":"zero_power"})
            else:
                summary=spectral_summary(frequency,row[None],float(frequency[0]),float(frequency[-1]))
                summaries.append({k:float(v[0]) for k,v in summary.items()})
        statistics=time_features(processed,fs)
        traces=[]
        for i,row in enumerate(processed):
            points=display_points(row,2000)
            traces.append({"original_label":metadata.channels[channels[i]].original_label,
                           "times_seconds":(first/metadata.reader_sampling_hz+points/fs).tolist(),
                           "values_volts":row[points].tolist(),"psd_volts_squared_per_hz":density[i].tolist(),
                           "time_features":{k:float(v[i]) for k,v in statistics.items()},"spectral_summary":summaries[i]})
        return {"recording_id":recording_id,"source_sha256":checksum,"source_first_sample":first,
                "source_stop_sample_exclusive":last,"processing":history,"welch":welch,
                "frequency_hz":frequency.tolist(),"frequency_bin_spacing_hz":float(frequency[1]-frequency[0]),
                "traces":traces,"scope":"exploratory selected-window processing; filter edges use this window only",
                "not_primary_experiment":True,"source_reference":metadata.reference}

    def import_edf(self, source: Path, *, dataset: str | None = None,
                   source_reference: str | None = None, manifest: Path | None = None,
                   manifest_entry: str | None = None, manifest_reference: str | None = None) -> ImportedRecording:
        """Copy, hash and inspect a local file before publishing immutable metadata.

        Source paths are a local Python/CLI capability; never accepted over HTTP.
        Each import has its own identity; identical bytes share a managed blob.
        """
        source = Path(source)
        filename = source.name
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]*\.[eE][dD][fF]", filename)
                or filename.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}):
            raise IngestionError("Unsupported source filename.")
        if dataset not in {None, "eegmmidb"}:
            raise IngestionError("Unsupported dataset interpretation.")
        if dataset == "eegmmidb" and manifest is None:
            raise IngestionError("EEGMMIDB identity requires a checksum manifest; use generic import without dataset interpretation otherwise.")
        if not source.is_file() or source.is_symlink():
            raise IngestionError("A regular source recording is required.")
        if source.stat().st_size > self.limits.file_bytes:
            raise IngestionError("Recording exceeds the configured file-size budget.")
        expected = None
        manifest_hash = None
        matched_entry = None
        if manifest is not None:
            if not manifest_entry:
                raise IngestionError("A manifest entry is required for checksum verification.")
            if dataset == "eegmmidb" and manifest_entry.removeprefix("./") != canonical_manifest_entry(filename):
                raise IngestionError("EEGMMIDB manifest entry disagrees with the participant/acquisition-run filename.")
            manifest_hash = sha256_file(manifest)
            expected, matched_entry = _manifest_match(manifest, manifest_entry)
            if sha256_file(manifest) != manifest_hash:
                raise IngestionError("Checksum manifest changed during verification.")
        elif manifest_entry or manifest_reference:
            raise IngestionError("A checksum manifest is required.")
        staging = self.catalog.path("temporary")
        staging.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=staging, suffix=".edf", delete=False) as output:
                temporary = Path(output.name)
                digest = hashlib.sha256()
                size = 0
                with source.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        size += len(block)
                        if size > self.limits.file_bytes:
                            raise IngestionError("Recording exceeds the configured file-size budget.")
                        digest.update(block)
                        output.write(block)
            checksum = digest.hexdigest()
            if expected is not None and checksum != expected:
                raise IngestionError("Source checksum does not match the published manifest.")
            if sha256_file(source) != checksum:
                raise IngestionError("Source changed during ingestion.")
            metadata = inspect_edf(temporary, self.limits)
            identity = interpret(filename, metadata) if dataset else None
            provenance = Provenance(filename, source_reference, checksum, size,
                                    datetime.now(timezone.utc).isoformat(), expected,
                                    manifest_reference, manifest_hash, version("neurosignal-lab"), matched_entry)
            recording = ImportedRecording(uuid4().hex, provenance, metadata, identity)
            target = self.catalog.path("recordings", "managed", checksum + ".edf")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if sha256_file(target) != checksum:
                    raise IngestionError("Existing managed recording failed its integrity check.")
            else:
                # Hard-link the completed staging file without overwriting an existing
                # target. Both paths are on the same workspace volume.
                target.hardlink_to(temporary)
            self.catalog.save_recording(asdict(recording))
            return recording
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def create_version(self, dataset_name: str, recording_ids: list[str]) -> dict:
        """Freeze an explicit selection; this is not an ML inclusion/split policy."""
        if not dataset_name.strip() or len(dataset_name) > 100:
            raise IngestionError("Dataset name must contain 1 to 100 characters.")
        if not recording_ids or len(recording_ids) != len(set(recording_ids)):
            raise IngestionError("A version needs a nonempty selection of distinct import IDs.")
        if len(recording_ids) > 10000:
            raise IngestionError("Dataset-version membership budget exceeded.")
        members = []
        for recording_id in sorted(recording_ids):
            recording = self.catalog.get_recording(recording_id)
            if recording is None:
                raise IngestionError("Dataset version refers to an unknown recording.")
            members.append({"recording_id": recording_id, "sha256": recording["provenance"]["sha256"]})
        payload = {"dataset_name": dataset_name, "recordings": members}
        manifest_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        document = {**payload, "version_id": uuid4().hex, "manifest_sha256": manifest_hash,
                    "created_at": datetime.now(timezone.utc).isoformat(), "schema_version": 1}
        self.catalog.save_version(document)
        return document
