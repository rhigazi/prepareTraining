#!/usr/bin/env bash
# Stellt die Arbeitsumgebung dieses Projekts nach einem Container-Reset wieder her.
#
# Aufruf:
#   bash tools/bootstrap.sh              Standard: FTS-Index, Code-Graph (falls Graph fehlt)
#   bash tools/bootstrap.sh --full       zusätzlich QMD-Embeddings und Graph-Neubau (--force)
#   bash tools/bootstrap.sh --dry-run    zeigt nur, was getan würde (nichts installieren/starten)
#   bash tools/bootstrap.sh --no-verify  überspringt die Abschlussprüfung (definitions/verify.sh)
#
# Installiert wird nur, was fehlt (idempotent, best effort): Python-Pakete,
# moli (geprüfte Checksumme), QMD (npm), Graphify (uv/pipx). Anschließend
# werden QMD-Index, Code-Graph und die globalen Skills/Agenten aufgefrischt und
# `definitions/verify.sh` ausgeführt. Alle Installationen landen projektlokal
# bzw. in $HOME; das Projekt selbst bleibt unverändert.
set -u

PROJEKT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
VOLL=0
DRY_RUN=0
MIT_VERIFY=1

for arg in "$@"; do
  case "$arg" in
    --full)      VOLL=1 ;;
    --dry-run)   DRY_RUN=1 ;;
    --no-verify) MIT_VERIFY=0 ;;
    -h|--help)
      sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *)
      echo "Unbekannte Option: $arg" >&2
      exit 2 ;;
  esac
done

MOLI_VERSION="v1.1.24"
MOLI_INSTALLER_URL="https://github.com/lexmount/moli/releases/download/${MOLI_VERSION}/moli-installer.sh"
MOLI_INSTALLER_SHA256="37fdd1d9c3e15ca5780c30a5792afd94c8cf26dc6d71c9274231bdc2fc062969"

info() { printf '  %s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*" >&2; }

tun() {  # $@ = Befehl; im Dry-Run nur anzeigen
  if [ "$DRY_RUN" -eq 1 ]; then
    info "[dry-run] $*"
    return 0
  fi
  "$@"
}

mit_timeout() {
  local sekunden="$1"
  shift
  if command -v timeout >/dev/null 2>&1; then
    timeout "$sekunden" "$@"
  else
    "$@"
  fi
}

verlinke() {  # $1 = Quelle, $2 = Zielname unter /usr/local/bin
  local quelle="$1" ziel="/usr/local/bin/$2"
  [ -e "$quelle" ] || return 1
  if [ -L "$ziel" ] && [ "$(readlink "$ziel")" = "$quelle" ]; then
    return 0
  fi
  if [ -w /usr/local/bin ]; then
    tun ln -sf "$quelle" "$ziel" && return 0
  fi
  warn "Kein Schreibrecht für /usr/local/bin — $2 bleibt unter $quelle"
  return 1
}

echo "→ Umgebung wiederherstellen: $PROJEKT"
[ "$DRY_RUN" -eq 1 ] && info "Dry-Run: es wird nichts installiert oder gestartet."

echo "1) Python-Pakete"
FEHLT=()
python3 -c "import flask" >/dev/null 2>&1 || FEHLT+=("flask")
python3 -c "import yaml"  >/dev/null 2>&1 || FEHLT+=("pyyaml")
python3 -c "import pytest" >/dev/null 2>&1 || FEHLT+=("pytest")
python3 -c "import webview" >/dev/null 2>&1 || FEHLT+=("pywebview")
if [ "${#FEHLT[@]}" -eq 0 ]; then
  ok "flask, pyyaml, pytest, pywebview vorhanden"
else
  info "Installiere: ${FEHLT[*]}"
  tun python3 -m pip install --quiet "${FEHLT[@]}" && ok "installiert: ${FEHLT[*]}" \
    || warn "pip-Installation fehlgeschlagen (${FEHLT[*]})"
fi

echo "2) moli (Browser für den tester)"
if command -v moli >/dev/null 2>&1; then
  ok "moli vorhanden ($(moli --version 2>/dev/null | head -1))"
else
  installer="$(mktemp)"
  if [ "$DRY_RUN" -eq 1 ]; then
    info "[dry-run] moli-Installer ${MOLI_VERSION} laden und prüfen (sha256)"
  elif curl --proto '=https' --tlsv1.2 -fsSL -o "$installer" "$MOLI_INSTALLER_URL"; then
    checksumme_ist="$(sha256sum "$installer" | awk '{print $1}')"
    if [ "$checksumme_ist" != "$MOLI_INSTALLER_SHA256" ]; then
      warn "moli-Installer-Checksumme weicht ab (erwartet $MOLI_INSTALLER_SHA256, ist $checksumme_ist)"
    elif sh "$installer"; then
      ok "moli installiert"
    else
      warn "moli-Installation fehlgeschlagen"
    fi
  else
    warn "moli-Installer konnte nicht geladen werden"
  fi
  rm -f "$installer"
  verlinke "$HOME/.local/bin/moli" moli && ok "moli im PATH (/usr/local/bin/moli)"
fi

echo "3) QMD (Wissenssuche)"
if command -v qmd >/dev/null 2>&1; then
  ok "QMD vorhanden ($(qmd --version 2>/dev/null | head -1))"
elif command -v npm >/dev/null 2>&1 && [ "$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)" -ge 22 ]; then
  tun mit_timeout 600 npm install -g --no-audit --no-fund @tobilu/qmd \
    && ok "QMD installiert" || warn "QMD-Installation fehlgeschlagen"
else
  warn "QMD: Node.js >= 22 mit npm erforderlich — Suche nutzt den rg-Fallback"
fi
if [ "$DRY_RUN" -eq 0 ] && command -v qmd >/dev/null 2>&1; then
  if [ "$VOLL" -eq 1 ]; then
    bash "$PROJEKT/tools/qmd_setup.sh" "$PROJEKT" && ok "QMD-Index inkl. Embeddings vorbereitet"
  else
    QMD_SKIP_EMBED=1 bash "$PROJEKT/tools/qmd_setup.sh" "$PROJEKT" \
      && ok "QMD-Index (FTS) vorbereitet — Embeddings mit --full"
  fi
else
  info "[dry-run] QMD-Index über tools/qmd_setup.sh vorbereiten"
fi

echo "4) Graphify (Code-Graph)"
if command -v graphify >/dev/null 2>&1; then
  ok "Graphify vorhanden ($(graphify --version 2>/dev/null | head -1))"
elif command -v uv >/dev/null 2>&1; then
  tun mit_timeout 600 uv tool install graphifyy && ok "Graphify per uv installiert" \
    || warn "uv-Installation fehlgeschlagen"
elif command -v pipx >/dev/null 2>&1; then
  tun mit_timeout 600 pipx install graphifyy && ok "Graphify per pipx installiert" \
    || warn "pipx-Installation fehlgeschlagen"
else
  warn "Graphify: uv oder pipx erforderlich (uv tool install graphifyy)"
fi
verlinke "$HOME/.local/bin/graphify" graphify && ok "graphify im PATH (/usr/local/bin/graphify)"
if [ "$DRY_RUN" -eq 0 ]; then
  if [ "$VOLL" -eq 1 ]; then
    bash "$PROJEKT/tools/graphify_setup.sh" "$PROJEKT" --force && ok "Code-Graph neu gebaut"
  else
    bash "$PROJEKT/tools/graphify_setup.sh" "$PROJEKT" && ok "Code-Graph bereit"
  fi
else
  info "[dry-run] Code-Graph über tools/graphify_setup.sh bauen/aktualisieren"
fi

echo "5) Globale Skills und Agenten (best effort)"
SKILL_ZIEL="$HOME/.agents/skills"
if [ -e "$SKILL_ZIEL/okf-knowledge-base/SKILL.md" ]; then
  ok "Skill okf-knowledge-base global vorhanden"
elif [ -e "/content/.agents/skills/okf-knowledge-base/SKILL.md" ]; then
  mkdir -p "$SKILL_ZIEL"
  tun cp -r "/content/.agents/skills/okf-knowledge-base" "$SKILL_ZIEL/" \
    && ok "Skill okf-knowledge-base aus /content/.agents kopiert"
elif command -v npx >/dev/null 2>&1; then
  ( cd "$HOME" && tun mit_timeout 240 npx -y skills add \
      https://github.com/inkeep/open-knowledge-skills --skill okf-knowledge-base ) \
    && ok "Skill okf-knowledge-base installiert" \
    || warn "okf-knowledge-base konnte nicht installiert werden (optional)"
else
  warn "npx fehlt — okf-knowledge-base nicht installiert (optional)"
fi

if [ -f "$PROJEKT/.opencode/agents/coder.md" ] && [ ! -e "$HOME/.config/opencode/agents/coder.md" ]; then
  mkdir -p "$HOME/.config/opencode/agents"
  tun cp "$PROJEKT"/.opencode/agents/*.md "$HOME/.config/opencode/agents/" \
    && ok "globale Subagenten installiert"
elif [ -e "$HOME/.config/opencode/agents/coder.md" ]; then
  ok "globale Subagenten vorhanden"
fi

echo "6) Abschlussprüfung"
if [ "$MIT_VERIFY" -eq 1 ] && [ "$DRY_RUN" -eq 0 ]; then
  bash "$PROJEKT/definitions/verify.sh" "$PROJEKT"
  exit $?
fi
info "[dry-run] definitions/verify.sh ausführen"
echo "✓ Fertig."
