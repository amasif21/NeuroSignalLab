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
