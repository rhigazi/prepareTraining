"""CLI zum Laden einer A28-Config und optionalen Erstellen eines isolierten Runs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from config import ConfigError, apply_overrides, config_json, load_config
from run_isolation import create_run_directory


EXPERIMENT_DIR = Path(__file__).resolve().parent
DEFAULT_RUNS_ROOT = EXPERIMENT_DIR / "runs"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        required=True,
        help="Pfad zu einer vollständigen JSON-Konfiguration.",
    )
    parser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="FELD=WERT",
        help="Config-Feld überschreiben; WERT ist JSON, Text darf unquoted sein.",
    )
    parser.add_argument(
        "--run-id",
        help="Eindeutige Lauf-ID; ohne Angabe wird kein Run-Verzeichnis angelegt.",
    )
    parser.add_argument(
        "--runs-root",
        type=Path,
        default=DEFAULT_RUNS_ROOT,
        help=(
            "Kanonischer Pfad unter runs/ dieses Codeversuchs; relative Pfade "
            "beziehen sich auf den Codeversuch."
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> dict:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        effective_config = apply_overrides(
            load_config(args.config),
            args.overrides,
        )
        run_path = None
        if args.run_id is not None:
            run_path = create_run_directory(
                args.runs_root,
                args.run_id,
                effective_config,
            )
    except (ConfigError, OSError, ValueError) as error:
        parser.error(str(error))

    if run_path is None:
        sys.stdout.write(config_json(effective_config))
    else:
        sys.stdout.write(json.dumps(
            {
                "run_path": str(run_path),
                "effective_config": effective_config,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n")
    return effective_config


if __name__ == "__main__":
    main()
