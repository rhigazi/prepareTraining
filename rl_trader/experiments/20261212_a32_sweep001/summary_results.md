# A32 Sweep — Gesamtergebnis (P3–P7, experimenter)

Datum: 2026-12-12. Strikt sequenziell gefahren (keine parallelen Trainingsprozesse). Details je Stufe: `s1_bc_summary.md`, `s2_stake_hebel_summary.md`, `s3_reward_summary.md`, `s4_profil_summary.md`, `bestaetigung_summary.md`; je Lauf `exp_<runname>.md` (47 Stück) im Baum-Root dieses Verzeichnisses.

## Integrity / Gates

- Hash-Gegenproben (T2) zu Serienstart, vor S2, vor S3, vor S4, vor P7 und am Ende: **alle ok bytegleich** — `env.py 09e92f1b14197312f201a27c7d73ff22bb2e0a65121497c8755200212353894b`, `train_rl.py 626f1d7efc38d804088090fff115184fff345e1f44627ce246291d0aff50a3a9`, `eval_rl.py e20ec2aafc56369e60da2895aaf48996345d81841ecdca8d5ef32b6ca57bc2c7`. Keine Module geändert.
- Kein Befehl mit Overwrite-Flag (Grep über alle `exp_*.md`: keine Treffer). Bestehende Runs nicht überschrieben; keine Namenskollisionen. Der einzige vorbestehende `a32_*`-Run ist der P2-Smoke (`a32_smokeP2_ml4t_1h`), unberührt.
- Screening/Bestätigung ausschliesslich `--splits val` (verifiziert über alle `eval/eval_metrics.json`: splits == [val]); Test/OOT ausschliesslich in den zwei `eval_final`-Läufen (P7). Verifiziert über alle Artefakte.
- 6-h-Projektion nach erstem S1-Lauf: (195 s + 32 s) × 48 = 10 896 s ≈ 3,03 h < 6 h → fortgesetzt. Tatsächliche Summe der gemessenen Train+Eval-Shell-Zeiten: 6 318 s ≈ 1,75 h (47 Läufe inkl. eval_final-Anteil 37 s; Wall-Spanne erstes Training bis letztes eval_final ≈ 14:40–16:32 Uhr inkl. Doku-Zwischenschritte).
- Neue Serienläufe: 47 (S1 6 + S2 10 + S3 16 + S4 7 + C1 8) + 2 eval_final-Evals. Nicht gefahren (dokumentierte Skips): `a32_s4_win_ml4t_15m_s42` (W/ml4t 15Min war keine neue Kombination, lag als S3-hlkx2 vor). Keine ungültigen Läufe (BC-Log, n_actions/certs, OFAT-Reinheit, profiles/Serienzahlen je Stufe geprüft und in den Stufen-Summaries belegt).

## Gewinner je TF (gestuftes OFAT, Auswahl nur Val-Metrik + Tie-Breaks)

| TF | BC\* | Stake\* | Hebel\* | Reward\* | Profil\* |
|---|---|---:|---|---|---|
| 1Hour | 20000 (externer A28-Anker; A32-Neulauf in S4 exakt reproduziert: +2.8322 %, 53 Trades) | 200 (Basis/Anker) | {22,30,60,80} (Basis) | Basis R0 (dd0.10/ko0.05/koev0.5/hlk0.05) | ml4t |
| 15Min | 2000 (neu; bc0 FLAT nur diagnostisch, s. Caveats) | 50 (literal-metrisch, FLAT — Caveat) | {22,30,60,80} (Basis) | hlkx2: hlk0.10 (Caveat: 1 Trade) | ml4t |

Kernbefunde: 1Hour handelt in fast allen Stufen positiv (BC-Kurve steigt mit Dosierung bis 20k; Anker/Neulauf +2.83 %). 15Min ist durchgehend negativ bis flach (beste handelnde BC-Stufe 2k: −0.38 %; Reward\*-Vorteil beruht auf 1 Trade). Fee/Gross verschlechtert sich bei kleinem Stake stark (Fixgebühr). Hebel-Teilmengen schlagen die Vollmenge in keiner TF.

## Bestätigung (100 Iter., Seeds 42+7, Val)

- 1Hour: win = ref konfigurativ identisch (W1 = R0), deterministisch ergebnisidentisch: Seed42 +2.8940 % (59 Trades), Seed7 +1.1436 % (53), Mittel +2.0188 % (beide Konfigurationen). Tie → win (Registry-v2-Regel).
- 15Min: win Seed42 0.00 % FLAT (0 Trades), Seed7 −0.2508 % (11), Mittel −0.1254 %; ref Seed42 −1.9312 % (50), Seed7 −1.3241 % (54), Mittel −1.6276 %. Sieger win.

## Final (eval_final, nur Seed-42-Bestätigungssieger je TF, test+oot)

- **1Hour** (`a32_c1_win_ml4t_1h_s42_i100/eval_final`): test −0.7239 % (70 Trades, MaxDD 6.20 %, KO 34.29 %, Netto −506.76 $); oot +22.0413 % (84, 9.97 %, 40.48 %, +4408.26 $). by_ticker oot: AAPL +20.273 % (38), AMZN +23.8096 % (46). Test enthält AAPL/AMZN nicht (Split-Definition; Test-Ticker DIA/GOOG/JNJ/JPM/MSFT/NVDA/V).
- **15Min** (`a32_c1_win_ml4t_15m_s42_i100/eval_final`): test 0.00 % FLAT, oot 0.00 % FLAT (AAPL/AMZN je 0 Trades). Kein Handel in irgendeinem Final-Split.

Keine Profitabilitätsbehauptung: 1Hour ist im Test negativ und nur im OOT (2 Serien, AAPL/AMZN) stark positiv bei ~40 % KO-Rate; 15Min ist im Final vollständig flach.

## Berichtsgenerator (unverändert ausgeführt)

- Befehl: `python3 rl_trader/experiments/20261212_a32_sweep001/make_a32_report.py` (Exit 0). Ausgaben: `reports/a32_report.md` (SHA-256 `5982e3a74d02613d931013369f6161c2ecc00f7cfb1b0edfe1210e6894d1ff59`) und `reports/a32_sweep.png` (SHA-256 `585cbd89c3abbac6d0c4f07fd2fc10a91bddbaca8537236c65e335f742a63116`, 5400×3900 px, DPI 300).
- **Befund (nicht von mir behoben, Generator-Sache für coder/PM):** Der Generator (Dateistand zur Ausführungszeit: mtime 2026-12-12 15:04, 1364 Zeilen — während der Serie parallel aktualisiert, von mir nicht angefasst) bestimmt seine Final-Gewinner aus dem Screening-Pool S1–S4 (`a32_s4_win_ml4t_1h_s42`, `a32_s3_hlkx2_ml4t_15m_s42`) und meldet deshalb im Kopf „UNVOLLSTÄNDIG" mit 2 Lücken („eval_final fehlt fuer Gewinner …"), obwohl alle 47 Serien-Artefakte vorliegen und die `eval_final`-Läufe auftragsgemäss auf den **Bestätigungs**-Seed-42-Siegern (`a32_c1_win_*`) liegen. §8/Panels des MD/PNG zeigen die Final-Werte daher nicht. Der S4-ml4t-15Min-Skip wird vom Generator korrekt als bedingt/übersprungen geführt. Empfehlung: Winner-Pool im Generator auf die C1-Bestätigungssieger (Seed 42, 100 Iter.) abstimmen lassen (Rücklauf an coder, P8).
- Die korrekten Final-Ergebnisse stehen in `bestaetigung_summary.md` (dieser Datei) und in den zwei `exp_a32_c1_win_*_s42_i100.md`.

## Caveats / Entscheidungsstellen für den PM (P8)

1. **BC0-Flat (S1, 15Min):** Literal nach Metrik läge bc0 (0.0 %, FLAT) vor allen handelnden Stufen. BC0 ist vorregistriert „nur diagnostisch" → nicht als BC\* gewählt (für 15Min bc=2000 weitergeführt). In `s1_bc_summary.md` dokumentiert.
2. **Stake50-Flat (S2, 15Min):** Stake50 ist FLAT (0.00 %) und schlägt literal-metrisch Stake100/200 (−0.03 %/−0.38 %); er wurde — anders als BC0 kein diagnostischer Kandidat — literal gewählt und als FLAT markiert. Handelnd-only-Auswahl ergäbe Stake\*=100. Dokumentiert in `s2_stake_hebel_summary.md`.
3. **Reward\* 15Min (hlkx2)** beruht auf 1 Trade (+0.03 %) bei Stake-50-Basis; Bestätigung (100 Iter.) widerlegt die Robustheit (Seed42 FLAT, Seed7 −0.25 %, Final FLAT).
4. **Anker-Basis 1Hour:** BC\*=20000/Stake200/Reward-Basis sind externe A28-Werte (Registry-transkribiert, Checkpoint fehlt im Container). Der S4-Neulauf `a32_s4_win_ml4t_1h_s42` reproduziert sie exakt (+2.8322 %, 53 Trades, NET 1982.55 $ laut Generator-Tabelle) — nachträgliche Verifikation.
5. **win = ref in 1Hour (C1):** Screening-Gewinnerprofil und Referenz sind konfigurativ identisch; die Bestätigung vergleicht dort keine unterschiedlichen Konfigurationen (nur Seed-Robustheit derselben Konfiguration). Ergebnisgleichheit beider Seeds dokumentiert.
6. Grenzen wie vorregistriert: `trade_penalty` No-Op (kein OFAT), Stake-OFAT bündelt Ökonomie + Reward-Skala, hlk nur ≥60 wirksam.

## Isolationserklärung

Keine Änderung an `env.py`/`train_rl.py`/`eval_rl.py` (End-Hashes = P0-Hashes, s. o.); nichts in `wissen/` geändert; kein Commit, kein Push durch den experimenter. Neue Dateien ausschliesslich unter `rl_trader/experiments/20261212_a32_sweep001/` (47 exp-Dokus, 5 Stufen-Summaries, diese Summary, `sweep_registry_a32_v2.md`, Generator-Ausgaben in `reports/`) plus gitignored `rl_trader/runs/a32_*`. Parallel laufende fremde Baum-Dateien (A26/A30/A31 etc.) nicht angefasst.

## PM-Nachtrag (2026-12-12, nach P8-Tester PASS)

Der oben als „Befund" beschriebene Generator-Stand (SHA `5982e3a7…`, Banner `UNVOLLSTÄNDIG` mit 2 Screening-Final-Lücken) ist **überholt**: Per PM-Entscheid (Entscheidungslog) wurde der Generator durch den `coder` korrigiert (Final-Pool = C1-Bestätigungssieger, K1-Split-Semantik test=Pool-Aggregat/oot=AAPL/AMZN) und der Endbericht neu erzeugt — maßgeblich ist jetzt `reports/a32_report.md` SHA `afbe833acf1259f0923fdcfbc11a16ce1425505da5fdecd6d6f902db94cd7319` (Banner frei, deterministisch 2×) inkl. `reports/a32_sweep.png` (300 DPI) und Abnahmeprotokoll `reports/a32_acceptance.md` (Tester **PASS MIT HINWEISEN**; Restpunkte B1 = dieser Vermerk, B2 Panel-D-Beschriftung optional). Alle Zahlen dieser Summary bleiben unverändert gültig (Tester-Nachrechnung T22: max. Abweichung 0,0048 pp).
