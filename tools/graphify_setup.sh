#!/usr/bin/env bash
# Baut den projektlokalen Code-Graphen (Graphify) — best effort und idempotent.
#
# Aufruf:
#   bash tools/graphify_setup.sh [PROJEKT] [--update] [--force]
#
# Umgebungsvariablen:
#   GRAPHIFY_BIN=PFAD     vorhandene Graphify-CLI erzwingen
#   GRAPHIFY_SKIP=1       weder installieren noch bauen
#   GRAPHIFY_VERSION      gewünschte Version (nur Hinweistext, kein Pin)
#
# Ablauf: CLI finden (bzw. per `uv tool install graphifyy` / `pipx install
# graphifyy` installieren). Gebaut wird nur, wenn `graphify-out/graph.json`
# fehlt oder `--force` gesetzt ist; `--update` aktualisiert inkrementell
# (`update .`, AST-only). Der Graph ist optional: Fehlt die CLI oder schlägt der
# Build fehl, endet das Skript mit 0 und die Code-Navigation nutzt den
# `rg`-Fallback.
#
# Kein Versions-Pin und kein `graphify install`: Der Skill liegt als Snapshot
# unter `definitions/skills/graphify/` und wird von `setup.sh` verteilt (E1).
set -u

PROJEKT=""
UPDATE=0
FORCE=0

for arg in "$@"; do
  case "$arg" in
    --update) UPDATE=1 ;;
    --force)  FORCE=1 ;;
    -*) echo "Unbekannte Option: $arg" >&2; exit 1 ;;
    *)  PROJEKT="$arg" ;;
  esac
done

PROJEKT="${PROJEKT:-$(pwd)}"
if [ ! -d "$PROJEKT" ]; then
  echo "Ziel nicht gefunden: $PROJEKT" >&2
  exit 2
fi
PROJEKT="$(cd "$PROJEKT" && pwd -P)"
GRAPH="$PROJEKT/graphify-out/graph.json"

info() { printf '  %s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*" >&2; }

mit_timeout() {
  if command -v timeout >/dev/null 2>&1; then
    timeout 300 "$@"
  else
    "$@"
  fi
}

# Reihenfolge aus E5: `uv tool install` legt die Binary nach ~/.local/bin, im
# Container ist das nicht im PATH — daher die festen Pfade nach `command -v`.
finde_graphify() {
  local kandidat
  if [ -n "${GRAPHIFY_BIN:-}" ]; then
    if [ -x "$GRAPHIFY_BIN" ]; then
      printf '%s\n' "$GRAPHIFY_BIN"
      return 0
    fi
    kandidat="$(command -v "$GRAPHIFY_BIN" 2>/dev/null || true)"
    if [ -n "$kandidat" ]; then
      printf '%s\n' "$kandidat"
      return 0
    fi
  fi
  for kandidat in \
    "$(command -v graphify 2>/dev/null || true)" \
    "$HOME/.local/bin/graphify" \
    "$HOME/.local/share/uv/tools/graphifyy/bin/graphify" \
    "$HOME/.local/pipx/venvs/graphifyy/bin/graphify"; do
    if [ -n "$kandidat" ] && [ -x "$kandidat" ]; then
      printf '%s\n' "$kandidat"
      return 0
    fi
  done
  return 1
}

installiere_mit_uv() {
  command -v uv >/dev/null 2>&1 || return 1
  info "Installiere Graphify per uv ..."
  mit_timeout uv tool install graphifyy
}

installiere_mit_pipx() {
  command -v pipx >/dev/null 2>&1 || return 1
  info "Installiere Graphify per pipx ..."
  mit_timeout pipx install graphifyy
}

baue_graphen() {
  local modus="$1" status=0
  info "Baue Code-Graph ($modus) ..."
  ( cd "$PROJEKT" && GRAPHIFY_BACKEND=none mit_timeout "$GRAPHIFY_CLI" "$modus" . --code-only )
  status=$?
  if [ "$status" -eq 0 ] && [ -f "$GRAPH" ]; then
    ok "Code-Graph gebaut: graphify-out/graph.json"
    return 0
  fi
  warn "Code-Graph konnte nicht gebaut werden (Exit $status) — Navigation nutzt vorerst \`rg\`."
  return 1
}

aktualisiere_graphen() {
  local status=0
  info "Aktualisiere Code-Graph (inkrementell) ..."
  ( cd "$PROJEKT" && GRAPHIFY_BACKEND=none mit_timeout "$GRAPHIFY_CLI" update . )
  status=$?
  if [ "$status" -eq 0 ]; then
    ok "Code-Graph aktualisiert: graphify-out/graph.json"
    return 0
  fi
  warn "Code-Graph konnte nicht aktualisiert werden (Exit $status) — Navigation nutzt vorerst \`rg\`."
  return 1
}

echo "→ Code-Graph (Graphify): $PROJEKT"

if [ "${GRAPHIFY_SKIP:-0}" = "1" ] || [ -n "${PYTEST_CURRENT_TEST:-}" ]; then
  info "Code-Graph übersprungen (GRAPHIFY_SKIP=1 / Testlauf)."
  exit 0
fi

if [ "$UPDATE" -eq 0 ] && [ "$FORCE" -eq 0 ] && [ -f "$GRAPH" ]; then
  ok "Code-Graph vorhanden: graphify-out/graph.json"
  exit 0
fi

GRAPHIFY_CLI="$(finde_graphify || true)"
if [ -z "$GRAPHIFY_CLI" ]; then
  if installiere_mit_uv || installiere_mit_pipx; then
    GRAPHIFY_CLI="$(finde_graphify || true)"
  fi
fi

if [ -z "$GRAPHIFY_CLI" ]; then
  warn "Graphify-CLI fehlt — Installation mit 'uv tool install graphifyy' (oder 'pipx install graphifyy')."
  warn "Code-Navigation nutzt vorerst den Fallback \`rg\`."
  exit 0
fi

ok "Graphify: $GRAPHIFY_CLI"

if [ "$UPDATE" -eq 1 ] && [ -f "$GRAPH" ]; then
  aktualisiere_graphen || true
else
  baue_graphen extract || true
fi

exit 0
