#!/usr/bin/env bash
# Installiert QMD (falls nötig) und richtet den projektlokalen Wissensindex ein.
#
# Aufruf:
#   bash tools/qmd_setup.sh [PROJEKT]
#
# Umgebungsvariablen:
#   QMD_SKIP_INSTALL=1   nur Konfiguration anlegen, nichts installieren
#   QMD_SKIP_EMBED=1     keine Embeddings erzeugen (nur FTS-Index)
#   QMD_BIN=PFAD         vorhandene QMD-CLI erzwingen
#
# QMD ist optional: Schlägt die Installation fehl (kein Node >= 22, kein Netz),
# wird die Konfiguration trotzdem vorbereitet und der Aufruf endet mit 0. Die
# Suche fällt dann auf `rg` zurück; ein erneuter Setup-Lauf holt QMD nach.
#
# Fehlt im Ziel `wissen/index.md`, wird nur eine Warnung ausgegeben, keine
# Konfiguration angelegt und mit 0 beendet (best-effort, QMD ist optional).
set -u

PROJEKT="${1:-$(pwd)}"
if [ ! -d "$PROJEKT" ]; then
  echo "Ziel nicht gefunden: $PROJEKT" >&2
  exit 1
fi
PROJEKT="$(cd "$PROJEKT" && pwd -P)"

WERKZEUG="$PROJEKT/tools/qmd_wissen.py"
if [ ! -f "$WERKZEUG" ]; then
  WERKZEUG="$PROJEKT/definitions/tools/qmd_wissen.py"
fi

info() { printf '  %s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*" >&2; }

mit_timeout() {
  if command -v timeout >/dev/null 2>&1; then
    timeout 600 "$@"
  else
    "$@"
  fi
}

node_major() {
  local major
  major="$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)"
  case "$major" in
    ''|*[!0-9]*) major=0 ;;
  esac
  printf '%s\n' "$major"
}

finde_qmd() {
  local kandidat
  if [ -n "${QMD_BIN:-}" ]; then
    if [ -x "$QMD_BIN" ]; then
      printf '%s\n' "$QMD_BIN"
      return 0
    fi
    kandidat="$(command -v "$QMD_BIN" 2>/dev/null || true)"
    if [ -n "$kandidat" ]; then
      printf '%s\n' "$kandidat"
      return 0
    fi
    return 1
  fi
  for kandidat in \
    "$PROJEKT/.qmd/qmd" \
    "$PROJEKT/.qmd/runtime/node_modules/.bin/qmd" \
    "$PROJEKT/tools/qmd-repo/node_modules/.bin/qmd" \
    "$HOME/.bun/bin/qmd"; do
    if [ -x "$kandidat" ]; then
      printf '%s\n' "$kandidat"
      return 0
    fi
  done
  command -v qmd 2>/dev/null || return 1
}

installiere_mit_npm() {
  command -v npm >/dev/null 2>&1 || return 1
  if [ "$(node_major)" -lt 22 ]; then
    warn "Node.js $(node_major) ist zu alt für QMD (benötigt >= 22)."
    return 1
  fi
  info "Installiere QMD global per npm ..."
  mit_timeout npm install -g --no-audit --no-fund @tobilu/qmd
}

installiere_mit_bun() {
  command -v bun >/dev/null 2>&1 || return 1
  info "Installiere QMD global per bun ..."
  mit_timeout bun install -g @tobilu/qmd || return 1
  export PATH="$HOME/.bun/bin:$PATH"
}

installiere_lokal() {
  command -v npm >/dev/null 2>&1 || return 1
  if [ "$(node_major)" -lt 22 ]; then
    return 1
  fi
  info "Installiere QMD projektlokal unter .qmd/runtime ..."
  mkdir -p "$PROJEKT/.qmd/runtime"
  mit_timeout npm install --prefix "$PROJEKT/.qmd/runtime" --no-audit --no-fund @tobilu/qmd
}

npx_fallback() {
  command -v npx >/dev/null 2>&1 || return 1
  if [ "$(node_major)" -lt 22 ]; then
    return 1
  fi
  info "Lege npx-Fallback .qmd/qmd an (QMD wird bei Bedarf geladen) ..."
  mkdir -p "$PROJEKT/.qmd"
  cat > "$PROJEKT/.qmd/qmd" <<'EOF'
#!/usr/bin/env bash
exec npx -y @tobilu/qmd "$@"
EOF
  chmod +x "$PROJEKT/.qmd/qmd"
  printf '%s\n' "$PROJEKT/.qmd/qmd"
}

if [ ! -f "$PROJEKT/wissen/index.md" ]; then
  warn "Keine Wissensdatenbank unter $PROJEKT/wissen/index.md — QMD-Einrichtung übersprungen."
  exit 0
fi

echo "→ QMD-Wissenssuche: $PROJEKT"

QMD="$(finde_qmd || true)"
if [ -z "$QMD" ]; then
  if [ "${QMD_SKIP_INSTALL:-0}" = "1" ] || [ -n "${PYTEST_CURRENT_TEST:-}" ]; then
    info "QMD nicht installiert — Installation übersprungen."
  else
    if installiere_mit_npm; then
      QMD="$(finde_qmd || true)"
    fi
    if [ -z "$QMD" ] && installiere_mit_bun; then
      QMD="$(finde_qmd || true)"
    fi
    if [ -z "$QMD" ] && installiere_lokal; then
      QMD="$(finde_qmd || true)"
    fi
    if [ -z "$QMD" ]; then
      QMD="$(npx_fallback || true)"
    fi
    if [ -z "$QMD" ]; then
      warn "QMD konnte nicht installiert werden (Node >= 22 und npm/bun erforderlich)."
    fi
  fi
fi

if [ -n "$QMD" ]; then
  ok "QMD: $QMD"
  export QMD_BIN="$QMD"
else
  warn "QMD-CLI fehlt — Suche nutzt vorerst den Fallback \`rg\`."
fi

if [ ! -f "$WERKZEUG" ]; then
  warn "Werkzeug fehlt: tools/qmd_wissen.py — Index kann nicht eingerichtet werden."
  exit 1
fi

EMBED_OPTION=""
if [ "${QMD_SKIP_EMBED:-0}" = "1" ] || [ -n "${PYTEST_CURRENT_TEST:-}" ]; then
  EMBED_OPTION="--no-embed"
fi

if python3 "$WERKZEUG" --projekt "$PROJEKT" setup $EMBED_OPTION; then
  ok "Wissensindex vorbereitet (.qmd/index.yml)."
else
  warn "Wissensindex konnte nicht vollständig aufgebaut werden."
fi

exit 0
