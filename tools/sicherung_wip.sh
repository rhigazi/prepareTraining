#!/usr/bin/env bash
# Datensicherung (Master): sichert den Arbeitsstand nach GitHub, ohne den
# Arbeitsbaum anzufassen.
#
#   1. committete Arbeit       -> Push des aktuellen Branches
#   2. uncommittete/untracked -> WIP-Snapshot (git stash create) auf
#                                refs/heads/sicherung/wip
#
# Ignorierte Dateien (.env, config.json, __pycache__) bleiben außen vor.
# Aufruf: bash tools/sicherung_wip.sh [--leise]
set -u

cd "$(dirname "$0")/.." || exit 1
LEISE="${1:-}"

branch=$(git rev-parse --abbrev-ref HEAD 2>/dev/null) || exit 1
stamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)
fehler=0

# 1) committete Arbeit sichern
if ! aus=$(git push origin "$branch" 2>&1); then
  fehler=1
  [ "$LEISE" = "--leise" ] || echo "$stamp FEHLER Push $branch: $aus"
fi

# 2) uncommittete Arbeit als WIP-Snapshot (Arbeitsbaum bleibt unverändert)
sha=$(git stash create "WIP-Sicherung $stamp" 2>/dev/null)
if [ -n "$sha" ]; then
  if ! aus=$(git push --force origin "$sha:refs/heads/sicherung/wip" 2>&1); then
    fehler=1
    echo "$stamp FEHLER WIP-Push: $aus"
  else
    [ "$LEISE" = "--leise" ] || echo "$stamp WIP $sha -> sicherung/wip"
  fi
else
  [ "$LEISE" = "--leise" ] || echo "$stamp keine uncommitteten Änderungen"
fi

[ "$fehler" -eq 0 ] && [ "$LEISE" = "--leise" ] || true
exit "$fehler"
