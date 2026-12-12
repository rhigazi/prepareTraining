#!/usr/bin/env python3
"""A32 P1: Berichtsgenerator (nur lesend, T4-T8 + Review W1-W3/K1-K4/H1/H3).

Liest ausschliesslich vorhandene ``rl_trader/runs/a32_*``-Artefakte
(``train_meta.json``, ``eval/eval_metrics.json``, ggf. ``eval_final/``)
sowie die uebergebene Registry (v1 mit ``<winprof>``-Platzhaltern oder
konkretisierte v2) und schreibt ``reports/a32_report.md`` +
``reports/a32_sweep.png`` (300 DPI) in den angegebenen Output-Pfad.
Fehlende unbedingte Laeufe erscheinen als ``missing: <run>`` mit
UNVOLLSTAENDIG-Banner im Kopf; bedingte/uebersprungene Namen und
aufgeloeste Platzhalter loesen fuer sich kein Banner aus.
Es werden keine Werte erfunden und keine Profitabilitaet behauptet.

Platzhalter-Regel (W1): Ein Registry-Name mit ``<winprof>`` wird gegen
die entdeckten Run-Verzeichnisse aufgeloest (Muster
``a32_c1_win_<profil>_<tf>_s<seed>_i100``). Findet sich ein passender
Lauf, gilt der konkrete Name als erwartet; sonst bleibt der Platzhalter
ausdruecklich unaufgeloest (Banner-Grund, aber kein erfundener Laufname).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
DEFAULT_RUNS_DIR = REPO_ROOT / "rl_trader" / "runs"
DEFAULT_REGISTRY = SCRIPT_DIR / "sweep_registry_a32.md"
DEFAULT_REPORTS_DIR = SCRIPT_DIR / "reports"

REPORT_NAME = "a32_report.md"
FIG_NAME = "a32_sweep.png"
DPI = 300

PANEL_TITLES = [
    "A BC-Stufen Val-Netto je TF (extern = A28-Anker)",
    "B Stake/Hebel Val-Netto",
    "C Reward Val-Netto",
    "D Fee vs. Gross (fee/gross n/a bei Gross 0)",
    "E Exit-Gruende Gewinner je TF (100 % gestapelt)",
    "F Cert-Verteilung nach Hebelwert + KO-Rate",
    "G Final Test vs. OOT AAPL/AMZN nur Gewinner",
]
LEVERAGE_VALUES = [22, 30, 60, 80]
TF_ORDER = {"1Hour": 0, "15Min": 1}
FULL_LEVERAGES = "22,30,60,80"

_RUN_TOKEN = re.compile(r"a32_(?:s1|s2|s3|s4|c1)_[A-Za-z0-9_<>\-]+|a32_smokeP2_ml4t_1h")
_ANCHOR_TOKEN = re.compile(r"a28t_[A-Za-z0-9_\-]+")
_SCREENING_RE = re.compile(r"^a32_(s1|s2|s3|s4)_")
_HLK_RE = re.compile(r"^a32_s3_hlk(?:0|x2)_")
_ANCHOR_ROW = re.compile(
    r"`v8b_(bc5k|ml4t)`\s*\((\d+)k\)\s*\|\s*"
    r"([+\-\u2212]?\d+(?:\.\d+)?)\s*%\s*\|[^|]*\|[^|]*\|[^|]*\|\s*(\d+)\s*\|")

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    MATPLOTLIB_ERROR = None
except Exception as exc:  # Import-Guard: MD trotzdem erzeugen
    plt = None
    MATPLOTLIB_ERROR = type(exc).__name__


# ---------------------------------------------------------------------------
# Kennzahlen-Helfer (T4/T5)
# ---------------------------------------------------------------------------

def fee_gross_label(gross, fees) -> str:
    """MD-/Panel-Anzeige fuer Fee/Gross (T4/H1).

    Bei ``gross == 0`` (``|gross| <= 1e-9``) ist das Verhaeltnis nicht
    aussagefaehig und wird immer als ``n/a`` ausgewiesen - unabhaengig
    davon, ob Gebuehren angefallen sind (``gross=fees=0`` eingeschlossen).
    Sonst gilt ``fees / |gross|`` (auch bei negativem Gross, H1).
    """
    gross = float(gross or 0.0)
    fees = float(fees or 0.0)
    if abs(gross) <= 1e-9:
        return "n/a"
    return f"{fees / abs(gross):.4f}"


def aggregate_by_leverage(cert_stats) -> dict:
    """Cert-Zaehlung je HebelWERT aggregieren (T5), nicht je Index.

    Eintraege ohne ``leverage`` werden uebersprungen (als Luecke meldet
    sie ``compute_gaps``/K3, statt still 0 zu zaehlen).
    """
    out: dict[int, dict] = {}
    for stat in cert_stats or []:
        if not isinstance(stat, dict) or "leverage" not in stat:
            continue
        lev = int(round(float(stat["leverage"])))
        slot = out.setdefault(lev, {"trades": 0, "wins": 0, "kos": 0,
                                    "fees_usd": 0.0})
        slot["trades"] += int(stat.get("trades", 0) or 0)
        slot["wins"] += int(stat.get("wins", 0) or 0)
        slot["kos"] += int(stat.get("kos", 0) or 0)
        slot["fees_usd"] += float(stat.get("fees_usd", 0.0) or 0.0)
    return out


def exit_total(agg) -> int:
    """Summe der Exit-Zaehler eines Aggregats (Summenprobe zu trade_count)."""
    counts = (agg or {}).get("exit_reason_counts") or {}
    return int(sum(int(v or 0) for v in counts.values()))


def _pct(value) -> str:
    if value is None:
        return "n/a"
    return f"{float(value) * 100:+.2f} %"


def _num(value, digits=2) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.{digits}f}"


def _num_fehlt(value, digits=2) -> str:
    """Wie ``_num``, aber fehlende Werte explizit als ``n/a (fehlt)`` (K3)."""
    if value is None:
        return "n/a (fehlt)"
    return f"{float(value):.{digits}f}"


# ---------------------------------------------------------------------------
# Registry-Parsing: Erwartung, Platzhalter, bedingte Namen, Anker (W1/K2)
# ---------------------------------------------------------------------------

def parse_expected_runs(registry_text: str) -> list[str]:
    """Distinkte erwartete a32-Run-Namen in Registry-Reihenfolge."""
    seen: list[str] = []
    for match in _RUN_TOKEN.finditer(registry_text or ""):
        name = match.group(0)
        if name not in seen:
            seen.append(name)
    return seen


def parse_external_anchors(registry_text: str) -> list[str]:
    seen: list[str] = []
    for match in _ANCHOR_TOKEN.finditer(registry_text or ""):
        name = match.group(0)
        if name not in seen:
            seen.append(name)
    return seen


def parse_external_anchor_values(registry_text: str) -> list[dict]:
    """Externe A28-Ankerwerte aus Registry-Abschnitt 6 parsen (K2).

    Erwartetes Zeilenformat (echte Registry):
    ``| `v8b_bc5k` (5k) | +0.33 % | ... | 40 | ... |`` unter einer
    ``**1Hour**``- bzw. ``**15Min**``-Ueberschrift. Ergebnis je Zeile:
    ``{timeframe, bc_samples, val_return_pct, trades, run_name}``.
    Nicht parsebare Registry -> leere Liste (Luecke meldet der Aufrufer).
    """
    out: list[dict] = []
    timeframe = None
    for line in (registry_text or "").splitlines():
        if "**1Hour**" in line:
            timeframe = "1Hour"
            continue
        if "**15Min**" in line:
            timeframe = "15Min"
            continue
        match = _ANCHOR_ROW.search(line)
        if not match or timeframe is None:
            continue
        label, _k, val_text, trades_text = match.groups()
        bc_samples = int(_k) * 1000
        tf_suffix = "1h" if timeframe == "1Hour" else "15m"
        prefix = "bc5k" if label == "bc5k" else ""
        run_name = (f"a28t_v8b_{prefix}_ml4t_{tf_suffix}" if prefix
                    else f"a28t_v8b_ml4t_{tf_suffix}")
        out.append({
            "timeframe": timeframe,
            "bc_samples": bc_samples,
            "val_return_pct": float(val_text.replace("\u2212", "-")),
            "trades": int(trades_text),
            "run_name": run_name,
        })
    return out


FULL_SET = {22, 30, 60, 80}


def _parse_cert_set(value):
    """cert_leverages (CSV-String oder Liste) -> int-Menge oder None."""
    if value is None:
        return None
    if isinstance(value, str):
        parts = [p.strip() for p in value.split(",") if p.strip()]
        try:
            return {int(round(float(p))) for p in parts} or None
        except ValueError:
            return None
    if isinstance(value, (list, tuple)):
        try:
            return {int(round(float(v))) for v in value} or None
        except (TypeError, ValueError):
            return None
    return None


def _run_cert_set(run):
    cfg_set = _parse_cert_set((run.get("config") or {}).get("cert_leverages"))
    if cfg_set is not None:
        return cfg_set
    return _parse_cert_set((run.get("metrics") or {}).get("cert_leverages"))


def leverage_basis_by_tf(runs) -> dict:
    """Hebel*-Basis je TF aus bereits geladenen Runs (FIX1, deterministisch).

    Prioritaet je TF (massgeblich zuerst):
    1. S3-Basis-Laeufe der TF (Name ``_s3_``, ohne ``hlk``) -
       ``cert_leverages`` aus ``train_meta.config``;
    2. Fallback: S2-Stake-Laeufe (``_s2_stake``, tragen Hebel*);
    3. Fallback: uebrige S2-Laeufe der TF.
    Innerhalb einer Stufe gewinnt deterministisch der erste Lauf in
    Namensreihenfolge mit parsebarem cert-Set. TFs ohne Kandidaten
    fehlen im Ergebnis (= Basis unbestimmbar -> fail-closed unresolved).
    """
    def _tf_of(run):
        tf = run.get("timeframe")
        if tf in ("1Hour", "15Min"):
            return tf
        name = run.get("name", "")
        if "_1h_" in name or name.endswith("_1h"):
            return "1Hour"
        if "_15m_" in name or name.endswith("_15m"):
            return "15Min"
        return None

    def _tier(run):
        name = run.get("name", "")
        if "_s3_" in name and not _HLK_RE.match(name):
            return 1
        if "_s2_stake" in name:
            return 2
        if "_s2_" in name:
            return 3
        return None

    best: dict[str, tuple] = {}  # tf -> (tier, cert_set)
    for run in sorted(runs, key=lambda r: r.get("name", "")):
        tier = _tier(run)
        if tier is None:
            continue
        tf = _tf_of(run)
        cert_set = _run_cert_set(run)
        if tf is None or cert_set is None:
            continue
        current = best.get(tf)
        if current is None or tier < current[0]:
            best[tf] = (tier, cert_set)
    return {tf: cert_set for tf, (_tier_no, cert_set) in best.items()}


def hlk_status(name: str, basis_by_tf: dict):
    """hlk-Status je TF-Basis (FIX1).

    ``conditional`` (Basis vorhanden, nicht voll) / ``unconditional``
    (Basis voll {22,30,60,80} -> fehlend = missing) / ``unresolved``
    (Basis unbestimmbar -> fail-closed) / None (kein hlk-Name).
    """
    if not _HLK_RE.match(name):
        return None
    if "_1h_" in name or name.endswith("_1h"):
        tf = "1Hour"
    elif "_15m_" in name or name.endswith("_15m"):
        tf = "15Min"
    else:
        return "unresolved"
    basis = (basis_by_tf or {}).get(tf)
    if basis is None:
        return "unresolved"
    return "unconditional" if set(basis) == FULL_SET else "conditional"


def conditional_reason(name: str, basis_by_tf=None):
    """Bedingte Namen: Rueckgabe = Grund oder None.

    - S3-``hlk``: nur bedingt, wenn die Hebel*-Basis der TF vorhanden
      aber nicht voll ist (FIX1); bei voller Basis unbedingt (None),
      bei unbestimmbarer Basis unresolved (None, eigene Kategorie).
      Ohne Basis-Argument (Legacy-Anzeige) generischer Grund.
    - S4-``ml4t``: nur, falls Gewinner W auf ml4t eine neue Kombi ist
      -> bedingt, kein ``missing``.
    Alle anderen Namen sind unbedingt (fehlend = ``missing`` + Banner).
    """
    if _HLK_RE.match(name):
        if basis_by_tf is None:
            return ("bedingt/übersprungen (hlk nur bei voller Hebelmenge "
                    f"{FULL_LEVERAGES})")
        if hlk_status(name, basis_by_tf) != "conditional":
            return None
        tf = "1Hour" if ("_1h_" in name or name.endswith("_1h")) else "15Min"
        basis_csv = ",".join(str(v) for v in sorted(basis_by_tf.get(tf, [])))
        return ("bedingt/übersprungen (hlk nur bei voller Hebelmenge "
                f"{FULL_LEVERAGES}; Basis {tf}={basis_csv})")
    if name.startswith("a32_s4_win_ml4t_"):
        return "bedingt/übersprungen (S4-ml4t nur falls neue Kombi)"
    return None


def _is_placeholder(name: str) -> bool:
    return "<" in name


def _placeholder_match(template: str, discovered: list[str]) -> list[str]:
    pattern = "^" + re.escape(template).replace(
        "<winprof>", r"(?P<prof>.+)") + "$"
    regex = re.compile(pattern)
    return [d for d in discovered if regex.match(d)]


def resolve_expected(expected: list[str], discovered: list[str]):
    """Platzhalter gegen entdeckte Runs aufloesen (W1).

    Rueckgabe: (konkrete Erwartungsliste in Registry-Reihenfolge,
    unaufgeloeste Platzhalter-Templates).
    """
    concrete: list[str] = []
    unresolved: list[str] = []
    for name in expected:
        if _is_placeholder(name):
            matches = _placeholder_match(name, discovered)
            if matches:
                for found in matches:
                    if found not in concrete:
                        concrete.append(found)
            else:
                unresolved.append(name)
        elif name not in concrete:
            concrete.append(name)
    return concrete, unresolved


# ---------------------------------------------------------------------------
# Laden (nur a32_*-Artefakte + Registry); Ladefehler = benannte Luecke (K4)
# ---------------------------------------------------------------------------

def _load_json(path: Path, errors: list[str], label: str):
    """JSON einer Datei laden; Fehler werden als Luecke gesammelt (K4)."""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: {type(exc).__name__}: {exc}")
        return None


def load_run(runs_dir: Path, name: str):
    """Lade einen a32_*-Run. Rueckgabe: (run|None, Ladefehler-Liste).

    ``None`` heisst: weder Eval- noch Final-Metriken ladbar (Run fehlt
    oder Metriken sind korrupt; im korrupten Fall stehen die Fehler in
    der Liste). Ein korruptes ``train_meta.json`` laedt den Run trotzdem
    (fehlende Config-Felder -> ``n/a``/Pool-Ausschluss) mit Fehlerliste.
    """
    run_dir = Path(runs_dir) / name
    errors: list[str] = []
    meta = _load_json(run_dir / "train_meta.json", errors,
                      f"{name}: train_meta.json") or {}
    metrics = _load_json(run_dir / "eval" / "eval_metrics.json", errors,
                         f"{name}: eval/eval_metrics.json")
    final_metrics = _load_json(run_dir / "eval_final" / "eval_metrics.json",
                               errors, f"{name}: eval_final/eval_metrics.json")
    if metrics is None and final_metrics is None:
        return None, errors
    cfg = meta.get("config") or {}
    val_agg = None
    if metrics is not None:
        val_agg = (((metrics.get("splits") or {}).get("val") or {})
                   .get("aggregate") or {}).get("rl_agent")
    timeframes = (meta.get("timeframes")
                  or (metrics or {}).get("timeframes")
                  or (final_metrics or {}).get("timeframes") or [])
    return {
        "name": name,
        "meta": meta,
        "config": cfg,
        "metrics": metrics,
        "final_metrics": final_metrics,
        "val_agg": val_agg,
        "timeframe": timeframes[0] if timeframes else "unbekannt",
        "profile": cfg.get("profile")
                   or (meta.get("profiles") or ["unbekannt"])[0],
        "load_errors": errors,
    }, errors


def collect_runs(runs_dir: Path, expected: list[str]) -> dict:
    """Ist-Zustand: geladene Runs, missing, bedingt, unaufgeloest, Fehler.

    Zweipassig (FIX1): erst alle konkreten Erwartungen laden, dann die
    Hebel*-Basis je TF aus den geladenen Runs bestimmen und erst danach
    fehlende ``hlk``-Namen klassifizieren (voll -> ``missing``,
    Teilmenge -> ``conditional``, unbestimmbar -> ``unresolved``).
    Reihenfolge der geladenen Runs: konkrete Registry-Erwartung
    (Platzhalter aufgeloest, W1), danach entdeckte Zusatz-Laeufe.
    Ladefehler schlagen jede Bedingtheits-Einstufung (korrupter Lauf
    ist ``missing`` + Ladefehler, kein stiller Skip).
    """
    runs_dir = Path(runs_dir)
    discovered = (sorted(p.name for p in runs_dir.glob("a32_*") if p.is_dir())
                  if runs_dir.is_dir() else [])
    concrete, unresolved = resolve_expected(expected, discovered)
    unresolved = list(unresolved)
    load_errors: list[str] = []
    loaded: dict[str, dict] = {}
    absent_errors: dict[str, list] = {}

    for name in concrete:
        run, errors = load_run(runs_dir, name)
        load_errors.extend(errors)
        if run is not None:
            loaded[name] = run
        absent_errors[name] = errors
    extras: list[dict] = []
    for name in discovered:
        if name in concrete:
            continue
        run, errors = load_run(runs_dir, name)
        load_errors.extend(errors)
        if run is not None:
            extras.append(run)
            loaded[name] = run

    basis_by_tf = leverage_basis_by_tf(list(loaded.values()))
    runs: list[dict] = []
    missing: list[str] = []
    conditional: list[str] = []
    for name in concrete:
        if name in loaded:
            runs.append(loaded[name])
            continue
        if absent_errors.get(name):
            missing.append(name)
            continue
        if _HLK_RE.match(name):
            status = hlk_status(name, basis_by_tf)
            if status == "conditional":
                conditional.append(name)
            elif status == "unresolved":
                unresolved.append(name)
            else:  # unconditional: volle Basis, hlk fehlt -> missing
                missing.append(name)
            continue
        if conditional_reason(name):
            conditional.append(name)
        else:
            missing.append(name)
    runs.extend(extras)
    return {
        "runs": runs,
        "missing": missing,
        "conditional": conditional,
        "unresolved": unresolved,
        "load_errors": load_errors,
        "expected_concrete": concrete,
        "discovered": discovered,
        "leverage_basis": {tf: sorted(cert_set)
                           for tf, cert_set in basis_by_tf.items()},
    }


def load_runs(runs_dir: Path, expected: list[str]):
    """Kompatibilitaets-Rueckgabe: (runs, missing, load_errors)."""
    state = collect_runs(runs_dir, expected)
    return state["runs"], state["missing"], state["load_errors"]


# ---------------------------------------------------------------------------
# Gewinner-Pool (W2): nur Screening S1-S4, Seed 42, 60 Iterationen
# ---------------------------------------------------------------------------

def is_winner_pool(run) -> bool:
    """True, wenn der Lauf in den Gewinner-Pool gehoert (W2).

    Filter aus Namensstufe UND ``train_meta``: Name muss zu
    S1/S2/S3/S4 gehoeren (Smoke und alle ``_c1_``-Laeufe sind damit
    ausgeschlossen) **und** ``config.seed == 42`` sowie
    ``config.iterations == 60`` aus ``train_meta.json`` gelten.
    Fehlende Meta-Werte schliessen konservativ aus.
    """
    if not _SCREENING_RE.match(run.get("name", "") or ""):
        return False
    cfg = run.get("config") or {}
    meta = run.get("meta") or {}
    seed = cfg.get("seed", meta.get("seed"))
    iterations = cfg.get("iterations", meta.get("iterations"))
    return seed == 42 and iterations == 60


def is_flat(run) -> bool:
    """Flat-Gewinner-Kennzeichnung: Val-``trade_count == 0`` (W2)."""
    agg = run.get("val_agg") or {}
    return agg.get("trade_count") == 0


def select_winners(runs, expected_order=None):
    """Gewinner je TF nur aus dem Screening-Pool (W2), Tie-Breaks §2."""
    order = {n: i for i, n in enumerate(expected_order or [])}
    pool = [r for r in runs if is_winner_pool(r)]

    def key(run):
        agg = run.get("val_agg") or {}
        return (-float(agg.get("mean_return") or 0.0),
                float(agg.get("mean_max_drawdown") or 0.0),
                float(agg.get("ko_rate") or 0.0),
                order.get(run["name"], len(order)))

    winners = {}
    for run in pool:
        if run.get("val_agg") is None:
            continue
        tf = run["timeframe"]
        if tf not in winners or key(run) < key(winners[tf]):
            winners[tf] = run
    return winners


def _sort_runs(runs):
    return sorted(runs, key=lambda r: (TF_ORDER.get(r["timeframe"], 9),
                                       r["name"]))


def _missing_lines(names) -> list[str]:
    return [f"- missing: {n}" for n in names]


# ---------------------------------------------------------------------------
# Luecken (K1/K3/K2): Final-Vollstaendigkeit, Exit-Summe, cert_stats, Anker
# ---------------------------------------------------------------------------

_FINAL_WIN_RE = re.compile(r"^a32_c1_win_(?P<prof>.+)_(?P<tf>1h|15m)_s42_i100$")


def select_final_winners(runs, expected_order=None):
    """Final-Winner je TF: C1-Bestaetigungssieger Seed 42 (Runde 3).

    Getrennt vom Screening-Pool (W2): nur ``a32_c1_win_<profil>_<tf>_s42_i100``
    mit ``train_meta`` seed==42 / iterations==100 (Namensmuster und Meta,
    konservativ). Der ``<winprof>``-Platzhalter der Registry wird in
    ``collect_runs`` bereits gegen entdeckte C1-win-Laeufe aufgeloest,
    sodass konkrete Namen hier vorliegen. Bei mehreren Treffern je TF
    deterministisch nach Auswahlmetrik/Tie-Breaks wie beim Screening.
    """
    order = {n: i for i, n in enumerate(expected_order or [])}

    def _pool(run):
        match = _FINAL_WIN_RE.match(run.get("name", "") or "")
        if not match:
            return False
        cfg = run.get("config") or {}
        meta = run.get("meta") or {}
        return (cfg.get("seed", meta.get("seed")) == 42
                and cfg.get("iterations", meta.get("iterations")) == 100)

    def _key(run):
        agg = run.get("val_agg") or {}
        return (-float(agg.get("mean_return") or 0.0),
                float(agg.get("mean_max_drawdown") or 0.0),
                float(agg.get("ko_rate") or 0.0),
                order.get(run["name"], len(order)))

    winners = {}
    for run in runs:
        if not _pool(run):
            continue
        tf = run.get("timeframe")
        if tf not in ("1Hour", "15Min"):
            match = _FINAL_WIN_RE.match(run.get("name", ""))
            tf = "1Hour" if match and match.group("tf") == "1h" else "15Min"
        if tf not in winners or _key(run) < _key(winners[tf]):
            winners[tf] = run
    return winners


def final_gaps(final_winners, screening_winners=None, expected_names=()) -> list[str]:
    """K1 (Final-Pool=C1): fehlendes/gekapptes eval_final je TF benennen.

    Massgeblich ist allein der C1-Bestaetigungssieger (Seed 42); ein
    ``eval_final`` auf dem Screening-Sieger zaehlt nicht als Erfuellung
    und wird hier nicht als Final-Grundlage akzeptiert. TF-Universum:
    TFs mit Screening-/Final-Sieger oder mit C1-win-s42-Erwartung.
    Fehlender C1-win-Seed-42-Lauf -> benannte Luecke (fail-closed,
    kein Fallback auf den Screening-Sieger).
    """
    screening_winners = screening_winners or {}
    tfs = set(screening_winners) | set(final_winners or {})
    for name in expected_names or ():
        if "_c1_win_" in name and "_s42_i100" in name:
            if "_1h_s42_i100" in name:
                tfs.add("1Hour")
            elif "_15m_s42_i100" in name:
                tfs.add("15Min")
    suffix = {"1Hour": "1h", "15Min": "15m"}
    gaps: list[str] = []
    for tf in ("1Hour", "15Min"):
        if tf not in tfs:
            continue
        winner = (final_winners or {}).get(tf)
        if winner is None:
            sw = screening_winners.get(tf)
            hint = (f" (Screening-Sieger {sw['name']} zaehlt nicht als Final)"
                    if sw is not None else "")
            gaps.append(f"{tf}: C1-Bestaetigungssieger "
                        f"a32_c1_win_*_{suffix[tf]}_s42_i100 "
                        f"fehlt/nicht ladbar{hint}")
            continue
        final_metrics = winner.get("final_metrics")
        if final_metrics is None:
            gaps.append(f"{tf}: eval_final fehlt fuer "
                        f"C1-Bestaetigungssieger {winner['name']}")
            continue
        # PM-Entscheid 2026-12-12 (Entscheidungslog): test = 7 Pool-Ticker, oot = AAPL/AMZN; keine AAPL/AMZN-Forderung im test-Split.
        splits = final_metrics.get("splits") or {}
        for split_name in ("test", "oot"):
            split_data = splits.get(split_name)
            if split_data is None:
                gaps.append(f"{tf} {split_name}-Split fehlt in "
                            f"eval_final von {winner['name']}")
                continue
            agg = ((split_data.get("aggregate") or {}).get("rl_agent")
                   or {})
            if agg.get("mean_return") is None \
                    or agg.get("trade_count") is None:
                gaps.append(f"{tf} {split_name}-Aggregat fehlt in "
                            f"eval_final von {winner['name']}")
        oot_by_ticker = (((splits.get("oot") or {}).get("by_ticker") or {})
                         .get("rl_agent") or {})
        for ticker in ("AAPL", "AMZN"):
            agg = oot_by_ticker.get(ticker)
            if agg is None or agg.get("mean_return") is None:
                gaps.append(f"{tf} oot/{ticker} fehlt in "
                            f"eval_final von {winner['name']}")
        test_by_ticker = (((splits.get("test") or {}).get("by_ticker") or {})
                          .get("rl_agent") or {})
        if not test_by_ticker:
            gaps.append(f"{tf} test-by_ticker fehlt/leer in "
                        f"eval_final von {winner['name']}")
    return gaps


def compute_gaps(runs, winners, registry_text, expected_order=None) -> dict:
    """Alle benannten Luecken ausser missing/unresolved/Ladefehler."""
    fin = final_gaps(select_final_winners(runs, expected_order), winners,
                     expected_order or parse_expected_runs(registry_text))
    exit_gaps: list[str] = []
    cert_gaps: list[str] = []
    for run in _sort_runs(runs):
        agg = run.get("val_agg")
        if agg is None:
            continue
        trade_count = agg.get("trade_count")
        if trade_count is not None and exit_total(agg) != int(trade_count):
            exit_gaps.append(
                f"{run['name']}: Exit-Summe {exit_total(agg)}/"
                f"{int(trade_count)} ⚠ (Mismatch, Exit-Zaehler != trade_count)")
        stats = agg.get("cert_stats")
        if not isinstance(stats, list):
            cert_gaps.append(f"{run['name']}: cert_stats fehlt "
                             f"(n/a (fehlt))")
        elif any(not isinstance(s, dict) or "leverage" not in s
                 for s in stats):
            cert_gaps.append(f"{run['name']}: cert_stats-Eintrag ohne "
                             f"leverage (n/a (fehlt))")
    anchor_gaps: list[str] = []
    anchor_names = parse_external_anchors(registry_text)
    anchor_values = parse_external_anchor_values(registry_text)
    if anchor_names or anchor_values:
        # FIX2/K2: Erwartete Kombis aus der Registry-Struktur ableiten:
        # TF-Menge aus den Anker-Run-Namen (Fallback: TFs der Parsung),
        # BC-Stufen = verankerte Ankerstufen {5000, 20000} (Registry
        # §3/§6) vereint mit etwaigen weiteren geparsten Stufen.
        # Weniger als die erwarteten TF-×-BC-Kombis geparst -> benannte
        # Luecke + incomplete (keine still „vollstaendige" Teilmenge).
        expected_tfs: set[str] = set()
        for name in anchor_names:
            if "_1h" in name:
                expected_tfs.add("1Hour")
            if "_15m" in name:
                expected_tfs.add("15Min")
        if not expected_tfs:
            expected_tfs = {a["timeframe"] for a in anchor_values}
        expected_bcs = {5000, 20000} | {a["bc_samples"]
                                        for a in anchor_values}
        found = {(a["timeframe"], a["bc_samples"]) for a in anchor_values}
        expected = {(tf, bc) for tf in expected_tfs for bc in expected_bcs}
        missing_combos = sorted(
            expected - found,
            key=lambda c: (TF_ORDER.get(c[0], 9), c[1]))
        if missing_combos:
            details = ", ".join(f"{tf} bc={bc}"
                                for tf, bc in missing_combos)
            anchor_gaps.append(
                "externe A28-Anker unvollständig geparst: fehlend "
                f"{details} (erwartet TF-×-BC-Kombis aus Registry-"
                "Struktur; Werte n/a (fehlt))")
    return {"final": fin, "exit": exit_gaps, "cert": cert_gaps,
            "anchor": anchor_gaps}


def _all_gaps(gaps_map: dict) -> list[str]:
    return (gaps_map.get("final", []) + gaps_map.get("exit", [])
            + gaps_map.get("cert", []) + gaps_map.get("anchor", []))


# ---------------------------------------------------------------------------
# Grafiken (Panels A-G, feste Reihenfolge, 300 DPI)
# ---------------------------------------------------------------------------

def _val_pct(run):
    agg = run.get("val_agg") or {}
    value = agg.get("mean_return")
    return None if value is None else float(value) * 100.0


def _placeholder(ax, title, lines):
    ax.set_title(title, fontsize=10)
    ax.axis("off")
    ax.text(0.02, 0.95, "\n".join(lines), va="top", ha="left", fontsize=8)


def _bar_panel(ax, title, labels, values, ylabel="Val-Netto (%)"):
    ax.set_title(title, fontsize=10)
    if not labels:
        _placeholder(ax, title, ["keine Daten"])
        return
    ax.bar(range(len(labels)), values)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=7)
    ax.set_ylabel(ylabel)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.grid(True, axis="y", alpha=0.3)


def make_figure(runs, missing, external_anchors, fig_path: Path,
                expected_order=None, anchor_values=None) -> bool:
    if plt is None:
        return False
    fig_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(3, 3, figsize=(18, 13))
    flat = list(axes.flat)
    for extra in flat[7:]:
        extra.axis("off")

    # A: BC-Stufen je TF + externe Anker als eigene Marker (K2)
    ax = flat[0]
    ax.set_title(PANEL_TITLES[0], fontsize=10)
    plotted = False
    for tf in ("1Hour", "15Min"):
        pts = [(float((r["config"] or {}).get("bc_samples") or 0), _val_pct(r))
               for r in runs if r["timeframe"] == tf and _val_pct(r) is not None
               and "_s1_" in r["name"]]
        if pts:
            plotted = True
            pts.sort()
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o",
                    label=tf)
        extern_pts = [(float(a["bc_samples"]), float(a["val_return_pct"]))
                      for a in (anchor_values or [])
                      if a["timeframe"] == tf]
        if extern_pts:
            plotted = True
            ax.scatter([p[0] for p in extern_pts], [p[1] for p in extern_pts],
                       marker="X", s=90, label=f"extern {tf}")
    miss_a = [n for n in missing if "_s1_" in n]
    note = []
    if external_anchors:
        note.append("extern (A28-Anker): " + ", ".join(external_anchors))
    note += [f"missing: {n}" for n in miss_a]
    ax.text(0.02, 0.03, "\n".join(note), transform=ax.transAxes,
            fontsize=7, va="bottom")
    if plotted or note:
        ax.set_xlabel("bc_samples")
        ax.set_ylabel("Val-Netto (%)")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.grid(True, alpha=0.3)
        if plotted:
            ax.legend(fontsize=8)
    else:
        _placeholder(ax, PANEL_TITLES[0], ["keine Daten"])

    # B: Stake/Hebel
    sel = [r for r in runs if "_s2_" in r["name"] and _val_pct(r) is not None]
    _bar_panel(flat[1], PANEL_TITLES[1],
               [r["name"] for r in sel], [_val_pct(r) for r in sel])
    if not sel:
        _placeholder(flat[1], PANEL_TITLES[1],
                     [f"missing: {n}" for n in missing if "_s2_" in n]
                     or ["keine Daten"])

    # C: Reward-OFAT
    sel = [r for r in runs if "_s3_" in r["name"] and _val_pct(r) is not None]
    _bar_panel(flat[2], PANEL_TITLES[2],
               [r["name"] for r in sel], [_val_pct(r) for r in sel])
    if not sel:
        _placeholder(flat[2], PANEL_TITLES[2],
                     [f"missing: {n}" for n in missing if "_s3_" in n]
                     or ["keine Daten"])

    # D: Fee vs. Gross (Gross vorzeichenbehaftet, Gebuehren als Gegenbalken)
    ax = flat[3]
    ax.set_title(PANEL_TITLES[3], fontsize=10)
    sel = [r for r in _sort_runs(runs) if r.get("val_agg")]
    if sel:
        xs = range(len(sel))
        gross = [float(r["val_agg"].get("gross_pnl_usd") or 0.0) for r in sel]
        fees = [float(r["val_agg"].get("fees_usd") or 0.0) for r in sel]
        ax.bar([x - 0.2 for x in xs], gross, width=0.4, label="Gross")
        ax.bar([x + 0.2 for x in xs], [-f for f in fees], width=0.4,
               label="Gebuehren (negativ)")
        for x, r in zip(xs, sel):
            ax.text(x, max(gross[x], 0.0),
                    fee_gross_label(r["val_agg"].get("gross_pnl_usd"),
                                    r["val_agg"].get("fees_usd")),
                    ha="center", fontsize=7)
        ax.set_xticks(list(xs))
        ax.set_xticklabels([r["name"] for r in sel], rotation=30,
                           ha="right", fontsize=7)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.grid(True, axis="y", alpha=0.3)
        ax.legend(fontsize=8)
    else:
        _placeholder(ax, PANEL_TITLES[3],
                     [f"missing: {n}" for n in missing] or ["keine Daten"])

    # E: Exit-Gruende der Gewinner (nur Pool, W2) je TF, 100 % gestapelt
    ax = flat[4]
    ax.set_title(PANEL_TITLES[4], fontsize=10)
    winners = select_winners(runs, expected_order)
    win_runs = [winners[tf] for tf in ("1Hour", "15Min") if tf in winners]
    if win_runs:
        reasons = []
        for r in win_runs:
            for reason in (r["val_agg"].get("exit_reason_counts") or {}):
                if reason not in reasons:
                    reasons.append(reason)
        bottoms = [0.0] * len(win_runs)
        for reason in reasons:
            vals = []
            for r in win_runs:
                total = exit_total(r["val_agg"]) or 1
                vals.append(100.0 * float(
                    (r["val_agg"].get("exit_reason_counts") or {}).get(reason, 0))
                    / total)
            ax.barh(range(len(win_runs)), vals, left=bottoms, label=reason)
            bottoms = [b + v for b, v in zip(bottoms, vals)]
        ax.set_yticks(range(len(win_runs)))
        labels = []
        for r in win_runs:
            label = f"{r['timeframe']} {r['name']}"
            if is_flat(r):
                label += " [Flat]"
            labels.append(label)
        ax.set_yticklabels(labels, fontsize=7)
        ax.set_xlabel("Anteil (%)")
        if reasons:
            ax.legend(fontsize=7)
    else:
        _placeholder(ax, PANEL_TITLES[4],
                     [f"missing: {n}" for n in missing] or ["keine Daten"])

    # F: Cert-Verteilung nach Hebelwert + KO-Rate (gepoolt ueber Val)
    ax = flat[5]
    ax.set_title(PANEL_TITLES[5], fontsize=10)
    pooled: dict[int, dict] = {}
    for r in runs:
        agg = r.get("val_agg") or {}
        for lev, slot in aggregate_by_leverage(agg.get("cert_stats")).items():
            cur = pooled.setdefault(lev, {"trades": 0, "kos": 0})
            cur["trades"] += slot["trades"]
            cur["kos"] += slot["kos"]
    if pooled:
        vals = [pooled.get(lev, {"trades": 0})["trades"] for lev in LEVERAGE_VALUES]
        ax.bar(range(len(LEVERAGE_VALUES)), vals)
        ax.set_xticks(range(len(LEVERAGE_VALUES)))
        ax.set_xticklabels([str(v) for v in LEVERAGE_VALUES])
        ax.set_ylabel("Trades (Val, gepoolt)")
        total_trades = sum(pooled[v]["trades"] for v in pooled)
        total_kos = sum(pooled[v]["kos"] for v in pooled)
        ko_rate = (100.0 * total_kos / total_trades) if total_trades else 0.0
        ax.text(0.02, 0.95, f"KO-Rate gepoolt: {ko_rate:.2f} %",
                transform=ax.transAxes, va="top", fontsize=8)
    else:
        _placeholder(ax, PANEL_TITLES[5],
                     [f"missing: {n}" for n in missing] or ["keine Daten"])

    # G: Final Test vs. OOT, nur C1-Bestaetigungssieger (Seed 42), AAPL/AMZN
    ax = flat[6]
    ax.set_title(PANEL_TITLES[6], fontsize=10)
    final_winners = select_final_winners(runs, expected_order)
    bars_done = False
    for tf in ("1Hour", "15Min"):
        winner = final_winners.get(tf)
        if winner is None or winner.get("final_metrics") is None:
            continue
        splits = winner["final_metrics"].get("splits") or {}
        # Panel G: Split-Aggregate (test = Pool-Ticker, oot inkl. AAPL/AMZN);
        # Ticker-Details bleiben im MD (§8).
        for split_name in ("test", "oot"):
            agg = (((splits.get(split_name) or {}).get("aggregate") or {})
                   .get("rl_agent") or {})
            if agg.get("mean_return") is None:
                continue
            bars_done = True
            label = f"{tf} {split_name} Aggregat"
            ax.bar([label], [float(agg.get("mean_return") or 0.0) * 100.0])
    if bars_done:
        ax.set_ylabel("Final-Netto (%)")
        ax.tick_params(axis="x", labelrotation=30)
        for label in ax.get_xticklabels():
            label.set_ha("right")
            label.set_fontsize(7)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.grid(True, axis="y", alpha=0.3)
    else:
        lines = []
        suffix = {"1Hour": "1h", "15Min": "15m"}
        for tf in ("1Hour", "15Min"):
            winner = final_winners.get(tf)
            if winner is not None:
                if winner.get("final_metrics") is None:
                    lines.append(f"missing: {winner['name']}/eval_final")
            elif winners.get(tf) is not None:
                lines.append(f"missing: a32_c1_win_*_{suffix[tf]}_s42_i100"
                             f"/eval_final (C1-Bestaetigungssieger fehlt)")
        if not lines:
            lines = [f"missing: {n}" for n in missing] or ["keine Daten"]
        _placeholder(ax, PANEL_TITLES[6], lines)

    fig.suptitle("A32 Sweep - Panels A-G (Auswahl nur Validation, "
                 "keine Profitabilitaetsbehauptung)", fontsize=12)
    fig.text(0.5, 0.01,
             "Fehlende Laeufe sind als missing markiert; A28-Anker extern. "
             "Nur historische Simulation.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(fig_path, dpi=DPI)
    plt.close(fig)
    return True


# ---------------------------------------------------------------------------
# Report-Text (Abschnitte 1-10 + Anhang, §5 Bericht/Grafik-Plan)
# ---------------------------------------------------------------------------

def _hash_lines(registry_text: str) -> list[str]:
    lines = []
    for module in ("env.py", "train_rl.py", "eval_rl.py"):
        match = re.search(rf"{re.escape(module)}`?\s*\|\s*`([0-9a-f]{{64}})`",
                          registry_text or "")
        if match:
            lines.append(f"- `{module}` SHA-256 (Registry): `{match.group(1)}`")
    return lines


def _cert_csv(run) -> str:
    """cert_leverages als CSV wie in der Config ausgeben (H3)."""
    cfg = run.get("config") or {}
    certs = cfg.get("cert_leverages")
    if isinstance(certs, str) and certs:
        return certs
    metrics_certs = (run.get("metrics") or {}).get("cert_leverages")
    if isinstance(metrics_certs, (list, tuple)) and metrics_certs:
        parts = []
        for value in metrics_certs:
            fval = float(value)
            parts.append(str(int(fval)) if fval == int(fval) else str(fval))
        return ",".join(parts)
    return "n/a (fehlt)"


def build_report(runs, missing, registry_text, fig_ok=True,
                 registry_missing=False, conditional=(), unresolved=(),
                 load_errors=(), expected_concrete=None) -> str:
    expected = (list(expected_concrete) if expected_concrete is not None
                else parse_expected_runs(registry_text))
    winners = select_winners(runs, expected)
    final_winners = select_final_winners(runs, expected)
    gaps_map = compute_gaps(runs, winners, registry_text, expected)
    all_gaps = _all_gaps(gaps_map)
    incomplete = bool(missing or unresolved or load_errors or all_gaps
                      or registry_missing)
    externals = parse_external_anchors(registry_text)
    anchor_values = parse_external_anchor_values(registry_text)
    basis_by_tf = leverage_basis_by_tf(runs)
    ordered = _sort_runs(runs)
    lines: list[str] = []
    add = lines.append

    add("# A32: BC-Dosierung, Stake/Hebel, Reward - Sweep-Bericht")
    add("")
    add("## 1. Kopf")
    add("")
    if incomplete:
        add("**UNVOLLSTÄNDIG** - die folgenden Registry-Laeufe/Artefakte fehlen:")
        add("")
        if registry_missing:
            add("- missing: sweep_registry_a32.md")
        lines.extend(_missing_lines(missing))
        for name in unresolved:
            if _HLK_RE.match(name):
                add(f"- unresolved: {name} (hlk-Basis je TF unbestimmbar, "
                    f"fail-closed, kein erfundener Status)")
            else:
                add(f"- Platzhalter nicht aufgelöst: {name} "
                    f"(kein entdeckter passender Lauf, kein erfundener Name)")
        for err in load_errors:
            add(f"- Ladefehler: {err}")
        for gap in all_gaps:
            add(f"- Lücke: {gap}")
    else:
        add("Status: alle in der Registry gelisteten Laeufe liegen vor.")
    add("")
    if conditional:
        add("- bedingt/übersprungen (kein Fehlen, nicht banner-auslösend):")
        for name in conditional:
            add(f"  - {name} ({conditional_reason(name, basis_by_tf)})")
        add("")
    add("- Nur historische Simulation, keine Live-Orders.")
    add("- Auswahl ausschliesslich ueber Validation; Test/OOT nur final fuer Gewinner.")
    add("- Keine Profitabilitätsbehauptung; negative und flache Befunde werden berichtet.")
    add("")
    fig_label = fig_ok and plt is not None
    if fig_label:
        add(f"Grafik: `reports/{FIG_NAME}` (PNG, {DPI} DPI, Panels A-G).")
    else:
        add(f"**Offener Punkt: Grafik fehlt** ({FIG_NAME}, "
            f"Importfehler: {MATPLOTLIB_ERROR}).")
    add("")

    add("## 2. Methode")
    add("")
    add("Referenz R0 je TF (Profil `ml4t`): `--env ko --mid-mode v6 --mr-only "
        "--mid-target-exit --trade-fee 10 --position-size 200 "
        "--cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN "
        "--train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 "
        "--variant v8b --dd-penalty 0.10 --ko-penalty 0.05 "
        "--ko-event-penalty 0.5 --high-lev-ko-penalty 0.05`.")
    add("Auswahlmetrik: `splits.val.aggregate.rl_agent.mean_return` (greedy); "
        "Tie-Breaks: niedrigerer `mean_max_drawdown`, niedrigere `ko_rate`, "
        "Registry-Reihenfolge. Flat = `trade_count == 0` (Val-Aggregat). "
        "Gewinner-Pool (W2): nur Screening S1-S4 mit Seed 42 / 60 Iterationen "
        "aus train_meta (Namensstufe und Meta); Smoke und alle _c1_-Laeufe "
        "sind ausgeschlossen. Stop-Regeln und 6-h-Grenze: s. Registry.")
    add("Rollen getrennt: Screening-Gewinner (S1-S4, Seed 42, 60 Iter.) "
        "fuer Stufen/Auswahl (§7, Panel E); Final (Test/OOT, §8/Panel G) "
        "ausschliesslich C1-Bestaetigungssieger a32_c1_win_*_s42_i100 "
        "(100 Iter., Seed 42).")
    add("")
    hashes = _hash_lines(registry_text)
    if hashes:
        add("Hashes aus Registry übernommen (Live-Gegenprobe P8/T23):")
        lines.extend(hashes)
    else:
        add("Hashes aus Registry übernommen (Live-Gegenprobe P8/T23); "
            "Hashwerte s. Registry (Abschnitte 5/7 der Registry).")
    add("")
    add("Dateninventur und vollstaendige Flaglisten je Stufe: s. Registry "
        "(`sweep_registry_a32.md`).")
    add("")

    # 3 BC-Kurve (inkl. externer Ankerwerte, K2)
    add("## 3. BC-Kurve")
    add("")
    add("| Run | TF | bc_samples | Val-Netto | Trades |")
    add("|---|---|---:|---:|---:|")
    shown = False
    for r in ordered:
        if "_s1_" not in r["name"]:
            continue
        shown = True
        agg = r.get("val_agg") or {}
        add(f"| {r['name']} | {r['timeframe']} | "
            f"{(r['config'] or {}).get('bc_samples', 'n/a (fehlt)')} | "
            f"{_pct(agg.get('mean_return'))} | "
            f"{agg.get('trade_count', 'n/a (fehlt)')} |")
    if not shown:
        for n in missing:
            if "_s1_" in n:
                add(f"- missing: {n}")
        if not shown and not any("_s1_" in n for n in missing):
            add("- keine S1-Laeufe geladen.")
    add("")
    add("Externe A28-Anker (extern, nicht neu gelaufen):")
    add("")
    if anchor_values:
        add("| Run (extern) | TF | bc_samples | Val-Netto | Trades |")
        add("|---|---|---:|---:|---:|")
        for anchor in anchor_values:
            add(f"| {anchor['run_name']} | {anchor['timeframe']} "
                f"(extern) | {anchor['bc_samples']} | "
                f"{anchor['val_return_pct']:+.2f} % | {anchor['trades']} |")
    elif externals:
        add("- Lücke: externe A28-Anker in Registry genannt, aber Werte "
            "(TF/bc_samples/Val-Netto/Trades) in Abschnitt 6 nicht "
            "parsebar (n/a (fehlt)).")
        for name in externals:
            add(f"- extern: {name} (Wert n/a (fehlt))")
    else:
        add("- keine externen Anker in der Registry gefunden.")
    add("")

    # 4 Stake/Hebel
    add("## 4. Stake/Hebel")
    add("")
    add("| Run | TF | position_size | cert_leverages | Val-Netto | Trades |")
    add("|---|---|---:|---|---:|---:|")
    shown = False
    for r in ordered:
        if "_s2_" not in r["name"]:
            continue
        shown = True
        agg = r.get("val_agg") or {}
        add(f"| {r['name']} | {r['timeframe']} | "
            f"{(r['config'] or {}).get('position_size', 'n/a (fehlt)')} | "
            f"{_cert_csv(r)} | "
            f"{_pct(agg.get('mean_return'))} | "
            f"{agg.get('trade_count', 'n/a (fehlt)')} |")
    if not shown:
        miss = [n for n in missing if "_s2_" in n]
        lines.extend(_missing_lines(miss) if miss
                     else ["- keine S2-Laeufe geladen."])
    add("")

    # 5 Reward
    add("## 5. Reward")
    add("")
    add("`trade_penalty`-Luecke: `--trade-penalty` ist im KO-Pfad ein stiller "
        "No-Op (nur classic-Zweig uebergibt ihn; `KOTradingEnv` ohne "
        "`trade_penalty`) - daher kein `trade_penalty`-OFAT unter `--env ko`.")
    add("")
    basis_parts = []
    for tf in ("1Hour", "15Min"):
        basis = basis_by_tf.get(tf)
        basis_parts.append(
            f"{tf}=" + (",".join(str(v) for v in sorted(basis))
                        if basis else "unbestimmbar"))
    add("hlk-Basis je TF (aus geladenen S3-Basis-Laeufen, Fallback S2; "
        "voll {22,30,60,80} -> hlk unbedingt, Teilmenge -> bedingt, "
        "unbestimmbar -> unresolved): " + "; ".join(basis_parts) + ".")
    add("")
    add("| Run | TF | dd_penalty | ko_penalty | ko_event_penalty | "
        "high_lev_ko_penalty | Val-Netto |")
    add("|---|---|---|---|---|---|---:|")
    shown = False
    for r in ordered:
        if "_s3_" not in r["name"]:
            continue
        shown = True
        agg = r.get("val_agg") or {}
        cfg = r["config"] or {}
        add(f"| {r['name']} | {r['timeframe']} | {cfg.get('dd_penalty', 'n/a (fehlt)')} "
            f"| {cfg.get('ko_penalty', 'n/a (fehlt)')} | "
            f"{cfg.get('ko_event_penalty', 'n/a (fehlt)')} | "
            f"{cfg.get('high_lev_ko_penalty', 'n/a (fehlt)')} | "
            f"{_pct(agg.get('mean_return'))} |")
    if not shown:
        miss = [n for n in missing if "_s3_" in n]
        lines.extend(_missing_lines(miss) if miss
                     else ["- keine S3-Laeufe geladen."])
    for name in conditional:
        if "_s3_" in name:
            add(f"- bedingt/übersprungen: {name} "
                f"({conditional_reason(name, basis_by_tf)})")
    for name in unresolved:
        if _HLK_RE.match(name):
            add(f"- unresolved: {name} (hlk-Basis je TF unbestimmbar, "
                f"fail-closed)")
    add("")

    # 6 Profilvergleich: nur S4 (W3)
    add("## 6. Profilvergleich")
    add("")
    add("| Run | TF | Profil | Val-Netto | Trades |")
    add("|---|---|---|---:|---:|")
    s4_runs = [r for r in ordered if "_s4_" in r["name"]]
    if s4_runs:
        for r in s4_runs:
            agg = r.get("val_agg") or {}
            add(f"| {r['name']} | {r['timeframe']} | {r['profile']} | "
                f"{_pct(agg.get('mean_return'))} | "
                f"{agg.get('trade_count', 'n/a (fehlt)')} |")
    else:
        miss = [n for n in missing if "_s4_" in n]
        lines.extend(_missing_lines(miss) if miss
                     else ["- keine S4-Laeufe geladen."])
        for name in conditional:
            if "_s4_" in name:
                add(f"- bedingt/übersprungen: {name} "
                    f"({conditional_reason(name, basis_by_tf)})")
    add("")

    # 7 Bestätigung
    add("## 7. Bestätigung")
    add("")
    c1 = [r for r in ordered if "_c1_" in r["name"]]
    if c1:
        add("| Run | TF | Seed | Val-Netto | Trades |")
        add("|---|---|---:|---:|---:|")
        for r in c1:
            agg = r.get("val_agg") or {}
            add(f"| {r['name']} | {r['timeframe']} | "
                f"{(r['config'] or {}).get('seed', 'n/a (fehlt)')} | "
                f"{_pct(agg.get('mean_return'))} | "
                f"{agg.get('trade_count', 'n/a (fehlt)')} |")
    else:
        miss = [n for n in missing if "_c1_" in n]
        lines.extend(_missing_lines(miss) if miss
                     else ["- keine Bestaetigungsläufe geladen."])
    for name in unresolved:
        if "_c1_" in name:
            add(f"- Platzhalter nicht aufgelöst: {name}")
    add("")

    # 8 Finale Test/OOT (K1: Luecken sauber vor der Tabelle benennen)
    add("## 8. Finale Test/OOT")
    add("")
    add("Final ausschliesslich auf dem C1-Bestaetigungssieger je TF "
        "(a32_c1_win_*_s42_i100, 100 Iterationen, Seed 42); der "
        "Screening-Sieger zaehlt nicht als Final. test = Aggregat der "
        "Pool-Ticker, oot = Aggregat sowie Ticker AAPL und AMZN getrennt "
        "aus `by_ticker`.")
    add("")
    for gap in gaps_map.get("final", []):
        add(f"- Lücke: {gap}")
    add("")
    add("| TF | Split | Ticker | Netto-Return | Trades |")
    add("|---|---|---|---:|---:|")
    any_final = False
    for tf in ("1Hour", "15Min"):
        winner = final_winners.get(tf)
        if winner is None or winner.get("final_metrics") is None:
            continue
        splits = winner["final_metrics"].get("splits") or {}
        # test = Pool-Ticker-Aggregat; oot = Aggregat + AAPL/AMZN getrennt.
        test_agg = (((splits.get("test") or {}).get("aggregate") or {})
                    .get("rl_agent") or {})
        if test_agg.get("mean_return") is not None:
            any_final = True
            add(f"| {tf} | test | Aggregat (Pool-Ticker) | "
                f"{_pct(test_agg.get('mean_return'))} | "
                f"{test_agg.get('trade_count', 'n/a (fehlt)')} |")
        oot_agg = (((splits.get("oot") or {}).get("aggregate") or {})
                   .get("rl_agent") or {})
        if oot_agg.get("mean_return") is not None:
            any_final = True
            add(f"| {tf} | oot | Aggregat | "
                f"{_pct(oot_agg.get('mean_return'))} | "
                f"{oot_agg.get('trade_count', 'n/a (fehlt)')} |")
        by_ticker = (((splits.get("oot") or {}).get("by_ticker") or {})
                     .get("rl_agent") or {})
        for ticker in ("AAPL", "AMZN"):
            agg = by_ticker.get(ticker)
            if agg is None or agg.get("mean_return") is None:
                continue  # als Luecke oben benannt (K1)
            any_final = True
            add(f"| {tf} | oot | {ticker} | "
                f"{_pct(agg.get('mean_return'))} | "
                f"{agg.get('trade_count', 'n/a (fehlt)')} |")
    if not any_final and not winners and not final_winners:
        lines.extend(_missing_lines(missing) or ["- kein Gewinner bestimmbar."])
    add("")
    for tf in ("1Hour", "15Min"):
        fw = final_winners.get(tf)
        sw = winners.get(tf)
        if sw is not None and (fw is None
                               or fw.get("final_metrics") is None):
            add(f"Hinweis {tf}: Screening-Sieger {sw['name']} ohne "
                f"Final-Erfüllung (eval_final auf dem Screening-Sieger "
                f"zählt nicht als Final).")
    if winners:
        parts = []
        for tf in ("1Hour", "15Min"):
            if tf not in winners:
                continue
            part = f"{tf}: {winners[tf]['name']}"
            if is_flat(winners[tf]):
                part += " [**Flat**, trade_count=0]"
            parts.append(part)
        add("Gewinner je TF (Validation, Pool S1-S4 Seed 42/60): "
            + "; ".join(parts))
        add("")
    if final_winners:
        parts = []
        for tf in ("1Hour", "15Min"):
            if tf not in final_winners:
                continue
            part = f"{tf}: {final_winners[tf]['name']}"
            if is_flat(final_winners[tf]):
                part += " [**Flat**, trade_count=0]"
            parts.append(part)
        add("Final (C1-Bestaetigungssieger, 100 Iter. Seed 42): "
            + "; ".join(parts))
        add("")

    # 9 Fee/Gross + Exit (K3: Mismatch ⚠, fehlende Felder n/a (fehlt))
    add("## 9. Fee/Gross + Exit")
    add("")
    add("| Run | TF | Trades | Gross ($) | Gebuehren ($) | Fee/Gross | "
        "Exit-Summe/Trades | KO-Rate |")
    add("|---|---:|---:|---:|---:|---|---:|---:|")
    for r in ordered:
        agg = r.get("val_agg") or {}
        trade_count = agg.get("trade_count")
        label = fee_gross_label(agg.get("gross_pnl_usd"), agg.get("fees_usd"))
        if trade_count is None:
            trades_disp = "n/a (fehlt)"
            exit_disp = "n/a (fehlt)"
        else:
            trades_disp = str(int(trade_count))
            total = exit_total(agg)
            exit_disp = (f"{total}/{int(trade_count)} ⚠"
                         if total != int(trade_count)
                         else f"{total}/{int(trade_count)}")
        ko_rate = agg.get("ko_rate")
        ko_disp = ("n/a (fehlt)" if ko_rate is None
                   else f"{float(ko_rate) * 100:.2f} %")
        add(f"| {r['name']} | {r['timeframe']} | {trades_disp} | "
            f"{_num_fehlt(agg.get('gross_pnl_usd'))} | "
            f"{_num_fehlt(agg.get('fees_usd'))} | "
            f"{label} | {exit_disp} | {ko_disp} |")
    if not ordered:
        lines.extend(_missing_lines(missing) or ["- keine Laeufe geladen."])
    add("")
    for gap in gaps_map.get("exit", []) + gaps_map.get("cert", []):
        add(f"- Lücke: {gap}")
    if gaps_map.get("exit") or gaps_map.get("cert"):
        add("")
    add("Cert-Aggregation nach Hebelwert (Val, ueber alle geladenen Laeufe):")
    add("")
    add("| Hebel | Trades | Wins | KOs | Gebuehren ($) |")
    add("|---:|---:|---:|---:|---:|")
    pooled: dict[int, dict] = {}
    has_valid_cert = False
    for r in ordered:
        agg = r.get("val_agg") or {}
        by_lev = aggregate_by_leverage(agg.get("cert_stats"))
        if by_lev:
            has_valid_cert = True
        for lev, slot in by_lev.items():
            cur = pooled.setdefault(lev, {"trades": 0, "wins": 0, "kos": 0,
                                           "fees_usd": 0.0})
            for key in ("trades", "wins", "kos", "fees_usd"):
                cur[key] += slot[key]
    if pooled and has_valid_cert:
        for lev in LEVERAGE_VALUES:
            slot = pooled.get(lev, {"trades": 0, "wins": 0, "kos": 0,
                                     "fees_usd": 0.0})
            add(f"| {lev} | {slot['trades']} | {slot['wins']} | {slot['kos']} "
                f"| {_num(slot['fees_usd'])} |")
    else:
        add("| - | n/a (fehlt) | n/a (fehlt) | n/a (fehlt) | n/a (fehlt) |")
    add("")

    # 10 Grenzen
    add("## 10. Grenzen")
    add("")
    add("- Keine Profitabilitätsbehauptung: Negative und flache (Flat-)Befunde "
        "bleiben sichtbar und werden nicht geglaettet.")
    add("- `trade_penalty`-Luecke: kein OFAT unter `--env ko` (s. Abschnitt 5).")
    add("- `high_lev_ko_penalty` wirkt nur ab Hebel >= 60; Stake-OFAT buendelt "
        "Oekonomie und Reward-Skala (`--reward-scale-usd`).")
    add("- Fehlende Artefakte sind als `missing: <run>` ausgewiesen; es werden "
        "keine Werte erfunden.")
    add("- Nur Validation wurde fuer die Auswahl im Screening verwendet; "
        "Test/OOT nur final fuer Gewinner (Abschnitt 8).")
    add("- Gewinner nur aus Screening-Pool S1-S4 (Seed 42, 60 Iterationen); "
        "Smoke und Bestaetigungsläufe sind ausgeschlossen; Flat-Gewinner "
        "werden explizit als Flat markiert.")
    add("")

    # Anhang
    add("## Anhang: Lauf-Registry")
    add("")
    add("| Run | Status |")
    add("|---|---|")
    loaded_names = {r["name"] for r in runs}
    conditional_set = set(conditional)
    listed = list(expected) + [r["name"] for r in ordered
                                if r["name"] not in expected]
    if listed or unresolved:
        for name in listed:
            if name in conditional_set:
                add(f"| {name} | bedingt/übersprungen "
                    f"({conditional_reason(name, basis_by_tf)}) |")
            elif name in loaded_names:
                add(f"| {name} | vorhanden |")
            else:
                add(f"| {name} | missing: {name} |")
        for name in unresolved:
            if _HLK_RE.match(name):
                add(f"| {name} | unresolved (hlk-Basis je TF "
                    f"unbestimmbar, fail-closed) |")
            else:
                add(f"| {name} | Platzhalter nicht aufgelöst "
                    f"(kein entdeckter Lauf) |")
    else:
        add("| - | keine Registry-Laeufe |")
    add("")
    add("Panels der Grafik (feste Reihenfolge): " + "; ".join(PANEL_TITLES) + ".")
    add("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Ablauf
# ---------------------------------------------------------------------------

def run_report(runs_dir, registry_path, reports_dir) -> dict:
    runs_dir = Path(runs_dir)
    registry_path = Path(registry_path)
    reports_dir = Path(reports_dir)
    registry_missing = not registry_path.is_file()
    registry_text = (registry_path.read_text(encoding="utf-8")
                     if not registry_missing else "")
    expected = parse_expected_runs(registry_text) if not registry_missing else []
    state = collect_runs(runs_dir, expected)
    runs = state["runs"]
    missing = state["missing"]
    conditional = state["conditional"]
    unresolved = state["unresolved"]
    load_errors = state["load_errors"]
    concrete = state["expected_concrete"]
    winners = select_winners(runs, concrete)
    gaps_map = compute_gaps(runs, winners, registry_text, concrete)
    all_gaps = _all_gaps(gaps_map)
    incomplete = bool(missing or unresolved or load_errors or all_gaps
                      or registry_missing)
    reports_dir.mkdir(parents=True, exist_ok=True)
    fig_path = reports_dir / FIG_NAME
    fig_ok = make_figure(runs, missing, parse_external_anchors(registry_text),
                         fig_path, expected_order=concrete,
                         anchor_values=parse_external_anchor_values(
                             registry_text))
    report_path = reports_dir / REPORT_NAME
    report_path.write_text(
        build_report(runs, missing, registry_text, fig_ok=fig_ok,
                     registry_missing=registry_missing,
                     conditional=conditional, unresolved=unresolved,
                     load_errors=load_errors, expected_concrete=concrete),
        encoding="utf-8")
    return {
        "report_path": report_path,
        "fig_path": fig_path,
        "fig_ok": fig_ok,
        "missing": missing,
        "conditional": conditional,
        "unresolved": unresolved,
        "load_errors": load_errors,
        "leverage_basis": state.get("leverage_basis", {}),
        "final_winners": {tf: r["name"] for tf, r in
                          select_final_winners(runs, concrete).items()},
        "gaps": all_gaps,
        "incomplete": incomplete,
        "runs": [r["name"] for r in runs],
        "panels": list(PANEL_TITLES),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="A32-Bericht (nur lesend)")
    parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--reports-dir", type=Path, default=DEFAULT_REPORTS_DIR)
    args = parser.parse_args(argv)
    result = run_report(args.runs_dir, args.registry, args.reports_dir)
    print(f"Report geschrieben: {result['report_path']}")
    if result["fig_ok"]:
        print(f"Grafik geschrieben: {result['fig_path']} ({DPI} DPI)")
    else:
        print("WARNUNG: matplotlib nicht verfuegbar - Grafik fehlt "
              "(offener Punkt im Report).", file=sys.stderr)
    if result["incomplete"]:
        print(f"UNVOLLSTAENDIG: {len(result['missing'])} fehlende Laeufe, "
              f"{len(result['gaps'])} Luecken, "
              f"{len(result['load_errors'])} Ladefehler: "
              + ", ".join(result["missing"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
