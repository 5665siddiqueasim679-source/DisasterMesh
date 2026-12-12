"""Command-line entry point for DisasterMesh."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Sequence

from disastermesh.coordinator import DisasterMeshCoordinator


def _incident_argument(value: str) -> dict:
    path = Path(value)
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise argparse.ArgumentTypeError(f"Cannot read incident file: {exc}") from exc
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise argparse.ArgumentTypeError(
            "Incident must be a JSON object or a path to a JSON file"
        ) from exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Coordinate an emergency incident")
    parser.add_argument(
        "incident",
        type=_incident_argument,
        help="incident JSON object or path to a JSON file",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    report = DisasterMeshCoordinator().coordinate(args.incident)
    print(json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
