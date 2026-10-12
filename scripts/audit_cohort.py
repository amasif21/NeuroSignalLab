"""Explicit bounded, pre-model cohort audit. No signal arrays or models are read.

Default operation is offline. --acquire permits only the prespecified 90 EDF
paths from PhysioNet; it never downloads other runs or replaces source files.
Every invocation writes a new report rather than replacing an earlier audit.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import urllib.request
from uuid import uuid4

from neurosignal_lab.datasets.eegmmidb import interpret
from neurosignal_lab.domain import IngestionError, ReadLimits
from neurosignal_lab.ingestion.edf import inspect_edf
from neurosignal_lab.services import manifest_checksum, sha256_file
from neurosignal_lab.storage import Catalog

BASE_URL = "https://physionet.org/files/eegmmidb/1.0.0/"
FILES = tuple(f"S{i:03d}/S{i:03d}R{r:02d}.edf" for i in range(1, 31) for r in (4, 8, 12))
MANIFEST_SHA256 = "7f5d16957d8ee7bce86cc7ccba0e5994f63f33781607eb3f838392d49311a208"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def source_path(catalog, entry):
    if entry not in FILES:
        raise ValueError("File is outside the prespecified cohort.")
    return catalog.path("recordings", "eegmmidb", "1.0.0", *entry.split("/"))


def acquire_file(catalog, entry, expected, *, opener=urllib.request.urlopen):
    """Stream one bounded file; verify before publishing; never overwrite."""
    path = source_path(catalog, entry)
    if path.exists():
        if sha256_file(path) != expected:
            raise IngestionError("Existing source checksum mismatch; source was not changed.")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = catalog.path("temporary", uuid4().hex + ".edf")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    try:
        with opener(BASE_URL + entry, timeout=60) as response, temporary.open("xb") as output:
            size = 0
            while block := response.read(1024 * 1024):
                size += len(block)
                if size > ReadLimits().file_bytes:
                    raise IngestionError("Download exceeds the existing file-size budget.")
                output.write(block)
        if sha256_file(temporary) != expected:
            raise IngestionError("Downloaded checksum mismatch; no source published.")
        path.hardlink_to(temporary)
        return True
    finally:
        temporary.unlink(missing_ok=True)


def inspect_candidate(path):
    """Use established readers; additional findings never relabel/exclude data."""
    metadata = inspect_edf(path)
    document = {"metadata": asdict(metadata)}
    identity = interpret(path.name, metadata)
    document["identity"] = asdict(identity)
    labels = [c.original_label for c in metadata.channels]
    findings = []
    if len(set(labels)) != len(labels):
        findings.append("duplicate_signal_labels")
    for event in metadata.annotations:
        for seconds in (event.onset_seconds, event.duration_seconds):
            if abs(seconds * 160 - round(seconds * 160)) > 1e-6:
                findings.append(f"off_sample_grid_annotation:{event.index}")
    findings.extend(f.code for f in metadata.findings
                    if f.code not in {"unknown_channel_types", "unknown_reference_montage"})
    document["annotation_counts"] = dict(Counter(a.description for a in metadata.annotations))
    document["review_findings"] = sorted(set(findings))
    document["status"] = "review_required" if findings else "structurally_compatible"
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path("workspace"))
    parser.add_argument("--acquire", action="store_true")
    args = parser.parse_args()
    catalog = Catalog(args.workspace)
    manifest = catalog.path("recordings", "eegmmidb", "1.0.0", "SHA256SUMS.txt")
    if sha256_file(manifest) != MANIFEST_SHA256:
        raise IngestionError("Published manifest differs from the verified Phase 2 manifest.")
    expected = {entry: manifest_checksum(manifest, entry) for entry in FILES}
    repository = Path(__file__).resolve().parents[1]
    report = {
        "schema_version": 1, "started_at": utc_now(), "scope": "SD-002: S001-S030 R04/R08/R12",
        "manifest_sha256": MANIFEST_SHA256, "source_url": BASE_URL,
        "dataset_doi": "10.13026/C28G6P", "license": "Open Data Commons Attribution 1.0",
        "code_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip(),
        "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=repository)),
        "audit_script_sha256": sha256_file(Path(__file__)),
        "decision_register_sha256": sha256_file(repository / "docs/scientific-decisions.md"),
        "assignment_frozen": False, "model_outcomes_inspected": False, "recordings": [],
    }
    output = catalog.path("artifacts", "cohort-audits", uuid4().hex + ".json")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Preserve a progress journal even if the process is interrupted. A completed
    # report is a separate immutable file; existing history is never replaced.
    journal = output.with_suffix(".jsonl")
    print(json.dumps({"report": str(output), "candidate_files": len(FILES)}), flush=True)
    try:
        reference_labels = None
        with journal.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps({"audit": report}) + "\n")
            stream.flush()
            for entry in FILES:
                path = source_path(catalog, entry)
                record = {"entry": entry, "participant_id": entry[:4],
                          "source_url": BASE_URL + entry, "published_sha256": expected[entry]}
                if not path.exists() and not args.acquire:
                    record.update(status="missing", verified_at=utc_now())
                else:
                    acquired = acquire_file(catalog, entry, expected[entry])
                    record.update(sha256=sha256_file(path), size_bytes=path.stat().st_size,
                                  acquired_in_this_audit=acquired, verified_at=utc_now())
                    try:
                        record.update(inspect_candidate(path))
                        labels = [c["original_label"] for c in record["metadata"]["channels"]]
                        if reference_labels is None:
                            reference_labels = labels
                        if labels != reference_labels:
                            record["review_findings"].append("channel_order_differs_from_development_reference")
                            record["status"] = "review_required"
                    except IngestionError as exc:
                        record.update(status="review_required", reason=str(exc))
                report["recordings"].append(record)
                stream.write(json.dumps(record, allow_nan=False) + "\n")
                stream.flush()
                print(json.dumps({k: record[k] for k in ("entry", "status")}), flush=True)
                if record["status"] == "review_required":
                    report["stopped_for_review"] = entry
                    break
    finally:
        report["finished_at"] = utc_now()
        report["complete_candidate_scan"] = len(report["recordings"]) == len(FILES)
        with output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        print(json.dumps({"saved_report": str(output), "inspected": len(report["recordings"])}), flush=True)


if __name__ == "__main__":
    main()
