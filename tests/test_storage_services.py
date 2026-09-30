from dataclasses import asdict
import hashlib
import json
import os
import sqlite3

import pytest

from neurosignal_lab.domain import IngestionError, ReadLimits
from neurosignal_lab.services import RecordingService, manifest_checksum, sha256_file
from neurosignal_lab.storage import Catalog, StorageError


def test_import_persists_metadata_and_independent_immutable_copy(edf_factory, tmp_path):
    source = edf_factory()
    before = source.read_bytes()
    service = RecordingService(tmp_path / "workspace")
    record = service.import_edf(source, source_reference="local-study:recording-a")
    document = service.get_recording(record.recording_id)
    assert document == json.loads(json.dumps(asdict(record)))
    assert record.provenance.sha256 == hashlib.sha256(before).hexdigest()
    assert record.provenance.source_filename == "synthetic.edf"
    assert record.provenance.source_reference == "local-study:recording-a"
    assert record.dataset_identity is None
    assert str(tmp_path) not in json.dumps(document)
    managed = service.catalog.path("recordings", "managed", record.provenance.sha256 + ".edf")
    assert managed.read_bytes() == before
    assert source.read_bytes() == before
    source.write_bytes(b"source later changed by its owner")
    assert managed.read_bytes() == before
    assert not list(service.catalog.path("temporary").iterdir())
    assert RecordingService(tmp_path / "workspace").get_recording(record.recording_id) == document


def test_exact_manifest_verification_and_provenance(edf_factory, tmp_path):
    source = edf_factory("S001R04.edf", labels=tuple(f"C{i}" for i in range(64)))
    checksum = sha256_file(source)
    manifest = tmp_path / "SHA256SUMS.txt"
    manifest.write_text(f"{'0' * 64}  other/S001R04.edf\n{checksum}  ./S001/S001R04.edf\n")
    service = RecordingService(tmp_path / "workspace")
    record = service.import_edf(source, dataset="eegmmidb", manifest=manifest,
                               manifest_entry="S001/S001R04.edf", manifest_reference="https://example.org/SHA256SUMS.txt")
    assert record.provenance.published_sha256 == checksum
    assert record.provenance.checksum_manifest_sha256 == sha256_file(manifest)
    assert record.provenance.checksum_manifest_entry == "./S001/S001R04.edf"
    assert record.dataset_identity.participant_id == "S001"
    with pytest.raises(IngestionError, match="match"):
        service.import_edf(source, manifest=manifest, manifest_entry="other/S001R04.edf")
    assert len(service.list_recordings()) == 1
    assert not list(service.catalog.path("temporary").iterdir())


@pytest.mark.parametrize("content", ["", "invalid  x.edf\n", f"{'a' * 64}  x.edf\n{'a' * 64}  x.edf\n"])
def test_missing_invalid_or_duplicate_manifest_entries(tmp_path, content):
    path = tmp_path / "manifest.txt"
    path.write_text(content)
    with pytest.raises(IngestionError):
        manifest_checksum(path, "x.edf")


def test_repeated_imports_keep_provenance_but_share_content(edf_factory, tmp_path):
    source = edf_factory()
    service = RecordingService(tmp_path / "workspace")
    first = service.import_edf(source, source_reference="first")
    second = service.import_edf(source, source_reference="second")
    assert first.recording_id != second.recording_id
    assert first.provenance.sha256 == second.provenance.sha256
    assert len(list(service.catalog.path("recordings", "managed").glob("*.edf"))) == 1
    assert service.list_recordings(limit=1, offset=1)[0]["recording_id"] == second.recording_id


def test_dataset_version_freezes_members_and_hashes(edf_factory, tmp_path):
    service = RecordingService(tmp_path / "workspace")
    first = service.import_edf(edf_factory())
    snapshot = service.create_version("small development sample", [first.recording_id])
    assert snapshot["recordings"] == [{"recording_id": first.recording_id, "sha256": first.provenance.sha256}]
    service.import_edf(edf_factory("next.edf"))
    assert service.get_version(snapshot["version_id"]) == snapshot
    payload = {key: snapshot[key] for key in ("dataset_name", "recordings")}
    assert hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == snapshot["manifest_sha256"]
    for ids in [[], ["missing"], [first.recording_id, first.recording_id]]:
        with pytest.raises(IngestionError):
            service.create_version("sample", ids)


def test_version_membership_foreign_keys_and_transaction_rollback(tmp_path):
    catalog = Catalog(tmp_path / "workspace")
    with pytest.raises(sqlite3.IntegrityError):
        catalog.save_version({"version_id": "broken", "recordings": [{"recording_id": "missing"}]})
    assert catalog.get_version("broken") is None


def test_missing_catalog_reads_create_nothing(tmp_path):
    service = RecordingService(tmp_path / "workspace")
    assert service.list_recordings() == []
    assert service.get_recording("missing") is None
    assert service.get_version("missing") is None
    assert not (tmp_path / "workspace").exists()


@pytest.mark.parametrize("component", ["..", "../escape", "..\\escape", "C:\\escape", "/escape"])
def test_managed_paths_reject_traversal_and_absolute_paths(tmp_path, component):
    with pytest.raises(ValueError, match="path"):
        Catalog(tmp_path / "workspace").path(component)


def test_linked_workspace_subdirectory_is_rejected(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "recordings"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        # NTFS junctions do not require Windows symlink privileges.
        import subprocess
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True)
        assert result.returncode == 0, result.stderr
    with pytest.raises(ValueError):
        Catalog(root).path("recordings", "anything.edf")


def test_failures_do_not_publish_a_recording(edf_factory, tmp_path):
    service = RecordingService(tmp_path / "workspace")
    source = edf_factory()
    source.write_bytes(b"malformed")
    with pytest.raises(IngestionError):
        service.import_edf(source)
    assert service.list_recordings() == []
    assert not list(service.catalog.path("temporary").iterdir())
    with pytest.raises(IngestionError):
        RecordingService(tmp_path / "other", ReadLimits(file_bytes=1)).import_edf(source)
    assert not (tmp_path / "other").exists()


def test_corrupted_managed_copy_is_detected_without_overwrite(edf_factory, tmp_path):
    service = RecordingService(tmp_path / "workspace")
    source = edf_factory()
    record = service.import_edf(source)
    managed = service.catalog.path("recordings", "managed", record.provenance.sha256 + ".edf")
    managed.write_bytes(b"corruption")
    with pytest.raises(IngestionError, match="integrity"):
        service.import_edf(source)
    assert managed.read_bytes() == b"corruption"
    assert len(service.list_recordings()) == 1


def test_catalog_queries_treat_ids_as_data(edf_factory, tmp_path):
    service = RecordingService(tmp_path / "workspace")
    record = service.import_edf(edf_factory())
    assert service.get_recording("' OR 1=1 --") is None
    assert service.get_recording(record.recording_id) is not None


@pytest.mark.parametrize("failure", ["second_table", "schema_version"])
def test_initial_schema_failure_rolls_back_and_can_retry(tmp_path, monkeypatch, failure):
    catalog = Catalog(tmp_path / "workspace")
    connect = sqlite3.connect
    def failing_connect(*args, **kwargs):
        connection = connect(*args, **kwargs)
        def authorize(action, arg1, arg2, database, origin):
            denied = ((failure == "second_table" and action == sqlite3.SQLITE_CREATE_TABLE and arg1 == "dataset_versions")
                      or (failure == "schema_version" and action == sqlite3.SQLITE_PRAGMA and arg1 == "user_version" and arg2 == "1"))
            return sqlite3.SQLITE_DENY if denied else sqlite3.SQLITE_OK
        connection.set_authorizer(authorize)
        return connection
    with monkeypatch.context() as context:
        context.setattr(sqlite3, "connect", failing_connect)
        with pytest.raises(sqlite3.DatabaseError):
            with catalog.connection(write=True):
                pass
    with connect(catalog.path("catalog.sqlite3")) as connection:
        assert connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == []
        assert connection.execute("PRAGMA user_version").fetchone() == (0,)
    with catalog.connection(write=True) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)
        assert {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {
            "recordings", "dataset_versions", "version_recordings"}


def test_corrupt_catalog_has_safe_error_and_original_cause(tmp_path):
    catalog = Catalog(tmp_path)
    catalog.path("catalog.sqlite3").write_bytes(b"not a database")
    with pytest.raises(StorageError, match="catalog") as caught:
        catalog.get_recording("any")
    assert isinstance(caught.value.__cause__, sqlite3.DatabaseError)


def test_sql_programming_errors_are_not_disguised_as_storage_failure(tmp_path):
    with pytest.raises(sqlite3.OperationalError):
        with Catalog(tmp_path).connection(write=True) as connection:
            connection.execute("INVALID SQL")


def test_eegmmidb_identity_cannot_bypass_manifest_verification(edf_factory, tmp_path):
    source = edf_factory("S001R04.edf", labels=tuple(f"C{i}" for i in range(64)))
    service = RecordingService(tmp_path / "workspace")
    with pytest.raises(IngestionError, match="requires a checksum manifest"):
        service.import_edf(source, dataset="eegmmidb")
    assert not (tmp_path / "workspace").exists()


def test_nontext_manifest_is_an_expected_input_error(tmp_path):
    path = tmp_path / "manifest.txt"
    path.write_bytes(b"\xff")
    with pytest.raises(IngestionError, match="ASCII") as caught:
        manifest_checksum(path, "x.edf")
    assert isinstance(caught.value.__cause__, UnicodeError)
