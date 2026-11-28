"""Gemeinsame Vorkehrungen für die RL-Charakterisierungstests (A13 / P0).

Die Tests importieren ``env`` direkt aus ``rl_trader``; die Pfade werden hier
explizit gesetzt, damit die Suite unabhängig vom Aufrufort läuft.
"""
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
RL_TRADER_DIR = TESTS_DIR.parent

for _pfad in (RL_TRADER_DIR, TESTS_DIR):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))
