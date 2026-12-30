#!/usr/bin/env python3
"""CLI: A49 Marktstruktur als Einstiegsbestaetigung im uebergeordneten Trend."""
from __future__ import annotations

import argparse
from pathlib import Path

from a49_experiment import DEFAULT_DATA_ROOT, EXPERIMENT_ID, run_experiment


def main() -> int:
    parser = argparse.ArgumentParser(
        description="A49 Marktstruktur Einstiegsbestaetigung (MTF) Experiment")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--data-root", default=DEFAULT_DATA_ROOT)
    parser.add_argument("--seeds", default="42,43,44")
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    result = run_experiment(
        Path(args.exp_dir), Path(args.out_dir), data_root=args.data_root,
        seeds=seeds, allow_overwrite=args.allow_overwrite,
    )
    print(f"{EXPERIMENT_ID}: {result['verdict']['verdict']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
