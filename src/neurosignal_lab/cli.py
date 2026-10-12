"""Supported local server launcher."""

import argparse
from dataclasses import asdict
import json
import logging
from pathlib import Path
import sys

from neurosignal_lab.config import ConfigurationError, Settings
from neurosignal_lab.logging_config import configure_logging


def main() -> None:
    parser = argparse.ArgumentParser(description="Local NeuroSignal Lab server and EDF catalog commands.")
    commands = parser.add_subparsers(dest="command")
    importer = commands.add_parser("import-edf", help="Copy and inspect a local EDF recording.")
    importer.add_argument("source", type=Path)
    importer.add_argument("--dataset", choices=["eegmmidb"])
    importer.add_argument("--source-reference")
    importer.add_argument("--manifest", type=Path)
    importer.add_argument("--manifest-entry")
    importer.add_argument("--manifest-reference")
    snapshot = commands.add_parser("create-version", help="Freeze an explicit recording selection.")
    snapshot.add_argument("dataset_name")
    snapshot.add_argument("recording_ids", nargs="+")
    case = commands.add_parser("case-study", help="Explicit stages of the frozen participant-holdout case study.")
    case.add_argument("stage", choices=["prepare", "development", "final", "reproduce"])
    case.add_argument("--audit", type=Path)
    args = parser.parse_args()
    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None

    configure_logging(settings.log_level)
    if args.command:
        from neurosignal_lab.domain import IngestionError, ReadLimits, ScientificError
        from neurosignal_lab.services import RecordingService
        from neurosignal_lab.storage import StorageError

        service = RecordingService(settings.workspace, ReadLimits(
            file_bytes=settings.max_file_bytes, decoded_bytes=settings.max_decoded_bytes))
        try:
            if args.command == "case-study":
                from neurosignal_lab.experiments import PrimaryCase
                experiment = PrimaryCase(settings.workspace)
                if args.stage == "prepare":
                    if args.audit is None:
                        parser.error("case-study prepare requires --audit")
                    result = experiment.prepare(args.audit)
                elif args.stage == "development":
                    result = experiment.develop()
                    result = {"stage": result["stage"], "finished_at": result["finished_at"], "folds": len(result["folds"])}
                elif args.stage == "final":
                    result = experiment.final()
                    result = {"stage": result["stage"], "metrics": {k:v["metrics"] for k,v in result["evaluation"]["models"].items()}}
                else:
                    result = experiment.reproduce_from_sources()
            elif args.command == "import-edf":
                result = asdict(service.import_edf(
                    args.source, dataset=args.dataset, source_reference=args.source_reference,
                    manifest=args.manifest, manifest_entry=args.manifest_entry,
                    manifest_reference=args.manifest_reference))
            else:
                result = service.create_version(args.dataset_name, args.recording_ids)
        except (IngestionError, StorageError, ScientificError) as exc:
            logging.getLogger("neurosignal_lab.cli").debug("Local command failure", exc_info=True)
            print(f"Import/catalog error: {exc}", file=sys.stderr)
            raise SystemExit(2) from None
        except OSError:
            logging.getLogger("neurosignal_lab.cli").debug("Local file access failure", exc_info=True)
            print("Could not access a local file or the workspace. Check paths and permissions.", file=sys.stderr)
            raise SystemExit(2) from None
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    # Import the web layer only at this composition boundary.
    import uvicorn
    from neurosignal_lab.api.app import create_app

    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=settings.port,
        workers=1,
        log_config=None,
        access_log=False,
        proxy_headers=False,
        server_header=False,
    )
