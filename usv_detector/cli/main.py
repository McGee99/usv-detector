"""Command-line interface (ARCHITECTURE-5.md Section 10, Tier 2: "pip install
usv-detector for power users").

Calls ``core``, ``audio``, and ``pipeline`` directly — never touches Qt,
matching Section 4's dependency rule: "The entire detection pipeline can
run from a Python script without importing Qt."

Commands
--------
usv-detector create-project --name <name> --path <path> [--audio-mode absolute|relative] [--description <text>]
usv-detector import-audio --project <path> --audio-dir <folder>
usv-detector detect --project <path> [--model classical]
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from usv_detector.audio.errors import AudioError
from usv_detector.audio.reader import read_metadata
from usv_detector.core.errors import CoreError
from usv_detector.core.project import ProjectPaths, create_project, open_project
from usv_detector.core.repositories.recording_repository import (
    SqliteRecordingRepository,
)
from usv_detector.domain.entities import Recording
from usv_detector.domain.enums import AudioMode, JobStatus, RecordingStatus
from usv_detector.models.classical import ClassicalDetector
from usv_detector.pipeline.detection import run_detection

AVAILABLE_MODELS = {"classical": ClassicalDetector}


def _cmd_create_project(args: argparse.Namespace) -> int:
    root = Path(args.path)
    try:
        project, database = create_project(
            root,
            name=args.name,
            audio_mode=AudioMode(args.audio_mode),
            description=args.description,
        )
    except CoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    database.close()
    print(f"Created project '{project.name}' ({project.id}) at {root}")
    return 0


def _cmd_import_audio(args: argparse.Namespace) -> int:
    root = Path(args.project)
    audio_dir = Path(args.audio_dir)

    try:
        project, database = open_project(root)
    except CoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        wav_paths = sorted(audio_dir.glob("*.wav"))
        if not wav_paths:
            print(f"No .wav files found in {audio_dir}", file=sys.stderr)
            return 1

        recording_repo = SqliteRecordingRepository(database)
        project_paths = ProjectPaths.for_root(root)

        imported = 0
        skipped = 0
        for wav_path in wav_paths:
            try:
                metadata = read_metadata(wav_path)
            except AudioError as exc:
                print(f"  SKIPPED {wav_path.name}: {exc}", file=sys.stderr)
                skipped += 1
                continue

            if project.audio_mode == AudioMode.RELATIVE:
                # Copy into the project's own audio/ folder so the
                # project remains self-contained (Section 2: "audio/
                # (symlinks or copies)"). Files already living there are
                # left in place rather than copied onto themselves.
                destination = project_paths.audio_dir / wav_path.name
                if destination.resolve() != wav_path.resolve():
                    shutil.copy2(wav_path, destination)
                stored_path = str(Path("audio") / wav_path.name)
            else:
                stored_path = str(wav_path.resolve())

            recording = Recording(
                id=uuid4(),
                project_id=project.id,
                filename=wav_path.name,
                file_path=stored_path,
                sha256=metadata.sha256,
                sample_rate=metadata.sample_rate,
                duration_s=metadata.duration_s,
                channel_count=metadata.channel_count,
                imported_at=datetime.now(timezone.utc),
                status=RecordingStatus.AVAILABLE,
            )
            recording_repo.add(recording)
            imported += 1
            print(
                f"  Imported {wav_path.name} "
                f"({metadata.duration_s:.2f}s, {metadata.sample_rate} Hz, "
                f"{metadata.channel_count} ch)"
            )

        print(f"Imported {imported} recording(s), {skipped} skipped.")
        return 0 if imported > 0 else 1
    finally:
        database.close()


def _cmd_detect(args: argparse.Namespace) -> int:
    root = Path(args.project)

    try:
        project, database = open_project(root)
    except CoreError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        recording_repo = SqliteRecordingRepository(database)
        recordings = list(recording_repo.list_for_project(project.id))
        if not recordings:
            print("No recordings in project; run `import-audio` first.", file=sys.stderr)
            return 1

        detector_cls = AVAILABLE_MODELS.get(args.model)
        if detector_cls is None:
            available = ", ".join(sorted(AVAILABLE_MODELS))
            print(f"Unknown model '{args.model}'. Available: {available}", file=sys.stderr)
            return 1
        model = detector_cls()

        result = run_detection(
            database=database,
            project_id=project.id,
            project_root=root,
            audio_mode=project.audio_mode,
            recording_ids=[r.id for r in recordings],
            model=model,
        )

        print(f"JobRun {result.job_run_id}: {result.status.value}")
        for recording_result in result.results:
            if recording_result.succeeded:
                print(
                    f"  {recording_result.recording_id}: "
                    f"{recording_result.call_count} call(s) -> CallSet {recording_result.callset_id}"
                )
            else:
                print(
                    f"  {recording_result.recording_id}: FAILED - {recording_result.error_summary}",
                    file=sys.stderr,
                )
        print(f"Total calls detected: {result.total_calls}")

        return 0 if result.status == JobStatus.COMPLETE else 1
    finally:
        database.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="usv-detector", description="USV Detector command-line interface"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_parser = subparsers.add_parser("create-project", help="Create a new project folder")
    create_parser.add_argument("--name", required=True, help="Project name")
    create_parser.add_argument("--path", required=True, help="Folder to create the project in")
    create_parser.add_argument(
        "--audio-mode",
        choices=["absolute", "relative"],
        default="relative",
        help="Whether Recording paths are stored absolute or relative to the project (default: relative)",
    )
    create_parser.add_argument("--description", default=None, help="Optional project description")
    create_parser.set_defaults(func=_cmd_create_project)

    import_parser = subparsers.add_parser(
        "import-audio", help="Import all .wav files from a folder into a project"
    )
    import_parser.add_argument("--project", required=True, help="Path to the project folder")
    import_parser.add_argument("--audio-dir", required=True, help="Folder containing .wav files")
    import_parser.set_defaults(func=_cmd_import_audio)

    detect_parser = subparsers.add_parser(
        "detect", help="Run detection on all recordings in a project"
    )
    detect_parser.add_argument("--project", required=True, help="Path to the project folder")
    detect_parser.add_argument(
        "--model",
        default="classical",
        choices=sorted(AVAILABLE_MODELS),
        help="Detector model to use (default: classical)",
    )
    detect_parser.set_defaults(func=_cmd_detect)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
