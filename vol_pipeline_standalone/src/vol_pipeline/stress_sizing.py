"""Reiner Stresstest-/Positionsgrößen-Rechner ohne I/O im Kern."""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from vol_pipeline import config_guard


@dataclass
class StressResult:
    zone: Literal["Normal", "Caution", "Halt"]
    sizing_factor: float
    cap_usd: float
    base_max_contracts: int
    allowed_contracts: int
    max_loss_pct: float
    breach: bool
    breach_reasons: list[str]


def _finite_number(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number")
    return number


def cap_usd(portfolio_value_usd: float, max_extreme_event_loss_pct: float) -> float:
    portfolio = _finite_number(portfolio_value_usd, "portfolio_value_usd")
    pct = _finite_number(max_extreme_event_loss_pct, "max_extreme_event_loss_pct")
    if portfolio <= 0.0:
        raise ValueError("portfolio_value_usd must be > 0")
    if not (0.0 < pct <= 1.0):
        raise ValueError("max_extreme_event_loss_pct must satisfy 0 < pct <= 1.0")
    return portfolio * pct / 100.0


def dd_zone(
    drawdown_pct: float,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
) -> tuple[str, float]:
    dd = _finite_number(drawdown_pct, "drawdown_pct")
    caution = _finite_number(caution_start_dd_pct, "caution_start_dd_pct")
    halt = _finite_number(halt_dd_pct, "halt_dd_pct")
    if caution < 0.0 or halt <= caution:
        raise ValueError("invalid drawdown thresholds")
    if dd < 0.0:
        dd = 0.0
    if dd < caution:
        return "Normal", 1.0
    if dd < halt:
        factor = (halt - dd) / (halt - caution)
        factor = min(1.0, max(0.0, factor))
        return "Caution", factor
    return "Halt", 0.0


def compute_stress_sizing(
    portfolio_value_usd: float,
    loss_per_contract_usd: float,
    max_extreme_event_loss_pct: float = 1.0,
    drawdown_pct: float = 0.0,
    requested_contracts: int | None = None,
    caution_start_dd_pct: float = 5.0,
    halt_dd_pct: float = 12.0,
) -> StressResult:
    capital_cap = cap_usd(portfolio_value_usd, max_extreme_event_loss_pct)
    loss_per_contract = _finite_number(loss_per_contract_usd, "loss_per_contract_usd")
    if loss_per_contract <= 0.0:
        raise ValueError("loss_per_contract_usd must be > 0")

    if requested_contracts is not None:
        if (
            isinstance(requested_contracts, bool)
            or not isinstance(requested_contracts, int)
            or requested_contracts < 0
        ):
            raise ValueError("requested_contracts must be a non-negative integer")

    zone, sizing_factor = dd_zone(
        drawdown_pct,
        caution_start_dd_pct=caution_start_dd_pct,
        halt_dd_pct=halt_dd_pct,
    )

    base_max_contracts = math.floor(capital_cap / loss_per_contract)
    while (
        base_max_contracts > 0
        and base_max_contracts * loss_per_contract >= capital_cap - 1e-12
    ):
        base_max_contracts -= 1

    if zone == "Halt":
        allowed_contracts = 0
    else:
        allowed_contracts = math.floor(base_max_contracts * sizing_factor)

    max_loss_pct = (
        allowed_contracts * loss_per_contract / portfolio_value_usd * 100.0
    )

    reasons: list[str] = []
    if zone == "Halt":
        reasons.append("HALT_THRESHOLD")
    if loss_per_contract >= capital_cap:
        reasons.append("SINGLE_CONTRACT_EXCEEDS_CAP")
    if requested_contracts is not None and (
        requested_contracts * loss_per_contract >= capital_cap
        or requested_contracts > allowed_contracts
    ):
        reasons.append("REQUESTED_EXCEEDS_ALLOWED")
    if max_loss_pct >= float(max_extreme_event_loss_pct):
        reasons.append("LOAD_AT_OR_ABOVE_CAP")

    breach_reasons = sorted(set(reasons))
    return StressResult(
        zone=zone,  # type: ignore[arg-type]
        sizing_factor=sizing_factor,
        cap_usd=capital_cap,
        base_max_contracts=base_max_contracts,
        allowed_contracts=allowed_contracts,
        max_loss_pct=max_loss_pct,
        breach=bool(breach_reasons),
        breach_reasons=breach_reasons,
    )


def stress_result_to_dict(result: StressResult) -> dict:
    return {
        "zone": result.zone,
        "sizing_factor": round(result.sizing_factor, 6),
        "cap_usd": round(result.cap_usd, 6),
        "base_max_contracts": int(result.base_max_contracts),
        "allowed_contracts": int(result.allowed_contracts),
        "max_loss_pct": round(result.max_loss_pct, 6),
        "breach": bool(result.breach),
        "breach_reasons": list(result.breach_reasons),
    }


def stress_exit_code(result: StressResult) -> int:
    return 20 if result.breach else 0


def _write_json(
    data: dict,
    path: Path,
    *,
    core_root: Path | None = None,
    extra_protected: list[Path] | None = None,
) -> None:
    target = config_guard.assert_writable_target(
        Path(path),
        core_root if core_root is not None else Path.cwd(),
        extra_protected=extra_protected,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(
            data,
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
        + "\n"
    )
    target.write_text(text, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vol_pipeline.stress_sizing",
        description="Berechne Positionsgrößen-Cap und Circuit-Breaker-Zone.",
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--drawdown-pct", type=float, default=0.0)
    parser.add_argument("--loss-per-contract", type=float)
    parser.add_argument("--requested-contracts", type=int)
    parser.add_argument("--json-out")
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    schema_candidate = config_path.parent / "orchestrator_config.schema.json"
    contract_candidate = config_path.parent / "scenario_contract.json"
    schema_path = (
        schema_candidate
        if schema_candidate.is_file()
        else config_guard.DEFAULT_CONFIG_DIR / "orchestrator_config.schema.json"
    )
    contract_path = (
        contract_candidate
        if contract_candidate.is_file()
        else config_guard.DEFAULT_CONFIG_DIR / "scenario_contract.json"
    )
    try:
        config = config_guard.load_config_checked(
            config_path, schema_path=schema_path, contract_path=contract_path
        )
    except config_guard.ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    stress_cfg = config.get("stress")
    if not isinstance(stress_cfg, dict):
        print("invalid stress config", file=sys.stderr)
        return 1

    loss_per_contract = (
        args.loss_per_contract
        if args.loss_per_contract is not None
        else stress_cfg.get("loss_per_contract_usd")
    )

    try:
        result = compute_stress_sizing(
            portfolio_value_usd=stress_cfg.get("portfolio_value_usd"),
            loss_per_contract_usd=loss_per_contract,
            max_extreme_event_loss_pct=stress_cfg.get(
                "max_extreme_event_loss_pct", 1.0
            ),
            drawdown_pct=args.drawdown_pct,
            requested_contracts=args.requested_contracts,
            caution_start_dd_pct=stress_cfg.get("caution_start_dd_pct", 5.0),
            halt_dd_pct=stress_cfg.get("halt_dd_pct", 12.0),
        )
    except (ValueError, TypeError):
        print("invalid stress sizing input", file=sys.stderr)
        return 1

    payload = stress_result_to_dict(result)
    if args.json_out:
        core_root, extra_protected = config_guard.write_guard_from_config(
            config, Path.cwd()
        )
        try:
            config_guard.assert_writable_target(
                Path(args.json_out),
                core_root,
                extra_protected=extra_protected,
            )
        except config_guard.WritableTargetError as exc:
            print(exc.public_message, file=sys.stderr)
            return 12
        try:
            _write_json(
                payload,
                Path(args.json_out),
                core_root=core_root,
                extra_protected=extra_protected,
            )
        except config_guard.WritableTargetError as exc:
            print(exc.public_message, file=sys.stderr)
            return 12
        except OSError:
            print("could not write stress json", file=sys.stderr)
            return 1
    print(json.dumps(payload, sort_keys=True, ensure_ascii=False))
    return stress_exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
