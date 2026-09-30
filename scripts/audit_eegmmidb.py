"""Offline six-file audit. Explicitly run after the approved files are acquired.

No network code and no cohort discovery/download. Each resource probe uses a fresh
subprocess. This script inspects metadata and measures a raw read, never analysis.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

FILES = [f"{subject}/{subject}R{run}.edf" for subject in ("S001", "S002") for run in ("04", "08", "12")]
BASE_URL = "https://physionet.org/files/eegmmidb/1.0.0/"


def measure(path):
    import psutil
    process = psutil.Process()
    before = process.memory_info().rss
    started = time.perf_counter()
    from neurosignal_lab.ingestion.edf import inspect_edf
    metadata = inspect_edf(path)
    inspection_seconds = time.perf_counter() - started
    after_metadata = process.memory_info().rss
    import mne
    started = time.perf_counter()
    with mne.io.read_raw_edf(path, preload=False, infer_types=False, stim_channel=None, verbose="WARNING") as raw:
        values = raw.get_data()
        array_bytes = values.nbytes
        after_array = process.memory_info().rss
        del values
    raw_read_seconds = time.perf_counter() - started
    info = process.memory_info()
    return {
        "inspection_seconds_including_imports": inspection_seconds,
        "second_open_and_full_raw_read_seconds": raw_read_seconds,
        "rss_before_bytes": before, "rss_after_metadata_bytes": after_metadata,
        "rss_with_array_bytes": after_array,
        "process_peak_working_set_bytes": getattr(info, "peak_wset", None),
        "decoded_array_bytes": array_bytes,
        "estimated_decoded_bytes": metadata.estimated_decoded_bytes,
        "peak_method": "Windows process peak_wset; includes interpreter/imports; null if unavailable",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("workspace/recordings/eegmmidb/1.0.0"))
    parser.add_argument("--workspace", type=Path, default=Path("workspace"))
    parser.add_argument("--measure-file", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.measure_file:
        print(json.dumps(measure(args.measure_file)))
        return
    from neurosignal_lab.services import RecordingService, manifest_checksum, sha256_file
    root = args.data_root
    manifest = root / "SHA256SUMS.txt"
    missing = [name for name in ["SHA256SUMS.txt", *FILES] if not (root / name).is_file()]
    if missing:
        raise SystemExit("Missing approved local input(s); no download performed: " + ", ".join(missing))
    # Verify ALL six before publishing ANY import. Stop on the first discrepancy.
    for entry in FILES:
        if sha256_file(root / entry) != manifest_checksum(manifest, entry):
            raise SystemExit("Published checksum mismatch: " + entry)
    service = RecordingService(args.workspace)
    recordings, probes = [], []
    for entry in FILES:
        path = root / entry
        recording = service.import_edf(path, dataset="eegmmidb", source_reference=BASE_URL + entry,
                                       manifest=manifest, manifest_entry=entry,
                                       manifest_reference=BASE_URL + "SHA256SUMS.txt")
        document = asdict(recording)
        document["audit"] = {
            "annotation_counts": dict(Counter(a.description for a in recording.metadata.annotations)),
            "task_durations_seconds": sorted({a.duration_seconds for a in recording.metadata.annotations if a.description != "T0"}),
            "unlabeled_tail_seconds": recording.metadata.duration_seconds - max(
                a.onset_seconds + a.duration_seconds for a in recording.metadata.annotations),
        }
        recordings.append(document)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--measure-file", str(path.resolve())],
                                capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError("Resource subprocess failed: " + result.stderr)
        probes.append({"filename": path.name, **json.loads(result.stdout)})
    snapshot = service.create_version("EEGMMIDB six-file development sample", [r["recording_id"] for r in recordings])
    repository = Path(__file__).resolve().parents[1]
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repository, capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repository, capture_output=True, text=True, check=True).stdout
    code_files = [*sorted((repository / "src").rglob("*.py")), repository / "pyproject.toml", Path(__file__).resolve()]
    report = {
        "schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "scope": "S001 and S002, acquisition runs 04/08/12 only; not full-cohort validation",
        "source": {"dataset": "EEGMMIDB", "version": "1.0.0", "doi": "10.13026/C28G6P",
                   "license": "Open Data Commons Attribution License v1.0", "manifest_url": BASE_URL + "SHA256SUMS.txt",
                   "manifest_sha256": sha256_file(manifest)},
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "software": {d.metadata["Name"]: d.version for d in distributions()}},
        "code": {"base_git_revision": revision, "working_tree_dirty": bool(dirty),
                 "file_sha256": {p.relative_to(repository).as_posix(): sha256_file(p) for p in code_files}},
        "recordings": recordings, "dataset_version": snapshot, "resources": probes,
        "limitations": ["No waveform quality/artifact assessment", "No epoch-construction rule chosen",
                        "No train/test partitions", "No claim of physiological or clinical validity",
                        "One fresh-process probe per file; warm OS filesystem cache may affect timings"],
    }
    output = service.catalog.path("artifacts", "phase2-audit.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"report": str(output), "dataset_version": snapshot["version_id"],
                      "recordings": [{"filename": r["provenance"]["source_filename"], **r["audit"]} for r in recordings],
                      "resources": probes}, indent=2))


if __name__ == "__main__":
    main()
