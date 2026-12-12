# A32 — Unabhängiges Abnahmeprotokoll (Phase P8, T22/T23)

- Datum (Tester-Lauf): 2026-12-12
- Tester: `tester`-Subagent, Aufgabe A32 (Phase P8, Abnahme-Nachrechnung)
- Gegenstände (nur lesend gegengeprüft, Generator nur zur Determinismus-Prüfung ausgeführt):
  - Aufgabe: `wissen/aufgaben/a32-bc-dosierung-stake-hebel-reward-sweep.md` (§ Akzeptanzkriterien, Testfälle P8/T22/T23, §2 Auswahlmetrik, §5 Bericht/Grafik-Plan)
  - `rl_trader/experiments/20261212_a32_sweep001/summary_results.md`
  - `rl_trader/experiments/20261212_a32_sweep001/reports/a32_report.md` (Endbericht, Kopf/§8) und `reports/a32_sweep.png`
  - `sweep_registry_a32.md` (§6 Ankerwerte) + `sweep_registry_a32_v2.md`
  - Artefakte: 47 Serien-Runs `a32_*` + 2 `eval_final` + P2-Smoke (`rl_trader/runs/a32_*`, gitignored), je `eval/eval_metrics.json` bzw. `eval_final/eval_metrics.json`, `train_meta.json`
- Commit-Stand (`git log -1`): `f5b58907858c64505e4aa423089e2e94cb3741d8 2026-12-12 A31 Gate-1 abgeschlossen: C1 test/oot-Diagnose + Bericht/Grafik (267 Tests)`; der A32-Baum ist zu diesem Stand noch uncommittet (`?? rl_trader/experiments/20261212_a32_sweep001/`).
- Methode: unabhängige Gegenmessung aus den echten JSON-Artefakten per Skript (nicht Generator-Output vertraut); zusätzlich Vollvergleich aller MD-Tabellenzeilen (§3–§9) gegen Artefakte. Toleranz vorgegeben: reine Rundungsdifferenz ≤ 0,01 Prozentpunkt akzeptabel.
- Keine Produktivdatei geändert (kein Generator-/Run-/`wissen/`-Edit, kein Commit, keine Trainingsläufe, keine neuen Evals auf echten Runs). Einzige neue Datei: dieses Protokoll. Generatorläufe für Prüfung 6 schrieben nur `reports/` (SHA-Vergleich §6).

---

## Prüfung 1 — T22 Stichproben-Nachrechnung (Kern)

Methode: je Stufe Gewinner/Basis + weitere Läufe (27 Läufe inkl. aller FLAT-Fälle); Felder `splits.val.aggregate.rl_agent`: `mean_return`, `trade_count`, `mean_max_drawdown`, `ko_rate`; Fee/Gross aus `gross_pnl_usd`/`fees_usd` (Fee/Gross = fees/|gross|, Aggregatfeld `fee_to_gross` gegengeprüft); Exit-Zähler aus `exit_reason_counts` (Summe vs. `trade_count`). Zusätzlich Skript-Vollvergleich: alle 48 §9-Zeilen des Generator-MD und alle 31 Läufe mit Val-Zeilen in §3–§7.

| Lauf | Val-Netto MD (§3–§7) | Artefakt ungerundet | gerundet (MD-Format) | Δ (pp) | Trades MD/Artefakt | Fee/Gross MD (§9) / nachgerechnet | Exit-Summe/Trades (§9) | KO MD / Artefakt |
|---|---|---:|---:|---:|---|---|---|---|
| a32_s1_bc0_ml4t_1h_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a (gross=0, fees=0) | 0/0 | 0.00 %/0.00 % |
| a32_s1_bc2k_ml4t_1h_s42 | +0.77 % | +0.773058 % | +0.77 % | 0.0031 | 28/28 | 0.4370/0.4370 | 28/28 | 50.00 %/50.0000 % |
| a32_s1_bc10k_ml4t_1h_s42 | +0.70 % | +0.703399 % | +0.70 % | 0.0034 | 44/44 | 0.5727/0.5727 | 44/44 | 50.00 %/50.0000 % |
| a32_s1_bc0_ml4t_15m_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a (gross=0) | 0/0 | 0.00 %/0.00 % |
| a32_s1_bc2k_ml4t_15m_s42 (BC\*-15m) | −0.38 % | −0.375159 % | −0.38 % | 0.0048 | 10/10 | 1.1418/1.1418 (gross −122.61) | 10/10 | 60.00 %/60.0000 % |
| a32_s1_bc10k_ml4t_15m_s42 | −0.64 % | −0.637683 % | −0.64 % | 0.0037 | 47/47 | 2.2276/2.2276 | 47/47 | 27.66 %/27.6596 % |
| a32_s2_stake50_ml4t_15m_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a (gross=0) | 0/0 | 0.00 %/0.00 % |
| a32_s2_stake100_ml4t_15m_s42 | −0.03 % | −0.027438 % | −0.03 % | 0.0026 | 4/4 | 1.3781/1.3781 | 4/4 | 25.00 %/25.0000 % |
| a32_s2_stake50_ml4t_1h_s42 | −0.39 % | −0.385709 % | −0.39 % | 0.0043 | 32/32 | 2.1250/2.1250 | 32/32 | 40.62 %/40.6250 % |
| a32_s2_lev60-80_ml4t_1h_s42 | +1.80 % | +1.799204 % | +1.80 % | 0.0008 | 54/54 | 0.4221/0.4221 | 54/54 | 29.63 %/29.6296 % |
| a32_s2_lev22-30_ml4t_15m_s42 | −0.48 % | −0.475958 % | −0.48 % | 0.0040 | 13/13 | 2.2293/2.2293 | 13/13 | 23.08 %/23.0769 % |
| a32_s3_hlkx2_ml4t_15m_s42 (Reward\*-15m, 1 Trade) | +0.03 % | +0.032642 % | +0.03 % | 0.0026 | 1/1 | 0.4667/0.4667 | 1/1 | 0.00 %/0.0000 % |
| a32_s3_ddx2_ml4t_15m_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a | 0/0 | 0.00 %/0.00 % |
| a32_s3_ko0_ml4t_15m_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a | 0/0 | 0.00 %/0.00 % |
| a32_s3_koev0_ml4t_15m_s42 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a | 0/0 | 0.00 %/0.00 % |
| a32_s3_koevx2_ml4t_15m_s42 (FLAT, §9) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a | 0/0 | 0.00 %/0.00 % |
| a32_s3_koevx2_ml4t_1h_s42 (bester neuer OFAT-1h) | +2.66 % | +2.663599 % | +2.66 % | 0.0036 | 48/48 | 0.3055/0.3055 | 48/48 | 29.17 %/29.1667 % |
| a32_s3_hlkx2_ml4t_1h_s42 | +2.12 % | +2.115699 % | +2.12 % | 0.0043 | 52/52 | 0.3754/0.3754 | 52/52 | 28.85 %/28.8462 % |
| a32_s4_win_ml4t_1h_s42 (Profil\*-1h) | +2.83 % | +2.832210 % | +2.83 % | 0.0022 | 53/53 | 0.3146/0.3146 | 53/53 | 28.30 %/28.3019 % |
| a32_s4_win_baseline_1h_s42 | +2.40 % | +2.396039 % | +2.40 % | 0.0040 | 156/156 | 0.6254/0.6254 | 156/156 | 20.51 %/20.5128 % |
| a32_s4_win_sma_auto_15m_s42 | −0.05 % | −0.050000 % | −0.05 % | 0.0000 | 1/1 | 0.4000/0.4000 (gross −25.00) | 1/1 | 100.00 %/100.0000 % |
| a32_c1_win_ml4t_1h_s42_i100 | +2.89 % | +2.894047 % | +2.89 % | 0.0040 | 59/59 | 0.3283/0.3283 | 59/59 | 32.20 %/32.2034 % |
| a32_c1_win_ml4t_1h_s7_i100 | +1.14 % | +1.143605 % | +1.14 % | 0.0036 | 53/53 | 0.5320/0.5320 | 53/53 | 28.30 %/28.3019 % |
| a32_c1_ref_ml4t_1h_s42_i100 (= win) | +2.89 % | +2.894047 % | +2.89 % | 0.0040 | 59/59 | 0.3283/0.3283 | 59/59 | 32.20 %/32.2034 % |
| a32_c1_ref_ml4t_1h_s7_i100 (= win) | +1.14 % | +1.143605 % | +1.14 % | 0.0036 | 53/53 | 0.5320/0.5320 | 53/53 | 28.30 %/28.3019 % |
| a32_c1_win_ml4t_15m_s42_i100 (FLAT) | +0.00 % | 0.000000 % | +0.00 % | 0.0000 | 0/0 | n/a / n/a | 0/0 | 0.00 %/0.00 % |
| a32_c1_win_ml4t_15m_s7_i100 | −0.25 % | −0.250776 % | −0.25 % | 0.0008 | 11/11 | 13.1423/13.1423 | 11/11 | 27.27 %/27.2727 % |
| a32_c1_ref_ml4t_15m_s42_i100 | −1.93 % | −1.931173 % | −1.93 % | 0.0012 | 50/50 | 1.8056/1.8056 (gross −481.82) | 50/50 | 26.00 %/26.0000 % |

Ergebnis: **keine Abweichung über Toleranz**. Maximalabweichung in der Stichprobe (und im Vollvergleich aller MD-Val-Zeilen) **0,0048 Prozentpunkte** — reine Rundung auf 2 Nachkommastellen. Vollvergleich §9 (48 Zeilen: Trades, Gross, Fees, Fee/Gross, Exit-Summe, KO-Rate): **0 Befunde**. Cert-Aggregat §9 (Fusszeile) ebenfalls exakt nachgerechnet (22: 0; 30: 93/45 Wins/15 KOs/1710 $; 60: 0; 80: 1520/689/434/26060 $).

Explizit mitgeprüft:
- FLAT-Fälle `bc0` je TF, `stake50-15m`, `ddx2/ko0/koev0/koevx2-15m`, `c1_win_15m_s42`: im Generator-MD als `+0.00 %`/0 Trades (bzw. §8-**Flat**-Markierung Zeile 132) geführt, Exit 0/0, nicht geglättet. ✓
- Fee/Gross-`n/a` bei `gross=0` (bc0 je TF, stake50-15m, S3-FLATs, c1_win_15m_s42, Smoke): MD weist `n/a`, Gross/Fees `0.00`, korrekt (Artefakt `fee_to_gross=0.0` wird nicht als 0.0000 ausgegeben). ✓ Negativ-Gross wird mit |gross| gerechnet (Aggregatfeld identisch). ✓
- `summary_results.md`-Vierkommastellen (C1 je Seed/Mittel, Finals): Stichproben Δ ≤ 0,0001 pp (z. B. c1_win_1h_s42: Artefakt +2.894047 %, Summary +2.8940 %; 1h-Final s. Prüfung 3). ✓

## Prüfung 2 — Auswahl-Reproduktion (T14/T20 sinngemäss)

Methode: Ranglisten je Stufe/TF ausschliesslich aus `splits.val.aggregate.rl_agent.mean_return` der Artefakte neu sortiert (Tie-Breaks: `mean_max_drawdown`, `ko_rate`, Registry-Reihenfolge); Basen: 1h-Anker 20k extern (+2.83 % Registry §6, durch S4-Neulauf +2.832210 % exakt bestätigt), 15m-Basen aus S1/S2-Artefakten.

| Stufe/TF | Dokumentierte Auswahl | Gegenprobe aus Artefakten (Val mean_return) | Urteil |
|---|---|---|---|
| BC\* 1Hour | 20000 (externer Anker) | Neu: bc2k +0.773058 %/28, bc10k +0.703399 %/44, bc0 0 FLAT; Anker +2.83 % (S4-Reproduktion +2.832210 %/53) schlägt alle | ✓ folgt Metrik |
| BC\* 15Min | 2000 | bc2k −0.375159 %/10 > bc10k −0.637683 %/47 > Anker 5k −0.72 %, 20k −0.98 %; bc0 FLAT 0.0 wäre literal höher, ist aber vorregistriert „nur diagnostisch“ (Registry Stop-Regel 1) und wird in Rangliste/Summary als FLAT-Fall ausgewiesen, nicht als BC\* gewählt | ✓ (Methodenvermerk, kein Fehler) |
| Stake\* 1Hour | 200 (Basis/Anker) | Anker +2.83 % > stake100 +0.184059 %/43 > stake50 −0.385709 %/32 | ✓ |
| Hebel\* 1Hour | {22,30,60,80} | Basis (Anker) > lev60-80 +1.799204 %/54 > lev22-30 −0.403887 %/36 > lev30 −0.591775 %/31 | ✓ |
| Stake\* 15Min | **50 (FLAT, literal-metrisch)** | stake50 0.000000 %/0 FLAT > stake100 −0.027438 %/4 > Basis bc2k/Stake200 −0.375159 %/10 | ✓ als literal-metrische Auswahl bestätigt — Methodenvermerk: kein diagnostischer Kandidat wie bc0; MD/Summary weisen FLAT transparent aus (`summary_results.md` Caveat 2, `s2_stake_hebel_summary.md` Z. 53–55). Handelnd-only wäre 100; diese Lesart wurde nicht nachträglich geändert. Kein Fehler. |
| Hebel\* 15Min | {22,30,60,80} | Basis bc2k −0.375159 %/10 > lev30 −0.459432 %/13 > lev22-30 −0.475958 %/13 > lev60-80 −0.911191 %/22 | ✓ |
| Reward\* 1Hour | Basis R0 bleibt bester | Bester neuer OFAT: koevx2 +2.663599 %/48 < Basis/Anker +2.83 % (S4 +2.832210 %); übrige OFAT +1.24 %…+2.29 % (Vollrangliste §5/MD nachgerechnet) | ✓ Basis bleibt Reward\* |
| Reward\* 15Min | hlkx2 (hlk 0.10) | hlkx2 +0.032642 %/1 Trade einziger positiver Wert > Basis stake50 FLAT 0.0 (= Rang 2, Tie-Break bis Registry-Reihenfolge, ohne Einfluss); dokumentierte Fragilität „1 Trade“ in Summary/S3 bestätigt | ✓ (fragil, aber korrekt berichtet; Bestätigung/Final FLAT, s. u.) |
| Profil\* 1Hour | ml4t | ml4t (S4) +2.832210 %/53 > baseline +2.396039 %/156 > all_3 +1.591287 %/187 > sma_auto +0.932107 %/35 | ✓ |
| Profil\* 15Min | ml4t | Mitgeführtes S3-hlkx2 (W/ml4t, keine neue Kombi) +0.032642 %/1 > sma_auto −0.05 %/1 > baseline −0.496265 %/17 > all_3 −0.647749 %/20 | ✓ |
| C1-Bestätigungssieger 1Hour | win (Tie win=ref) | win: s42 +2.894047 %, s7 +1.143605 %, **Mittel +2.018826 %**; ref identisch (Mittel, MaxDD-Mittel 3.7790 %, KO-Mittel 30.2526 % gleich) → Tie-Break Registry-v2 „win vor ref“ | ✓ |
| C1-Bestätigungssieger 15Min | win | win-Mittel −0.125388 % (s42 FLAT 0/0, s7 −0.250776 %/11; FLAT nicht geglättet) > ref-Mittel −1.627624 % (s42 −1.931173 %/50, s7 −1.324075 %/54) | ✓ |

Screening-Gesamtpool (Generator §8-Zeile 130) gegengeprüft: Max je TF aus S1–S4/Seed 42/60 Iter. = 1h `a32_s4_win_ml4t_1h_s42` (+2.832210 %), 15m `a32_s3_hlkx2_ml4t_15m_s42` (+0.032642 %) — identisch zur MD-Zeile. Keine Abweichung.

## Prüfung 3 — §8/Finals + K1-Semantik, Screening-vs-Final-Trennung

Artefakte `eval_final/eval_metrics.json` beider C1-win-Läufe (`a32_c1_win_ml4t_1h_s42_i100`, `a32_c1_win_ml4t_15m_s42_i100`): Splits **genau {test, oot}** ✓; je Split Aggregat (`aggregate.rl_agent`) + `by_ticker` mit allen Agenten; `by_ticker.rl_agent.test` = 7 Pool-Ticker {DIA, GOOG, JNJ, JPM, MSFT, NVDA, V}, `by_ticker.rl_agent.oot` = {AAPL, AMZN} ✓.

| TF/Split/Ticker | Artefakt ungerundet | Artefakt gerundet | MD §8 (Zeile) | Δ (pp) | Trades Artefakt/MD |
|---|---:|---:|---|---:|---|
| 1Hour test Aggregat | −0.723900 %* | −0.72 % | −0.72 % (Z. 121) | 0.0039 | 70/70 |
| 1Hour oot Aggregat | +22.041300 %* | +22.04 % | +22.04 % (Z. 122) | 0.0013 | 84/84 |
| 1Hour oot AAPL | +20.272987 % | +20.27 % | +20.27 % (Z. 123) | 0.0030 | 38/38 |
| 1Hour oot AMZN | +23.809641 % | +23.81 % | +23.81 % (Z. 124) | 0.0004 | 46/46 |
| 15Min test Aggregat | 0.000000 % | +0.00 % | +0.00 % (Z. 125) | 0.0000 | 0/0 |
| 15Min oot Aggregat | 0.000000 % | +0.00 % | +0.00 % (Z. 126) | 0.0000 | 0/0 |
| 15Min oot AAPL | 0.000000 % | +0.00 % | +0.00 % (Z. 127) | 0.0000 | 0/0 |
| 15Min oot AMZN | 0.000000 % | +0.00 % | +0.00 % (Z. 128) | 0.0000 | 0/0 |

\* Aggregat-Anzeige auf 4 Nachkommastellen aus Artefakt gerundet (−0.7239 %/+22.0413 %, Trades 70/84; 1h oot Gross 5748.26 $, Fees 1340 $, KO 40.4762 %, MaxDD 9.9676 % — Summary-Werte bestätigt). Erwartungswerte aus dem Auftrag (−0.7239 %/70, +22.0413 %/84, AAPL +20.27 %/38, AMZN +23.81 %/46; 15m FLAT) **alle bestätigt**.

Screening-vs-Final-Trennung — wo (Zeilenanker im MD, Stand `reports/a32_report.md`):
- **§2-Rollenzeile Z. 20**: „Rollen getrennt: Screening-Gewinner (S1-S4, Seed 42, 60 Iter.) fuer Stufen/Auswahl (§7, Panel E); Final (Test/OOT, §8/Panel G) ausschliesslich C1-Bestaetigungssieger a32_c1_win_*_s42_i100 (100 Iter., Seed 42).“ ✓
- **§8-Einleitung Z. 116**: Final ausschliesslich auf C1-Bestätigungssieger; test = Pool-Aggregat, oot = Aggregat + AAPL/AMZN aus `by_ticker`. ✓
- **§8-Tabelle Z. 119–128**: Spalten TF/Split/Ticker mit Zeilen test-Aggregat (Pool), oot-Aggregat, oot-AAPL, oot-AMZN je TF — Final-Aggregate/Ticker getrennt ausgewiesen. ✓
- **§8-Screening-Zeile Z. 130** („Gewinner je TF (Validation, Pool S1-S4 Seed 42/60): 1Hour a32_s4_win_ml4t_1h_s42; 15Min a32_s3_hlkx2_ml4t_15m_s42“) vs. **§8-Final-Zeile Z. 132** („Final (C1-Bestaetigungssieger, 100 Iter. Seed 42): 1Hour a32_c1_win_ml4t_1h_s42_i100; 15Min a32_c1_win_ml4t_15m_s42_i100 [**Flat**, trade_count=0]“): Screening- und Final-Rolle an getrennten, beschrifteten Ankern; kein Screening-Lauf als Final geführt. ✓
- **Panel G vs. Panel E (PNG)**: Panel E zeigt die Screening-Gewinner (1h `s4_win_ml4t`, 15m `s3_hlkx2`, Exit 100 % gestapelt); Panel G zeigt nur die C1-Final-Aggregate (1h test kleiner negativer, 1h oot grosser positiver Balken; 15m test/oot FLAT = Balkenhöhe 0 an der Achse). ✓ Konsistent zur §2-Zeile.

Screening-Splits (T21, Skript über **alle** Artefakte): 48 `eval/eval_metrics.json` (47 Serie + Smoke) — Splits ausnahmslos `{val}`; einzige test/oot-Artefakte sind die 2 `eval_final`. **Kein test/oot im Screening** ✓.

## Prüfung 4 — hlk-Gegenprobe (P8-Sperrpunkt-Rest)

| Gegenprobe | Ergebnis |
|---|---|
| MD-§5-Zeile 68: „hlk-Basis je TF …: 1Hour=22,30,60,80; 15Min=22,30,60,80“ (voll → hlk unbedingt) | ✓ |
| `s2_stake_hebel_summary.md`: Hebel\* voll {22,30,60,80} je TF (1h Z. 29, 15m Z. 52; Basis-Wiederverwendung Z. 6) | ✓ deckungsgleich |
| `train_meta.config.cert_leverages` aller 16 S3-Läufe (inkl. S3-Basis dd0 je TF: 1h Stake 200/bc20000, 15m Stake 50/bc2000) | durchgehend `22,30,60,80` ✓ (Vollabfrage per Skript) |
| Existenz der 4 hlk-Läufe `a32_s3_hlk0/hlkx2_ml4t_<tf>_s42` | alle 4 Run-Verzeichnisse vorhanden, mit `eval/eval_metrics.json` ✓ |
| Anhang-Status im MD (Z. 232–233, 240–241) | je `vorhanden` — **Normallauf, kein bedingt/missing** ✓; §5-Zeilen der 4 Läufe mit Val-Werten (1h hlk0 +1.62 %, hlkx2 +2.12 %; 15m hlk0 −0.05 %, hlkx2 +0.03 %) |

Ergebnis explizit: **hlk-Gegenprobe bestanden** — volle Hebel\*-Basis je TF belegt, hlk-Läufe gefahren und im Endbericht als Normalläufe geführt; kein False-Complete-Rest.

## Prüfung 5 — Anker §3

MD-§3 (Z. 40–47) enthält **genau 4 externe Ankerzeilen**, alle als „(extern)“ markiert:

| Zeile | TF/bc | MD-Wert | Registry §6 transkribiert | Doku-Stichprobe |
|---|---|---|---|---|
| Z. 44 `a28t_v8b_bc5k_ml4t_1h` | 1Hour/5000 | +0.33 %/40 | +0.33 %/40 | `exp_a28t_v8b_bc5k_ml4t_1h.md`: Netto-Return 0.33 %, 40 Trades ✓ |
| Z. 45 `a28t_v8b_ml4t_1h` | 1Hour/20000 | +2.83 %/53 | +2.83 %/53 | (Registry-Wert; S4-Neulauf +2.832210 %/53 bestätigt) |
| Z. 46 `a28t_v8b_bc5k_ml4t_15m` | 15Min/5000 | −0.72 %/34 | −0.72 %/34 | — |
| Z. 47 `a28t_v8b_ml4t_15m` | 15Min/20000 | −0.98 %/50 | −0.98 %/50 | — |

Alle 4 A28-Doku-Hashes gegen Registry-§6-Tabelle nachgerechnet (bytegleich: 1h5k `129903ea…e8b`, 15m5k `d4dea269…5e8db`, 1h20k `c3da7759…dc9`, 15m20k `3d384685…00f`). Keine erfundenen/Null-Anker ✓. (Checkpoint-Lücke der Anker ist in Registry §6 als bekannte Lücke ausgewiesen — unverändert, kein neuer Befund.)

## Prüfung 6 — T7/Determinismus + PNG-Sichtung

Determinismus (`make_a32_report.py` 2× ausgeführt, Exit je 0):

| SHA-256 | vor Lauf 1 | nach Lauf 1 | nach Lauf 2 |
|---|---|---|---|
| `reports/a32_report.md` | `afbe833acf1259f0923fdcfbc11a16ce1425505da5fdecd6d6f902db94cd7319` | identisch | identisch |
| `reports/a32_sweep.png` | `753e9302d8e81de0d135b3f5f46612d3b65427c69e1a8b9acd553b49eed85420` | identisch | identisch |

**Bytegleich deterministisch** (MD und PNG) ✓. MD-Kopf bannerfrei („Status: alle in der Registry gelisteten Laeufe liegen vor“, Z. 5; nur bedingtes S4-ml4t-15m als Hinweis Z. 7–8) ✓.

PNG-Header (Chunk-Auswertung): IHDR **5400×3900**, pHYs **11811×11811 px/m (Unit 1) = 300 DPI** (299.9994) ✓.

PNG mit dem read-Tool als Bild gesichtet — Panels A–G alle vorhanden:
- **Panel A**: BC-Kurven je TF mit Linien (1h blau, 15m orange) und **externen X-Markern** (1h: 5k ≈ +0.33, 20k ≈ +2.83; 15m: 5k/20k negativ) inkl. Legende „extern 1Hour/15Min“ ✓. Fusszeile mit den 4 Anker-Runnamen ist sehr klein und liegt über dem Achsbereich (s. Befund B2).
- **Panel B/C**: Val-Netto-Balken Stake/Hebel bzw. Reward, Achsen/Legenden lesbar, x-Labels diagonal (bei voller Auflösung entzifferbar) ✓.
- **Panel D**: Fee vs. Gross (blau Gross, orange Gebühren negativ) mit Legende; `n/a`-Beschriftung bei Gross 0 vorhanden (im Gesamtbild klein). Die 48 Run-x-Labels und die Fee/Gross-Anmerkungen über den Balken **überlagern sich stark** und sind im Gesamtbild praktisch unlesbar (s. Befund B2) — Balkenmuster/Gross-vs-Fee-Aussage und Achse bleiben ablesbar, die Zahlen stehen exakt in MD-§9.
- **Panel E**: Exit-Gründe 100 % gestapelt für die **Screening**-Gewinner (1h `a32_s4_win_ml4t_1h_s42` mehrfarbig; 15m `a32_s3_hlkx2_ml4t_15m_s42` zu 100 % be_stop = 1 Trade) mit Legende ✓.
- **Panel F**: Cert-Verteilung (fast alles Hebel 80, 93 Trades bei 30) + „KO-Rate gepoolt: 27.84 %“ (nachgerechnet 449/1613 = 27.8363 % ✓).
- **Panel G**: Final-Aggregate — 1Hour-test kleiner negativer Balken, 1Hour-oot grosser positiver Balken (≈ +22 %), **15Min test/oot FLAT sichtbar** (keine Balkenhöhe, Achsenlabels vorhanden) ✓. Hinweis: Paneltitel nennt „AAPL/AMZN“, geplottet sind die Split-**Aggregate** (Ticker-Einzelwerte stehen in MD-§8) — s. Befund B2.
- Achsen/Legenden übriger Panels lesbar; keine abgeschnittenen Titel. Einzig Panel D ist in den Labels überladen (Befund B2, klein, da MD-§9 autoritativ dieselben Zahlen tabellarisch führt).

## Prüfung 7 — T23 Abschluss

| Gegenstand | Erwartung (Registry) | Tester-Nachrechnung | Urteil |
|---|---|---|---|
| `rl_trader/env.py` | `09e92f1b14197312f201a27c7d73ff22bb2e0a65121497c8755200212353894b` | bytegleich | ✓ |
| `rl_trader/train_rl.py` | `626f1d7efc38d804088090fff115184fff345e1f44627ce246291d0aff50a3a9` | bytegleich | ✓ |
| `rl_trader/eval_rl.py` | `e20ec2aafc56369e60da2895aaf48996345d81841ecdca8d5ef32b6ca57bc2c7` | bytegleich | ✓ |
| Bestand `runs/v8b_v6mid_1h/checkpoint.pt` | `00e01d9afaee5074f0497500fe5c73cd91fadb20767c143fe4f80f269d2f943a` | bytegleich | ✓ |
| A28-Doku-Stichprobe (4 Anker-Dokus, Hashes §6) | Registry-Tabelle | alle 4 bytegleich (s. Prüfung 5) | ✓ |

Grep `--allow-run-overwrite` über alle 47 `exp_*.md` + Registry-Befehle (+ Summaries): **2 Treffer, beide reine Verbots-Hinweise, kein Laufbefehl**:

| Datei:Zeile | Kontext | Einordnung |
|---|---|---|
| `sweep_registry_a32.md:9` | „Kein `--allow-run-overwrite` in keinem Befehl.“ | Verbotshinweis ✓ |
| `sweep_registry_a32.md:218` | „Kein Befehl enthält `--allow-run-overwrite`.“ | Verbotshinweis ✓ |
| alle 47 `exp_a32_*.md`, `sweep_registry_a32_v2.md`, Summaries | — | 0 Treffer ✓ |

`git status --porcelain` (Tester-Zeitpunkt): A32-Neudateien nur als uncommitteter Baum `?? rl_trader/experiments/20261212_a32_sweep001/` (+ gitignored `rl_trader/runs/a32_*`, `.gitignore:1 runs/` je Lauf verifiziert). Fremder Parallel-Dirty-Stand (nicht A32 anzulasten, vom Tester unberührt): modifizierte `wissen/`-Dateien (A26/A28/A30/A32-Aufgabe, Index, Entscheidungslog, Features/F25, Log — PM-/Parallelstand), `M rl_trader/experiments/20261212_a28_p1_cfg001/source_manifest.json`, `?? rl_trader/experiments/20261212_a30_ko001/reports/a30_zusatzbericht_hebel_20_bis_100.md`, `?? rl_trader/experiments/20261212_a30_ko001/results/a30_per_entry.csv`.

## Prüfung 8 — Suites

**(a) A32-Generator-Suite** `python3 -m pytest rl_trader/experiments/20261212_a32_sweep001/tests/test_a32_report.py -q`:
**33 passed in 72.87 s** (Exit 0) — erwartet 33 ✓. Keine Abweichung.

**(b) Bereinigter Gesamtlauf** `cd rl_trader && python3 -m pytest -q --ignore=experiments/20261212_a29_ratio001/tests`:
**326 passed, 89 subtests passed in 120.82 s** (Exit 0). Erwartete Grössenordnung erfüllt und exakt erklärbar: Baseline P2 300 passed (inkl. 7 A32-Tests) + A32-Wachstum 7 → 33 Tests = +26 ⇒ 326. Keine fremden neuen Tests im Parallelbaum in dieser Zahl enthalten (Zahl passt exakt zur A32-Differenz).

**Originalbefehl** `cd rl_trader && python3 -m pytest -q` weiterhin durch die vorbestehende A29-Conftest-Kollision blockiert (dokumentiert, **nicht repariert**): Exit **2**, Fehlertext:
`_pytest.pathlib.ImportPathMismatchError: ('tests.conftest', '/content/prepareTraining/rl_trader/tests/conftest.py', PosixPath('/content/prepareTraining/rl_trader/experiments/20261212_a29_ratio001/tests/conftest.py'))` — 1 error during collection, 4.20 s. Identisch zum P2-Baseline-Befund.

## Prüfung 9 — Vollständigkeits-Zählung

| Zählung | Erwartung | Ist (Tester-Skript) |
|---|---|---|
| Registry-Namen (v1: 48 Serie inkl. `<winprof>`-Platzhalter + Smoke = 49 Zeilen; v2 konkretisiert `<winprof>`=ml4t) | 49 gelistete Namen, 1 bedingt (S4-ml4t-15m) | MD-Anhang 49 Zeilen: 48 × `vorhanden` + 1 × `bedingt/übersprungen (S4-ml4t nur falls neue Kombi)` ✓ |
| Run-Verzeichnisse `rl_trader/runs/a32_*` | 47 Serie + Smoke = 48 | **48** ✓ (S1 6 + S2 10 + S3 16 + S4 7 + C1 8 + Smoke 1) |
| Davon Serie ohne Run | nur dokumentierter Skip `a32_s4_win_ml4t_15m_s42` (keine neue Kombi, lag als S3-hlkx2 vor) | genau dieser eine Skip; kein weiterer Registry-Lauf fehlt ✓ |
| `exp_*.md` je Serienlauf | 47 | **47** `exp_a32_*.md` ✓ (Smoke ist P2-Lauf ohne Serien-`exp_`-Doku, in Registry §8 separat geführt) |
| `eval_final` | 2 (je TF auf C1-win-s42) | 2, Splits {test,oot} ✓ (Prüfung 3) |

---

## Befunde

**B1 (klein) — `summary_results.md` Generator-Abschnitt ist Historie, nicht Endstand.**
Beleg: `summary_results.md` Z. 36–38 nennt MD-SHA `5982e3a7…` / PNG-SHA `585cbd89…` und den damaligen `UNVOLLSTÄNDIG`-Befund (Final-Pool auf Screening-Siegern). Aktueller Endbericht (nach coder-Fix Final-Pool/K1, Aufgaben-Historie Z. 135–136): MD `afbe833a…7319`, PNG `753e9302…`, bannerfrei (Prüfungen 3/6). Auswirkung: Zahleninhalt der Summary (Prüfungen 1–3) ist korrekt; nur der Generator-Statusabsatz beschreibt den abgelösten Zwischenstand und darf nicht als aktueller SHA/Banner zitiert werden. Empfehlung an PM: Vermerk/Addendum in der Summary oder im Abschlussbericht („Generator-Abschnitt durch Endstand reports/ mit SHA afbe833a… ersetzt“); keine Zahlenkorrektur nötig. Nicht blockierend.

**B2 (klein) — PNG-Beschriftungsdichte in Panel D (sowie Panel-A-Fusszeile, Panel-G-Titel).**
Beleg: Panel D — 48 Run-x-Labels und Fee/Gross-Anmerkungen überlagern sich im Gesamtbild (im Ausdruck/Thumbnail unlesbar, nur zoombar teilweise); Panel A — Anker-Fusszeile sehr klein über dem Achsbereich; Panel G — Titel „… AAPL/AMZN …“, geplottet sind Split-Aggregate (Tickerwerte in MD-§8). Auswirkung: keine Daten verloren — alle Werte stehen exakt und vollständig in MD-§9/§8; Panels A–C, E–G und die D-Balken/Achsen/Legende bleiben lesbar. Empfehlung an coder (optional, vor externer Präsentation): Panel-D-Labels abkürzen/aufteilen (z. B. nur Gewinner/Basen annotieren oder zweigeteilt), Panel-A-Fusszeile in die Legende rücken, Panel-G-Titel auf „Aggregate“ präzisieren. Nicht blockierend für die Zahlenabnahme.

Keine wesentlichen Befunde. Insbesondere: keine Auswahlabweichung (Prüfung 2), keine §8-/K1-Abweichung (Prüfung 3), hlk-Gegenprobe bestanden (Prüfung 4), Determinismus bytegleich (Prüfung 6), Hashes/Grep/git sauber im A32-Sinn (Prüfung 7), Suites grün wie erwartet (Prüfung 8).

---

## Gesamtverdict: PASS MIT HINWEISEN

Begründung: Alle Kernprüfungen T22 (27-Läufe-Stichprobe + Vollvergleich §3–§9, max. Δ 0,0048 pp reine Rundung, FLAT/`n/a`-Semantik korrekt), T14/T20-Auswahlreproduktion (alle Stufen inkl. dokumentierter Methodenwahl Stake50-FLAT-15m, Reward\*-1h-Basis, C1-Tie win=ref), §8/K1-Finals (alle 8 Zeilen bestätigt, Splits/by_ticker exakt, Screening=val-only über alle 48 Artefakte), hlk-Gegenprobe, Anker, Determinismus (MD+PNG 2× bytegleich), T23 (Modul-/Bestands-Hashes bytegleich, Grep nur Verbots-Hinweise, git nur A32-Baum + fremder Parallel-Dirty ausgewiesen), Suites (33/33; bereinigt 326 passed = Baseline 300 + 26 A32-Zuwachs; Originalbefehl Exit 2 durch A29-Kollision unverändert dokumentiert) und Vollständigkeit (48 Runs, 47 exp-Dokus, 1 dokumentierter Skip) sind **bestanden**. Die zwei Befunde B1/B2 sind klein und nicht blockierend (Doku-Historie in der Summary; PNG-Labeldichte Panel D bei autoritativer MD-Tabelle). Kein FAIL-Rücklauf an den `coder` für Zahlen erforderlich; B1/B2 sind optionale, vom PM zu priorisierende Hinweise.

Keine Produktivdateien geändert (ausser diesem Protokoll + regenerierte `reports/` mit SHA-Vergleich in Prüfung 6), kein Commit, `wissen/` nicht angefasst.
