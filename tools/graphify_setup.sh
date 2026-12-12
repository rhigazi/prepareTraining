#!/usr/bin/env bash
# Installiert Graphify (falls nötig) und baut/aktualisiert den Code-Graphen.
#
# Aufruf:
#   bash tools/graphify_setup.sh [ZIEL] [--update] [--force]
#
# Optionen:
#   --update   aktualisiert einen vorhandenen Graphen inkrementell (`update .`)
#   --force    baut den Graphen neu, auch wenn er schon existiert
#
# Umgebungsvariablen:
#   GRAPHIFY_BIN    vorhandene Graphify-CLI erzwingen
#   GRAPHIFY_SKIP=1 Installation und Build überspringen
#
# Graphify ist optional und läuft best effort: Fehlt die CLI oder schlägt der
# Build fehl, endet der Aufruf mit 0 und die Code-Navigation fällt auf `rg`
# zurück. Der Graph wird nur gebaut, wenn er fehlt (Idempotenz), immer
# `--code-only` und mit `GRAPHIFY_BACKEND=none` (keine LLM-Credits, keine
# API-Keys). `graphify-out/` ist generiert und gitignored.
set -u

PROJEKT="$(pwd)"
UPDATE=0
FORCE=0

for arg in "$@"; do
  case "$arg" in
    --update) UPDATE=1 ;;
    --force)  FORCE=1 ;;
    -*) echo "Unbekannte Option: $arg" >&2; exit 2 ;;
    *)  PROJEKT="$arg" ;;
  esac
done

info() { printf '  %s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*" >&2; }

if [ ! -d "$PROJEKT" ]; then
  echo "Ziel nicht gefunden: $PROJEKT" >&2
  exit 2
fi
PROJEKT="$(cd "$PROJEKT" && pwd -P)"

if [ "${GRAPHIFY_SKIP:-0}" = "1" ] || [ -n "${PYTEST_CURRENT_TEST:-}" ]; then
  info "Graphify übersprungen (GRAPHIFY_SKIP/PYTEST_CURRENT_TEST gesetzt)."
  exit 0
fi

GRAPH="$PROJEKT/graphify-out/graph.json"

mit_timeout() {
  if command -v timeout >/dev/null 2>&1; then
    timeout 300 "$@"
  else
    "$@"
  fi
}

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
    return 1
  fi
  kandidat="$(command -v graphify 2>/dev/null || true)"
  if [ -n "$kandidat" ]; then
    printf '%s\n' "$kandidat"
    return 0
  fi
  for kandidat in \
    "$HOME/.local/bin/graphify" \
    "$HOME/.local/share/uv/tools/graphifyy/bin/graphify" \
    "$HOME/.local/pipx/venvs/graphifyy/bin/graphify"; do
    if [ -x "$kandidat" ]; then
      printf '%s\n' "$kandidat"
      return 0
    fi
  done
  return 1
}

installiere_graphify() {
  if command -v uv >/dev/null 2>&1; then
    info "Installiere Graphify per uv ..."
    if mit_timeout uv tool install graphifyy; then
      return 0
    fi
  fi
  if command -v pipx >/dev/null 2>&1; then
    info "Installiere Graphify per pipx ..."
    if mit_timeout pipx install graphifyy; then
      return 0
    fi
  fi
  return 1
}

echo "→ Graphify-Code-Graph: $PROJEKT"

CLI="$(finde_graphify || true)"
if [ -z "$CLI" ]; then
  installiere_graphify || true
  CLI="$(finde_graphify || true)"
fi
if [ -z "$CLI" ]; then
  warn "Graphify-CLI fehlt — Installation: uv tool install graphifyy (oder pipx install graphifyy)."
  warn "Ohne CLI bleibt die Code-Navigation beim rg-Fallback."
  exit 0
fi
ok "Graphify: $CLI"

if [ "$UPDATE" -eq 1 ] && [ -f "$GRAPH" ]; then
  info "Aktualisiere den Graphen inkrementell ..."
  if ( cd "$PROJEKT" && export GRAPHIFY_BACKEND=none && mit_timeout "$CLI" update . ); then
    ok "Graph aktuell: graphify-out/graph.json"
  else
    warn "Graph-Aktualisierung fehlgeschlagen (rg-Fallback bleibt nutzbar)."
  fi
  exit 0
fi

if [ -f "$GRAPH" ] && [ "$FORCE" -eq 0 ]; then
  info "Graph vorhanden: graphify-out/graph.json (--force baut neu)."
  exit 0
fi

info "Baue den Code-Graphen (--code-only, ohne LLM) ..."
if ( cd "$PROJEKT" && export GRAPHIFY_BACKEND=none && mit_timeout "$CLI" extract . --code-only ); then
  ok "Graph gebaut: graphify-out/graph.json"
else
  warn "Graph-Build fehlgeschlagen (rg-Fallback bleibt nutzbar)."
fi

exit 0
