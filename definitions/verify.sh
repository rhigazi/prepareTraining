#!/usr/bin/env bash
# Verifiziert ein Projekt-Setup auf Vollständigkeit und Funktion.
# Nach einem Container-Neustart ausführen: bash definitions/verify.sh
#
# Aufruf: ./verify.sh [ZIELPROJEKT]   (Default: aktuelles Verzeichnis)
# Exit 0 = Setup vollständig; Exit 1 = Befunde vorhanden.
set -uo pipefail

TARGET="${1:-$(pwd)}"
[ -e "$TARGET" ] || { echo "Ziel nicht gefunden: $TARGET" >&2; exit 1; }
TARGET="$(cd "$TARGET" && pwd)"

FAIL=0
ok()   { echo "  ✓ $1"; }
warn() { echo "  ! $1"; }
bad()  { echo "  ✗ $1"; FAIL=1; }

echo "→ Prüfe Setup in: $TARGET"

echo "1) Projektdateien"
for f in AGENTS.md opencode.jsonc \
         tools/telegram_send.py tools/tests/test_telegram_send.py; do
  [ -e "$TARGET/$f" ] && ok "$f" || bad "$f fehlt"
done
# Regel-Details (A59): optional — ein fehlendes docs/agents/ ist eine Warnung,
# kein Befund (der Exit bleibt 0); setup.sh Abschnitt 1b legt die Dateien an.
DOCS_AGENTS="aufgaben-lebenszyklus.md tagesstart-sessions.md
wissen-und-code-navigation.md okf-pflege.md verteilung-und-spiegel.md"
for f in $DOCS_AGENTS; do
  [ -e "$TARGET/docs/agents/$f" ] && ok "docs/agents/$f" \
    || warn "docs/agents/$f fehlt — setup.sh nachlaufen lassen (Abschnitt 1b)"
done

# OKF-Wissensgerüst: nur mit `setup.sh --wissen` verteilt. Fehlt es, ist die
# generische „fehlt"-Meldung wenig hilfreich — daher ein eigener Hinweis.
WISSEN_DATEIEN="wissen/index.md wissen/features.md wissen/log.md
wissen/entscheidungen/log.md wissen/aufgaben/index.md
wissen/projekt/phasen.md wissen/projekt/konzept.md
wissen/projekt/technische-spec.md"
WISSEN_GESAMT=0
WISSEN_FEHLT=0
WISSEN_FEHLT_LISTE=""
for f in $WISSEN_DATEIEN; do
  WISSEN_GESAMT=$((WISSEN_GESAMT + 1))
  if [ -e "$TARGET/$f" ]; then
    ok "$f"
  else
    WISSEN_FEHLT=$((WISSEN_FEHLT + 1))
    WISSEN_FEHLT_LISTE="$WISSEN_FEHLT_LISTE${WISSEN_FEHLT_LISTE:+, }$f"
  fi
done
if [ "$WISSEN_FEHLT" -eq "$WISSEN_GESAMT" ]; then
  # Gar kein Gerüst: setup.sh --wissen legt alles neu an, nichts geht verloren.
  bad "OKF-Wissensgerüst fehlt ($WISSEN_FEHLT von $WISSEN_GESAMT Pflichtdateien): $WISSEN_FEHLT_LISTE"
  echo "    → Lösung: setup.sh --wissen ausführen — legt das Gerüst unter $TARGET/wissen/ an (vorhandene Dateien bleiben unangetastet)."
elif [ "$WISSEN_FEHLT" -gt 0 ]; then
  # Teilgerüst: setup.sh --wissen hilft hier nicht (Abschnitt 5 wird bei
  # vorhandenem wissen/index.md übersprungen; fehlt index.md, kopiert `cp -r`
  # die Vorlage über die vorhandenen Wissensdateien).
  bad "OKF-Wissensgerüst unvollständig ($WISSEN_FEHLT von $WISSEN_GESAMT Pflichtdateien fehlen): $WISSEN_FEHLT_LISTE"
  echo "    → Teilgerüst: vorhandene Wissensdateien bleiben erhalten — ergänze die fehlenden Dateien einzeln aus definitions/wissen-vorlage/."
  echo "      setup.sh --wissen allein hilft hier nicht: bei vorhandenem wissen/index.md wird Abschnitt 5 übersprungen (fehlende Datei bleibt fehlend); fehlt index.md, überschreibt es die vorhandenen Wissensdateien."
fi

echo "2) Subagenten"
for a in planner coder reviewer tester documenter; do
  [ -e "$TARGET/.opencode/agents/$a.md" ] && ok ".opencode/agents/$a.md" || bad ".opencode/agents/$a.md fehlt"
done

echo "3) Werkzeuge & Laufzeit"
if command -v python3 >/dev/null 2>&1; then
  ok "python3 $(python3 --version 2>&1 | cut -d' ' -f2)"
else
  bad "python3 fehlt"
fi
if python3 -m pytest --version >/dev/null 2>&1; then
  ok "pytest $(python3 -m pytest --version 2>&1 | head -1 | awk '{print $2}')"
else
  bad "pytest fehlt (setup.sh ausführen oder: python3 -m pip install pytest)"
fi

echo "4) Unit-Tests"
if [ -d "$TARGET/tools/tests" ] && python3 -m pytest "$TARGET/tools/tests/" -q >/dev/null 2>&1; then
  ok "Test-Suite bestanden"
else
  bad "Test-Suite fehlgeschlagen oder nicht vorhanden"
fi

echo "5) CLI-Smoke"
python3 "$TARGET/tools/telegram_send.py" --help >/dev/null 2>&1 \
  && ok "--help → Exit 0" || bad "--help schlägt fehl"
if python3 "$TARGET/tools/telegram_send.py" >/dev/null 2>&1; then
  bad "ohne Argument sollte Exit != 0 sein"
else
  ok "ohne Argument → Exit 1"
fi

echo "6) Globale Umgebung (Hinweise)"
[ -e "$HOME/.agents/skills/okf-knowledge-base/SKILL.md" ] \
  && ok "Skill okf-knowledge-base" || warn "Skill okf-knowledge-base nicht installiert (setup.sh --global)"
[ -e "$HOME/.agents/skills/duckdb-docs/SKILL.md" ] \
  && ok "Skill duckdb-docs" || warn "Skill duckdb-docs nicht installiert (setup.sh --global)"
[ -e "$HOME/.config/opencode/agents/coder.md" ] \
  && ok "globale Subagenten" || warn "globale Subagenten nicht installiert (setup.sh --global)"
command -v moli >/dev/null 2>&1 && ok "moli Browser" || warn "moli nicht im PATH (optional, wird über setup.sh --global installiert)"

echo "7) App (app/ oder definitions/app/)"
FALLBACK=0
for f in server.py static/index.html tests; do
  if [ -e "$TARGET/app/$f" ]; then
    ok "app/$f"
  elif [ -e "$TARGET/definitions/app/$f" ]; then
    ok "definitions/app/$f"
    FALLBACK=1
  else
    bad "app/$f und definitions/app/$f fehlen"
  fi
done
[ "$FALLBACK" -eq 1 ] && warn "App unter definitions/app/ (Fallback) — verteilte Ziele führen sie unter app/"
if [ -d "$TARGET/app/tests" ]; then
  TESTS="$TARGET/app/tests"
elif [ -d "$TARGET/definitions/app/tests" ]; then
  TESTS="$TARGET/definitions/app/tests"
else
  TESTS=""
fi
if [ -z "$TESTS" ]; then
  bad "App-Test-Suite fehlgeschlagen oder nicht vorhanden"
elif python3 -m pytest "$TESTS/" -q >/dev/null 2>&1; then
  ok "App-Test-Suite bestanden"
else
  bad "App-Test-Suite fehlgeschlagen oder nicht vorhanden"
fi

echo "8) Wissenssuche (QMD, optional)"
# QMD ist eine Beschleunigung, keine Pflicht: fehlende Teile werden als Hinweis
# gemeldet, damit ein Setup ohne Node/Netz nicht rot wird. Der rg-Fallback bleibt.
if [ -f "$TARGET/tools/qmd_wissen.py" ]; then
  ok "tools/qmd_wissen.py"
  if [ -f "$TARGET/.qmd/index.yml" ]; then
    ok ".qmd/index.yml (projektlokaler Index)"
  else
    warn ".qmd/index.yml fehlt — 'bash tools/qmd_setup.sh \"$TARGET\"' ausführen"
  fi
  QMD_INFO="$(python3 "$TARGET/tools/qmd_wissen.py" --projekt "$TARGET" info 2>&1 || true)"
  if printf '%s\n' "$QMD_INFO" | grep -q '^QMD: *nicht installiert'; then
    warn "QMD-CLI nicht installiert (optional; Suche nutzt Fallback rg)"
  elif printf '%s\n' "$QMD_INFO" | grep -q '^QMD:'; then
    ok "QMD-CLI verfügbar"
  fi
else
  warn "tools/qmd_wissen.py fehlt (QMD-Wissenssuche nicht eingerichtet)"
fi
if [ -f "$TARGET/.opencode/skills/qmd-wissenssuche/SKILL.md" ]; then
  ok "Skill qmd-wissenssuche"
else
  warn "Skill qmd-wissenssuche fehlt (setup.sh ausführen)"
fi

echo "9) Code-Graph (Graphify, optional)"
# Optional wie QMD: nur ✓/! — ein fehlender Graph macht das Setup nicht rot.
GRAPHIFY_CLI=""
if [ -n "${GRAPHIFY_BIN:-}" ] && [ -x "${GRAPHIFY_BIN}" ]; then
  GRAPHIFY_CLI="$GRAPHIFY_BIN"
else
  GRAPHIFY_CLI="$(command -v graphify 2>/dev/null || true)"
  if [ -z "$GRAPHIFY_CLI" ]; then
    for kandidat in "$HOME/.local/bin/graphify" \
      "$HOME/.local/share/uv/tools/graphifyy/bin/graphify" \
      "$HOME/.local/pipx/venvs/graphifyy/bin/graphify"; do
      if [ -x "$kandidat" ]; then
        GRAPHIFY_CLI="$kandidat"
        break
      fi
    done
  fi
fi
GRAPHIFY_VERSION=""
if [ -n "$GRAPHIFY_CLI" ]; then
  GRAPHIFY_VERSION="$("$GRAPHIFY_CLI" --version 2>/dev/null | head -1)"
fi
if [ -n "$GRAPHIFY_VERSION" ]; then
  ok "graphify $GRAPHIFY_VERSION"
else
  warn "Graphify-CLI nicht installiert (optional; Code-Navigation nutzt Fallback rg) — 'uv tool install graphifyy' oder 'bash tools/graphify_setup.sh \"$TARGET\"'"
fi
if [ -f "$TARGET/graphify-out/graph.json" ]; then
  ok "graphify-out/graph.json (Code-Graph)"
else
  warn "graphify-out/graph.json fehlt — 'bash tools/graphify_setup.sh \"$TARGET\"' ausführen"
fi
if [ -f "$TARGET/.opencode/skills/graphify/SKILL.md" ]; then
  ok "Skill graphify"
else
  warn "Skill graphify fehlt (setup.sh ausführen)"
fi

echo ""
if [ "$FAIL" -eq 0 ]; then
  echo "✓ Setup vollständig und funktionsfähig."
else
  echo "✗ Setup unvollständig — siehe Befunde oben."
fi
exit "$FAIL"
