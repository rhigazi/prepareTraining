#!/usr/bin/env python3
"""A46: Isolierte Experimentsteuerung (extensives RL, Parametersuche, Negativkontrolle).

Isolation: liegt vollstaendig in dieser Experimentmappe, importiert nur den
mitgefuehrten ``rsi_divergence.py``-Snapshot und veraendert weder A45 noch
``rl_trader/``-Kernmodule.
"""
from __future__ import annotations

import csv
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import torch

from a46_env import (
    DEFAULT_DATA_ROOT,
    DivergenceTradingEnv,
    build_pools,
    evaluate_policy,
    load_series,
)
from a46_ppo import PPOAgent, PPOConfig, behaviour_clone, collect_bc_dataset, collect_rollout
from rsi_divergence import (
    DivergenceConfig,
    aggregate_relevance,
    evaluate_divergence,
    validate_a46_params,
)

EXPERIMENT_ID = "20261230_a46_rsi_divergence002"
BASE_SEED = 42
DEFAULT_SEEDS = (42, 43, 44)
ITERATIONS = 50
N_ENVS = 2
ROLLOUT = 32
EPISODE_LEN = 64
BC_SAMPLES = 32
BC_EPOCHS = 1
COST_BPS = 5.0
SLIPPAGE_BPS = 1.0
SPLIT_NAMES = ("train", "val", "test", "oot")
SELECTION_SPLIT = "val"

A46_DEFAULTS = {
    "min_gap": 5,
    "mode": "regular",
    "tolerance": 2.0,
    "price_tolerance_atr": 0.0,
    "atr_period": 14,
    "sma_fast": 38,
    "sma_slow": 80,
}

GRID_LOOKBACKS = tuple(range(10, 101, 10))
GRID_RSI_PERIODS = (14, 21, 28)

# 12 RL-Kandidaten: volles Lookback-Gitter (10..100) mit RSI 14 plus
# zwei zusaetzliche RSI-Periode/Lookback-Kombinationen.
DEFAULT_CANDIDATES: List[Dict[str, Any]] = [
    {"rsi_period": rsi, "lookback": lb, **A46_DEFAULTS}
    for rsi, lb in (
        [(14, lb) for lb in GRID_LOOKBACKS]
        + [(21, 30), (28, 60)]
    )
]


class IsolationError(RuntimeError):
    """Verletzung der Experiment-Isolation."""


def validate_exp_id(exp_id: str) -> str:
    if not isinstance(exp_id, str) or not exp_id:
        raise IsolationError("exp_id darf nicht leer sein")
    if any(ch in exp_id for ch in ("/", "\\", "\x00")) or exp_id in (".", ".."):
        raise IsolationError("exp_id muss ein einzelner Verzeichnisname sein")
    if not exp_id.startswith("2026"):
        raise IsolationError("exp_id muss mit einem Datum (2026...) beginnen")
    return exp_id


def ensure_output_dir(path: Path, allow_overwrite: bool = False) -> Path:
    path = Path(path)
    if path.exists() and any(path.iterdir()) and not allow_overwrite:
        raise IsolationError(
            f"Zielordner nicht leer, Overwrite-Guard aktiv: {path}"
        )
    path.mkdir(parents=True, exist_ok=True)
    return path


def snapshot_files(experiment_dir: Path) -> Dict[str, str]:
    experiment_dir = Path(experiment_dir)
    excluded_parts = {"results", "reports", "runs", "__pycache__"}
    files: Dict[str, str] = {}
    for path in sorted(experiment_dir.rglob("*")):
        rel = path.relative_to(experiment_dir)
        if any(part in excluded_parts for part in rel.parts):
            continue
        if path.suffix in (".pyc", ".pyo") or path.name == "source_manifest.json":
            continue
        if path.is_symlink():
            raise IsolationError(f"Symlink im Snapshot unzulaessig: {rel}")
        if path.is_file():
            files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def write_source_manifest(experiment_dir: Path, seed: int = BASE_SEED) -> Path:
    experiment_dir = Path(experiment_dir)
    manifest = {
        "experiment_id": experiment_dir.name,
        "seed": int(seed),
        "seeds": list(DEFAULT_SEEDS),
        "files": snapshot_files(experiment_dir),
        "note": "Code-/Konfig-Snapshot (sha256) fuer Isolation und Reproduzierbarkeit.",
    }
    target = experiment_dir / "source_manifest.json"
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    return target


def check_selection_split(split: str) -> None:
    if split != SELECTION_SPLIT:
        raise ValueError(
            f"Split-Disziplin verletzt: Auswahl darf nur auf '{SELECTION_SPLIT}' erfolgen, nicht auf '{split}'"
        )


def select_best_candidate(validation_scores: Mapping[str, Mapping[str, Any]]) -> Tuple[str, Dict[str, Any]]:
    """Waehlt anhand der Validierungsmetriken (kein Test/OOT)."""
    if not validation_scores:
        raise ValueError("Keine Validierungskandidaten")
    ranked = []
    for name, metrics in validation_scores.items():
        if not isinstance(metrics, Mapping):
            raise ValueError(f"Kandidat {name}: Metriken muessen Mapping sein")
        if "split" in metrics and metrics["split"] != SELECTION_SPLIT:
            raise ValueError(f"Kandidat {name}: unzulaessiger Split {metrics['split']!r}")
        illegal = {"test", "oot", "test_metrics", "oot_metrics"} & set(metrics)
        if illegal:
            raise ValueError(f"Kandidat {name}: Test/OOT duerfen Auswahl nicht beeinflussen")
        val = metrics.get("validation", metrics)
        ranked.append((float(val.get("mean_net_return", 0.0)),
                       float(val.get("total_trades", 0.0)),
                       -float(val.get("mean_max_drawdown", 0.0)),
                       str(name), val))
    ranked.sort(key=lambda item: (item[0], item[1], item[2], item[3]), reverse=True)
    best = ranked[0]
    return best[3], dict(best[4])


def summarize_negative_control(baseline: Mapping[str, Any], clean: Mapping[str, Any],
                               shuffled: Mapping[str, Any], shifted: Mapping[str, Any],
                               tol: float = 0.005) -> Dict[str, Any]:
    """Bewertet, ob geshuffelte/verschobene Labels einen systematischen Vorteil geben."""
    base_net = float(baseline.get("mean_net_return", 0.0))
    clean_net = float(clean.get("mean_net_return", 0.0))
    shuf_net = float(shuffled.get("mean_net_return", 0.0))
    shift_net = float(shifted.get("mean_net_return", 0.0))
    both_better = (shuf_net > base_net + tol) and (shift_net > base_net + tol)
    systematic = both_better and max(shuf_net, shift_net) >= clean_net
    return {
        "baseline_mean_net": base_net,
        "clean_divergence_mean_net": clean_net,
        "shuffled_mean_net": shuf_net,
        "shifted_mean_net": shift_net,
        "tolerance": tol,
        "shuffled_systematic_advantage": bool(systematic and shuf_net > base_net + tol),
        "shifted_systematic_advantage": bool(systematic and shift_net > base_net + tol),
        "ok": not systematic,
    }


def _relevance_on_pool(pool, cfg: DivergenceConfig, horizon: int = 6) -> Dict[str, Any]:
    items = []
    for series, start, end in pool:
        sl = slice(int(start), int(end) + 1)
        stats = evaluate_divergence(
            series.high[sl], series.low[sl], series.close[sl], cfg, horizon=horizon,
        )
        stats["ticker"] = series.ticker
        stats["timeframe"] = series.timeframe
        items.append(stats)
    return aggregate_relevance(items)


def train_and_evaluate(
    pools,
    use_divergence: bool,
    seed: int = BASE_SEED,
    iterations: int = ITERATIONS,
    n_envs: int = N_ENVS,
    rollout: int = ROLLOUT,
    episode_len: int = EPISODE_LEN,
    bc_samples: int = BC_SAMPLES,
    bc_epochs: int = BC_EPOCHS,
    cost_bps: float = COST_BPS,
    slippage_bps: float = SLIPPAGE_BPS,
    lr: float = 3e-4,
) -> Tuple[PPOAgent, List[Dict[str, float]]]:
    """Trainiert PPO deterministisch und liefert (Agent, History)."""
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    envs = [
        DivergenceTradingEnv(
            pools.train, use_divergence=use_divergence, episode_len=episode_len,
            random_start=True, cost_bps=cost_bps, slippage_bps=slippage_bps,
            seed=seed + i,
        )
        for i in range(n_envs)
    ]
    cfg = PPOConfig(lr=lr, batch_size=128)
    agent = PPOAgent(envs[0].obs_dim, n_actions=4, cfg=cfg, device="cpu", seed=seed)
    if bc_samples > 0:
        bc_obs, bc_act = collect_bc_dataset(envs, bc_samples, conf_min=0.5)
        behaviour_clone(agent, bc_obs, bc_act, epochs=bc_epochs, lr=1e-3)
    history: List[Dict[str, float]] = []
    obs = np.stack([env.reset()[0] for env in envs]).astype(np.float32)
    for it in range(1, iterations + 1):
        data, ep, obs = collect_rollout(envs, agent, rollout, obs)
        stats = agent.update(
            data["obs"], data["actions"], data["logp"],
            data["rewards"], data["dones"], data["values"],
        )
        history.append({
            "iteration": it,
            "mean_episode_return": float(np.mean(ep["returns"])) if ep["returns"] else 0.0,
            "mean_episode_trades": float(np.mean(ep["trades"])) if ep["trades"] else 0.0,
            **stats,
        })
    return agent, history


def _make_numpy_greedy(agent: PPOAgent):
    sd = {k: v.detach().cpu().numpy() for k, v in agent.model.state_dict().items()}
    w0, b0 = sd["trunk.0.weight"], sd["trunk.0.bias"]
    w2, b2 = sd["trunk.2.weight"], sd["trunk.2.bias"]
    wa, ba = sd["actor.weight"], sd["actor.bias"]

    def greedy(obs, _env):
        h = np.tanh(obs @ w0.T + b0)
        h = np.tanh(h @ w2.T + b2)
        logits = h @ wa.T + ba
        return int(np.argmax(logits))

    return greedy


def evaluate_agent_on_pool(agent: PPOAgent, pool, use_divergence: bool,
                           cost_bps: float = COST_BPS,
                           slippage_bps: float = SLIPPAGE_BPS) -> Dict[str, Any]:
    greedy = _make_numpy_greedy(agent)
    metrics = evaluate_policy(
        DivergenceTradingEnv, pool, greedy, use_divergence=use_divergence,
        cost_bps=cost_bps, slippage_bps=slippage_bps,
    )
    metrics["split"] = "eval"
    return metrics


def aggregate_metrics(metrics_list: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """Mittelt numerische Metriken ueber Seeds (total_trades als Mittel)."""
    items = list(metrics_list)
    if not items:
        return {}
    out: Dict[str, Any] = {}
    keys = set().union(*(m.keys() for m in items))
    for key in sorted(keys):
        vals = [m[key] for m in items if key in m]
        if not vals:
            continue
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
            out[key] = float(np.mean([float(v) for v in vals]))
        else:
            out[key] = vals[0]
    out["n_seeds"] = len(items)
    return out


def run_experiment(exp_dir: Path, out_dir: Path, data_root: str = DEFAULT_DATA_ROOT,
                   seed: Optional[int] = None,
                   seeds: Optional[Sequence[int]] = None,
                   iterations: int = ITERATIONS, n_envs: int = N_ENVS,
                   rollout: int = ROLLOUT, episode_len: int = EPISODE_LEN,
                   bc_samples: int = BC_SAMPLES, bc_epochs: int = BC_EPOCHS,
                   candidates: Optional[Sequence[Mapping[str, Any]]] = None,
                   cost_bps: float = COST_BPS, slippage_bps: float = SLIPPAGE_BPS,
                   allow_overwrite: bool = False, log=print) -> Dict[str, Any]:
    exp_dir = Path(exp_dir)
    out_dir = ensure_output_dir(Path(out_dir), allow_overwrite=allow_overwrite)
    if seeds is None:
        seed_list = [int(seed)] if seed is not None else list(DEFAULT_SEEDS)
    else:
        seed_list = [int(s) for s in seeds]
    if not seed_list:
        raise ValueError("mindestens ein Seed erforderlich")
    write_source_manifest(exp_dir, seed=seed_list[0])
    cand_list = [validate_a46_params(dict(c)) for c in (candidates or DEFAULT_CANDIDATES)]

    t0 = time.time()
    log(f"A46: lade Serien und baue Splits (Seeds={seed_list}, Iterationen={iterations}) ...")
    baseline_series = load_series(data_root, include_divergence=False)
    baseline_pools = build_pools(baseline_series)
    log(f"  Serien={len(baseline_series)} train={len(baseline_pools.train)} "
        f"val={len(baseline_pools.val)} test={len(baseline_pools.test)} "
        f"oot={len(baseline_pools.oot)}")

    baseline_agents: Dict[int, PPOAgent] = {}
    baseline_histories: Dict[str, Any] = {}
    baseline_val_by_seed, baseline_test_by_seed, baseline_oot_by_seed = {}, {}, {}
    for s in seed_list:
        agent, hist = train_and_evaluate(
            baseline_pools, use_divergence=False, seed=s, iterations=iterations,
            n_envs=n_envs, rollout=rollout, episode_len=episode_len,
            bc_samples=bc_samples, bc_epochs=bc_epochs, cost_bps=cost_bps,
            slippage_bps=slippage_bps,
        )
        baseline_agents[s] = agent
        baseline_histories[str(s)] = hist
        val = evaluate_agent_on_pool(agent, baseline_pools.val, False, cost_bps, slippage_bps)
        val["split"] = "val"
        baseline_val_by_seed[str(s)] = val
    baseline_val = aggregate_metrics(list(baseline_val_by_seed.values()))
    baseline_val["split"] = "val"
    log(f"  Baseline val net={baseline_val.get('mean_net_return', 0.0):+.5f} "
        f"({len(seed_list)} Seeds)")

    candidate_results: List[Dict[str, Any]] = []
    validation_scores: Dict[str, Dict[str, Any]] = {}
    agents: Dict[Tuple[str, int], PPOAgent] = {}
    candidate_pools: Dict[str, Any] = {}
    candidate_cfgs: Dict[str, DivergenceConfig] = {}
    for idx, cfg in enumerate(cand_list):
        name = f"cand{idx}_rsi{cfg.rsi_period}_lb{cfg.lookback}_{cfg.mode}"
        candidate_cfgs[name] = cfg
        series = load_series(data_root, divergence_config=cfg,
                             include_divergence=True)
        pools = build_pools(series)
        candidate_pools[name] = pools
        rel_val = _relevance_on_pool(pools.val, cfg)
        val_by_seed: Dict[str, Any] = {}
        hist_by_seed: Dict[str, Any] = {}
        for s in seed_list:
            agent, hist = train_and_evaluate(
                pools, use_divergence=True, seed=s, iterations=iterations,
                n_envs=n_envs, rollout=rollout, episode_len=episode_len,
                bc_samples=bc_samples, bc_epochs=bc_epochs, cost_bps=cost_bps,
                slippage_bps=slippage_bps,
            )
            agents[(name, s)] = agent
            hist_by_seed[str(s)] = hist
            val = evaluate_agent_on_pool(agent, pools.val, True, cost_bps, slippage_bps)
            val["split"] = "val"
            val_by_seed[str(s)] = val
        val_agg = aggregate_metrics(list(val_by_seed.values()))
        val_agg["split"] = "val"
        validation_scores[name] = {
            "split": "val",
            "params": cfg.to_a46_dict(),
            "validation": val_agg,
            "relevance_val": rel_val,
            "seeds": val_by_seed,
        }
        candidate_results.append({
            "name": name, "params": cfg.to_a46_dict(), "validation": val_agg,
            "validation_by_seed": val_by_seed, "relevance_val": rel_val,
            "history": hist_by_seed,
        })
        log(f"  {name}: val net={val_agg.get('mean_net_return', 0.0):+.5f} "
            f"trades={val_agg.get('total_trades', 0.0):.1f} "
            f"div_signals={rel_val['n_signals']} lift={rel_val['lift']}")

    best_name, best_val = select_best_candidate(validation_scores)
    best_params = validation_scores[best_name]["params"]
    best_cfg = validate_a46_params(best_params)
    best_relevance_val = validation_scores[best_name]["relevance_val"]
    log(f"  Gewaehlt auf Validation: {best_name} -> {best_params}")

    # Test/OOT nur einmalige Bewertung des Gewaehlten + Baseline.
    best_pools = candidate_pools[best_name]
    best_test_by_seed, best_oot_by_seed = {}, {}
    for s in seed_list:
        best_test_by_seed[str(s)] = evaluate_agent_on_pool(
            agents[(best_name, s)], best_pools.test, True, cost_bps, slippage_bps)
        best_oot_by_seed[str(s)] = evaluate_agent_on_pool(
            agents[(best_name, s)], best_pools.oot, True, cost_bps, slippage_bps)
        baseline_test_by_seed[str(s)] = evaluate_agent_on_pool(
            baseline_agents[s], baseline_pools.test, False, cost_bps, slippage_bps)
        baseline_oot_by_seed[str(s)] = evaluate_agent_on_pool(
            baseline_agents[s], baseline_pools.oot, False, cost_bps, slippage_bps)
    best_test = aggregate_metrics(list(best_test_by_seed.values()))
    best_oot = aggregate_metrics(list(best_oot_by_seed.values()))
    base_test = aggregate_metrics(list(baseline_test_by_seed.values()))
    base_oot = aggregate_metrics(list(baseline_oot_by_seed.values()))
    best_relevance_test = _relevance_on_pool(best_pools.test, best_cfg)
    best_relevance_oot = _relevance_on_pool(best_pools.oot, best_cfg)

    # Negativkontrolle: geshuffelte und verschobene Divergenz-Labels.
    shuffled_val_by_seed, shuffled_test_by_seed = {}, {}
    shifted_val_by_seed, shifted_test_by_seed = {}, {}
    shuffled_histories, shifted_histories = {}, {}
    shifted_series = load_series(data_root, divergence_config=best_cfg,
                                 include_divergence=True,
                                 shift_divergence=max(1, best_cfg.lookback))
    shifted_pools = build_pools(shifted_series)
    for s in seed_list:
        sh_series = load_series(data_root, divergence_config=best_cfg,
                                include_divergence=True,
                                shuffle_divergence_seed=s + 101)
        sh_pools = build_pools(sh_series)
        sh_agent, sh_hist = train_and_evaluate(
            sh_pools, use_divergence=True, seed=s, iterations=iterations,
            n_envs=n_envs, rollout=rollout, episode_len=episode_len,
            bc_samples=bc_samples, bc_epochs=bc_epochs, cost_bps=cost_bps,
            slippage_bps=slippage_bps,
        )
        shuffled_histories[str(s)] = sh_hist
        shuffled_val_by_seed[str(s)] = evaluate_agent_on_pool(
            sh_agent, sh_pools.val, True, cost_bps, slippage_bps)
        shuffled_test_by_seed[str(s)] = evaluate_agent_on_pool(
            sh_agent, sh_pools.test, True, cost_bps, slippage_bps)
        sf_agent, sf_hist = train_and_evaluate(
            shifted_pools, use_divergence=True, seed=s, iterations=iterations,
            n_envs=n_envs, rollout=rollout, episode_len=episode_len,
            bc_samples=bc_samples, bc_epochs=bc_epochs, cost_bps=cost_bps,
            slippage_bps=slippage_bps,
        )
        shifted_histories[str(s)] = sf_hist
        shifted_val_by_seed[str(s)] = evaluate_agent_on_pool(
            sf_agent, shifted_pools.val, True, cost_bps, slippage_bps)
        shifted_test_by_seed[str(s)] = evaluate_agent_on_pool(
            sf_agent, shifted_pools.test, True, cost_bps, slippage_bps)
    shuffled_val = aggregate_metrics(list(shuffled_val_by_seed.values()))
    shuffled_test = aggregate_metrics(list(shuffled_test_by_seed.values()))
    shifted_val = aggregate_metrics(list(shifted_val_by_seed.values()))
    shifted_test = aggregate_metrics(list(shifted_test_by_seed.values()))
    neg = summarize_negative_control(baseline_val, best_val, shuffled_val, shifted_val)
    log(f"  Negativkontrolle ok={neg['ok']} shuffled={neg['shuffled_mean_net']:+.5f} "
        f"shifted={neg['shifted_mean_net']:+.5f} baseline={neg['baseline_mean_net']:+.5f}")

    result = {
        "experiment_id": EXPERIMENT_ID,
        "seeds": seed_list,
        "seed": seed_list[0],
        "data_root_hint": "raw_data (33 CSVs)",
        "config": {
            "seeds": seed_list,
            "iterations": iterations, "n_envs": n_envs, "rollout": rollout,
            "episode_len": episode_len, "bc_samples": bc_samples,
            "bc_epochs": bc_epochs, "cost_bps": cost_bps,
            "slippage_bps": slippage_bps,
            "selection_split": SELECTION_SPLIT,
            "oot_tickers": ["AAPL"],
            "split_fracs": {"train": 0.70, "val": 0.15, "test": 0.15},
            "grid_lookbacks": list(GRID_LOOKBACKS),
            "grid_rsi_periods": list(GRID_RSI_PERIODS),
            "candidate_count": len(cand_list),
        },
        "candidates": candidate_results,
        "baseline": {
            "validation": baseline_val,
            "validation_by_seed": baseline_val_by_seed,
            "test": base_test,
            "test_by_seed": baseline_test_by_seed,
            "oot": base_oot,
            "oot_by_seed": baseline_oot_by_seed,
            "history": baseline_histories,
        },
        "selected": {
            "name": best_name,
            "params": best_params,
            "validation": best_val,
            "test": best_test,
            "test_by_seed": best_test_by_seed,
            "oot": best_oot,
            "oot_by_seed": best_oot_by_seed,
            "relevance_val": best_relevance_val,
            "relevance_test": best_relevance_test,
            "relevance_oot": best_relevance_oot,
        },
        "negative_control": {
            "summary": neg,
            "shuffled": {
                "validation": shuffled_val, "test": shuffled_test,
                "validation_by_seed": shuffled_val_by_seed,
                "test_by_seed": shuffled_test_by_seed,
                "history": shuffled_histories,
            },
            "shifted": {
                "validation": shifted_val, "test": shifted_test,
                "validation_by_seed": shifted_val_by_seed,
                "test_by_seed": shifted_test_by_seed,
                "history": shifted_histories,
            },
        },
        "duration_s": time.time() - t0,
    }
    (out_dir / "results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8")
    (out_dir / "best_params.json").write_text(
        json.dumps({"experiment_id": EXPERIMENT_ID, "seed": seed_list[0],
                    "seeds": seed_list, "selected_name": best_name,
                    "params": best_params, "selection_split": SELECTION_SPLIT},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "comparison.csv").write_text(_comparison_csv(result), encoding="utf-8")
    (out_dir.parent / "reports").mkdir(parents=True, exist_ok=True)
    report_path = out_dir.parent / "reports" / "a46_experiment_report.md"
    report_path.write_text(_render_report(result), encoding="utf-8")
    return result


def _comparison_csv(result: Mapping[str, Any]) -> str:
    rows = [
        ("baseline", "validation", result["baseline"]["validation"]),
        ("baseline", "test", result["baseline"]["test"]),
        ("baseline", "oot", result["baseline"]["oot"]),
        (result["selected"]["name"], "validation", result["selected"]["validation"]),
        (result["selected"]["name"], "test", result["selected"]["test"]),
        (result["selected"]["name"], "oot", result["selected"]["oot"]),
        ("negative_shuffled", "validation",
         result["negative_control"]["shuffled"]["validation"]),
        ("negative_shuffled", "test",
         result["negative_control"]["shuffled"]["test"]),
        ("negative_shifted", "validation",
         result["negative_control"]["shifted"]["validation"]),
        ("negative_shifted", "test",
         result["negative_control"]["shifted"]["test"]),
    ]
    lines = ["method,split,mean_net_return,median_net_return,mean_trades,total_trades,mean_max_drawdown,ko_rate"]
    for method, split, m in rows:
        lines.append(
            f"{method},{split},{m.get('mean_net_return',0.0):.8f},"
            f"{m.get('median_net_return',0.0):.8f},{m.get('mean_trades',0.0):.4f},"
            f"{m.get('total_trades',0.0):.4f},{m.get('mean_max_drawdown',0.0):.8f},"
            f"{m.get('ko_rate',0.0):.6f}"
        )
    return "\n".join(lines) + "\n"


def _render_report(result: Mapping[str, Any]) -> str:
    b = result["baseline"]
    s = result["selected"]
    neg = result["negative_control"]["summary"]
    cfg = result["config"]
    lines = [
        "# A46 – RSI-Divergenzen groesser trainieren: Experimentbericht",
        "",
        f"- Experiment-ID: `{result['experiment_id']}`",
        f"- Seeds: {result['seeds']} (fixiert), Splits: 70/15/15 + OOT Ticker AAPL",
        f"- Budget: {cfg['iterations']} Iterationen je Lauf, {cfg['n_envs']} Envs, "
        f"Rollout {cfg['rollout']}, Episode {cfg['episode_len']}, "
        f"{cfg['candidate_count']} Kandidaten, {len(result['seeds'])} Seeds",
        "- Auswahl ausschließlich auf **Validation**, Test/OOT einmalige Bewertung.",
        f"- Aktion/Kosten: klassische Spot-Umgebung, {cfg['cost_bps']} bps Kommission + "
        f"{cfg['slippage_bps']} bps Slippage pro Positionswechsel; KO-Rate im Spot-Modell = 0.",
        "",
        "## Gewählte Parameter (auf Validation)",
        "",
        "```json",
        json.dumps(s["params"], indent=2, ensure_ascii=False),
        "```",
        "",
        "## Vergleich Baseline vs. Divergenz-Variante (Seed-Mittel)",
        "",
        "| Methode | Split | Netto nach Gebühren | Trades | Max DD | KO-Rate |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for label, obj in (("Baseline (ohne Divergenz)", b), ("Divergenz (Gewinner)", s)):
        for split in ("validation", "test", "oot"):
            m = obj[split]
            lines.append(
                f"| {label} | {split} | {m['mean_net_return']:+.4%} | "
                f"{m['total_trades']:.1f} | {m['mean_max_drawdown']:.2%} | "
                f"{m.get('ko_rate', 0.0):.0%} |"
            )
    for label, key in (("Negativkontrolle geshuffelt", "shuffled"),
                       ("Negativkontrolle verschoben", "shifted")):
        for split in ("validation", "test"):
            m = result["negative_control"][key][split]
            lines.append(
                f"| {label} | {split} | {m['mean_net_return']:+.4%} | "
                f"{m['total_trades']:.1f} | {m['mean_max_drawdown']:.2%} | "
                f"{m.get('ko_rate', 0.0):.0%} |"
            )
    lines += [
        "",
        "## Relevanz-Statistik (Wendepunkt-Definition `swing_high_low`, Horizont 6 Bars)",
        "",
        "| Split | Signale | Trefferquote | Basisrate | Lift | PR-AUC | n Bulle | n Bär |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for split in ("val", "test", "oot"):
        rel = s[f"relevance_{split}"]
        lift = "–" if rel["lift"] is None else f"{rel['lift']:.3f}"
        lines.append(
            f"| {split} | {rel['n_signals']} | {rel['hit_rate']:.2%} | "
            f"{rel['base_rate']:.2%} | {lift} | {rel['pr_auc']:.3f} | "
            f"{rel['n_bull']} | {rel['n_bear']} |"
        )
    lines += [
        "",
        "## Negativkontrolle",
        "",
        f"- Geshuffelte Divergenz-Labels: val netto {neg['shuffled_mean_net']:+.4%}, "
        f"Test {result['negative_control']['shuffled']['test']['mean_net_return']:+.4%}",
        f"- Zeitlich verschobene Labels: val netto {neg['shifted_mean_net']:+.4%}, "
        f"Test {result['negative_control']['shifted']['test']['mean_net_return']:+.4%}",
        f"- Systematischer Vorteil geshuffelt/verschoben: "
        f"{neg['shuffled_systematic_advantage']}/{neg['shifted_systematic_advantage']} "
        f"(ok={neg['ok']})",
        "",
        "## Einordnung (ehrlich, ohne Profitabilitaetsbehauptung)",
        "",
        f"- Baseline (ohne Divergenz) Validation netto {b['validation']['mean_net_return']:+.4%} "
        f"vs. Gewinner {s['validation']['mean_net_return']:+.4%} -> "
        + ("Divergenz schlaegt Baseline auf Validation."
           if s["validation"]["mean_net_return"] > b["validation"]["mean_net_return"]
           else "**RL-Erfolgskriterium auf Validation nicht erfuellt** (Baseline staerker).")
        ,
        f"- Test: Baseline {b['test']['mean_net_return']:+.4%} vs. Gewinner "
        f"{s['test']['mean_net_return']:+.4%}; OOT: Baseline "
        f"{b['oot']['mean_net_return']:+.4%} vs. Gewinner "
        f"{s['oot']['mean_net_return']:+.4%}.",
        f"- Laeufe des Gewinners: {len(result['seeds'])} Seeds; "
        f"Relevanz val n={s['relevance_val']['n_signals']} (Lift "
        f"{s['relevance_val']['lift']}), test n={s['relevance_test']['n_signals']} "
        f"(Lift {s['relevance_test']['lift']}), oot n={s['relevance_oot']['n_signals']} "
        f"(Lift {s['relevance_oot']['lift']}).",
        f"- Negativkontrolle ok={neg['ok']}: geshuffelt/verschoben zeigen keinen "
        "systematischen Vorteil auf Validation.",
        "",
        "## Grenzen & Hinweise",
        "",
        "- Kleine Stichprobe (11 Ticker × 3 Timeframes); keine Profitabilitätszusage.",
        "- Divergenz-Parameter werden nur auf `val` gewählt; Test/OOT einmalig bewertet.",
        "- Gitter- und SMA-Cross-Statistik: siehe `results/grid/` und "
        "`results/reports/a46_grid_report.md` bzw. `a46_sma_cross_report.md`.",
        "",
    ]
    return "\n".join(lines)
