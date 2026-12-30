#!/usr/bin/env python3
"""A45 Hauptskript: isoliertes RL-Experiment mit/ohne Divergenz-Features."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from a45_experiment import BASE_SEED, EXPERIMENT_ID, run_experiment, validate_exp_id


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A45 RL-Experiment (isoliert)")
    parser.add_argument("--exp-dir", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--data-root", default=os.path.abspath(
        os.path.join(Path(__file__).resolve().parent, "..", "..", "..")))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--seed", type=int, default=BASE_SEED)
    parser.add_argument("--iterations", type=int, default=4)
    parser.add_argument("--n-envs", type=int, default=4)
    parser.add_argument("--rollout", type=int, default=64)
    parser.add_argument("--episode-len", type=int, default=128)
    parser.add_argument("--bc-samples", type=int, default=256)
    parser.add_argument("--bc-epochs", type=int, default=2)
    parser.add_argument("--allow-overwrite", action="store_true")
    args = parser.parse_args(argv)
    exp_dir = Path(args.exp_dir).resolve()
    validate_exp_id(exp_dir.name)
    out_dir = Path(args.out_dir) if args.out_dir else exp_dir / "results" / "run001"
    result = run_experiment(
        exp_dir, out_dir, data_root=args.data_root, seed=args.seed,
        iterations=args.iterations, n_envs=args.n_envs, rollout=args.rollout,
        episode_len=args.episode_len, bc_samples=args.bc_samples,
        bc_epochs=args.bc_epochs, allow_overwrite=args.allow_overwrite,
    )
    print(f"A45 fertig: {out_dir} (Dauer {result['duration_s']:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
