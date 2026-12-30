#!/usr/bin/env python3
"""A46 Hauptskript: isoliertes extensives RL-Experiment (3 Seeds, 50 Iterationen, 12 Kandidaten)."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from a46_experiment import (
    BASE_SEED,
    DEFAULT_SEEDS,
    EXPERIMENT_ID,
    run_experiment,
    validate_exp_id,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A46 RL-Experiment (isoliert)")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--data-root", default=os.path.abspath(
        os.path.join(Path(__file__).resolve().parent, "..", "..", "..")))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--seed", type=int, default=BASE_SEED)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(DEFAULT_SEEDS))
    parser.add_argument("--iterations", type=int, default=50)
    parser.add_argument("--n-envs", type=int, default=2)
    parser.add_argument("--rollout", type=int, default=32)
    parser.add_argument("--episode-len", type=int, default=64)
    parser.add_argument("--bc-samples", type=int, default=32)
    parser.add_argument("--bc-epochs", type=int, default=1)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(argv)
    exp_dir = Path(args.exp_dir).resolve()
    validate_exp_id(exp_dir.name)
    out_dir = Path(args.out_dir) if args.out_dir else exp_dir / "results" / "run001"
    result = run_experiment(
        exp_dir, out_dir, data_root=args.data_root, seeds=args.seeds,
        iterations=args.iterations, n_envs=args.n_envs, rollout=args.rollout,
        episode_len=args.episode_len, bc_samples=args.bc_samples,
        bc_epochs=args.bc_epochs, allow_overwrite=args.allow_overwrite,
    )
    print(f"A46 fertig: {out_dir} (Dauer {result['duration_s']:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
