# A29 Paket 6 — Vorregistrierungs-Manifest (Hauptläufe C0/C1)

- **Aufgabe:** A29 (Paket 6, R29.01–R29.07), Plan `wissen/aufgaben/a29-strategie-verhaeltnis-optimierung-reporting.md`
- **Entscheidungslog:** `wissen/entscheidungen/log.md` — „A29 — Paket 6 Hauptläufe vorregistriert (C0/C1 je Timeframe)“ (2026-12-12)
- **Baum (isoliert):** `rl_trader/experiments/20261212_a29_ratio001/` — alle Läufe/Schreibzugriffe nur hier (`runs/a29_*`, `reports/`); Originale unter `rl_trader/runs/` nur lesend.
- **Manifest-Startzeit (Erstanlage, VOR dem ersten Hauptlauf/Smoke):** 2026-12-12T10:35:02Z
- **Status:** VORREGISTRIERT — Änderungen nach Laufbeginn werden als Abweichung dokumentiert, nicht still ersetzt.
- **Ausführungsreihenfolge:** sequenziell, keine Parallel-Trainings: Smoke 1Hour → Smoke 15Min → C0-1H → C0-15M → C1-1H → C1-15M → Eval je Lauf → Generator (nur C1).

## 1. Fixierte Parameter (identisch für C0 und C1, außer `--a29-ratio`)

| Parameter | Wert | Herkunft |
|---|---|---|
| Profil | `ml4t` (`--profile ml4t`) | Vorgabe |
| Einsatz / Ordergebühr / Startkapital | 200 $ / 10 $ / 10000 $ (`--position-size 200 --trade-fee 10 --initial-cash 10000`) | Vorgabe (200 $/10 $); Startkapital = CLI-Default/Referenz-Meta |
| Env/Basis | `--env ko --mid-mode v6 --mid-target-exit --mr-only` | `v6_mid_base` |
| BC-Warmstart (Pflicht) | `--bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5` | Vorgabe (ohne BC Flat-Kollaps, A28-Befund) |
| Iterationen | 100 (`--iterations 100`) | Vorgabe |
| Seed | 42 (`--seed 42`) | Vorgabe |
| OOT-Ticker | `AAPL,AMZN` (`--oot-tickers AAPL,AMZN`) | Vorgabe/Plan |
| Timeframes | getrennt je Lauf (`--timeframes 1Hour` bzw. `15Min`) | Vorgabe |
| Übrige PPO-/Env-Parameter | CLI-Defaults der Baum-CLI (`train_rl.py --help`, 2026-12-12 geprüft), keine weiteren Flags | Referenz-Meta `a28s_base_ml4t_1h` deckungsgleich |
| Gerät | CPU (CLI-Default; kein `--device`-Flag gesetzt) | Umgebung |

Nur C1 setzt zusätzlich `--a29-ratio` (CLI-Flag existiert: `train_rl.py --help` zeigt `--a29-ratio`). C0 setzt es ausdrücklich nicht.

## 2. Exakte Kommandos (aus `train_rl.py --help` / `eval_rl.py --help` / `generate_a29_report.py --help` abgeleitet; Arbeitsverzeichnis = Baum)

### 2.1 Smoke je Timeframe (R29.01, je 1 Iteration auf echten Daten)

```bash
cd rl_trader/experiments/20261212_a29_ratio001
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 1 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 1Hour --run-name a29_smoke_p6_1h
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 1 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 15Min --run-name a29_smoke_p6_15m
```

Bei Fehler in einem Smoke: STOPP und Meldung, keine improvisierte Parameteränderung, keine Hauptläufe.

### 2.2 Hauptläufe C0 (Kontrolle, OHNE `--a29-ratio`)

```bash
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 1Hour --run-name a29_c0_1h
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 15Min --run-name a29_c0_15m
```

### 2.3 Hauptläufe C1 (Ratio, MIT `--a29-ratio`)

```bash
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --a29-ratio --timeframes 1Hour --run-name a29_c1_1h
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --a29-ratio --timeframes 15Min --run-name a29_c1_15m
```

### 2.4 Eval je Hauptlauf (Splits `val,test,oot` inkl. OOT AAPL+AMZN)

Env/OOT/Timeframe/Ratio werden aus dem Checkpoint übernommen (CLI-Defaults von `eval_rl.py --help`: `--run-name`, `--splits`); keine Overrides.

```bash
python3 eval_rl.py --run-name a29_c0_1h --splits val,test,oot
python3 eval_rl.py --run-name a29_c0_15m --splits val,test,oot
python3 eval_rl.py --run-name a29_c1_1h --splits val,test,oot
python3 eval_rl.py --run-name a29_c1_15m --splits val,test,oot
```

### 2.5 Pflichtbericht (nur eingefrorene C1-Paarläufe, explizite Eval-Verzeichnisse, kein Glob über C0+C1)

```bash
python3 generate_a29_report.py --eval-dir runs/a29_c1_1h/eval --eval-dir runs/a29_c1_15m/eval --out-md reports/a29_report.md --out-png reports/a29_comparison.png
```

Erwartung: Exit 0, `reports/a29_report.md` + `reports/a29_comparison.png` vollständig. Falls nicht: Fehlstellen exakt hier dokumentieren.

## 3. Auswahl- / Einordnungsregel (vorregistriert)

- C0-vs.-C1-Einordnung **ausschließlich über `val`-Netto** (`net_pnl_usd`, KO-Aggregat) je Timeframe. Tie-Break laut Plan Paket 6: niedrigere `ko_rate`, dann niedrigerer `mean_max_drawdown`, dann weniger Trades.
- Test/OOT werden nur final berichtet und steuern **keine** Auswahl. Keine Auswahl nach Test/OOT.
- Der Pflichtbericht nutzt ausschließlich die eingefrorenen **C1**-Läufe je Timeframe (Vorgabe), unabhängig vom Val-Vergleich; der Val-Vergleich wird zusätzlich im Manifest berichtet.
- Flat-Kollaps (0 Trades) oder Fehlschlag eines Laufs: dokumentieren, **nicht** expandieren/Parameter drehen (kein Fischen) — nur dieser eine vorregistrierte Satz wird gefahren.

## 4. Hash-Gegenprobe VOR den Läufen (R29.07, Bestands-Runs `rl_trader/runs/`)

SHA-256 von `checkpoint.pt` + `train_meta.json` aller Bestands-Runs, erstellt 2026-12-12T10:35Z vor Smoke/Hauptläufen (122 Dateien, 62 Run-Verzeichnisse). Gegenprobe NACH den Läufen folgt in Abschnitt 6.

```
5dd6e09a3f35f4995b9adae5671de42cd3d70e7c38139bc28d2248c8d32f085c  rl_trader/runs/_smoke_v8/checkpoint.pt
5e1be98690876402e1c9639cf7e6e29f2248a60e4ac3f333cc705da86410ca2d  rl_trader/runs/_smoke_v8/train_meta.json
784c9a5e4d1acbb1f76a3d2fecab007ef0069cecaf8761057e714e77e93b0a0b  rl_trader/runs/_smoke_v8b/checkpoint.pt
2adfebf32fd6755464fdfaf701c9f28921c67e4b99a9f285f11957b871f03b77  rl_trader/runs/_smoke_v8b/train_meta.json
4b5783a00f786dcee8ad893a1a1f062af40f35b52166a0efd72e3ab92e604bfa  rl_trader/runs/_smoke_v8c/checkpoint.pt
b0267a5fdc39a632c9fa05bb31abb8324520aefb3c5ef6c77209b90132dd2670  rl_trader/runs/_smoke_v8c/train_meta.json
7be0d4297d70bec0f3fbc570191208d5f5a3a5da35cfd0f3b1cfd47d0e995b54  rl_trader/runs/a28s_base_all3_15m/checkpoint.pt
79b8fad9cc5dc080a20948f137d8adb6e145316b43b0eaa6aa91fb6afe3deb83  rl_trader/runs/a28s_base_all3_15m/train_meta.json
0d846030c8ac50fe399a83e67114b5bbeb169fdd4c9e5e3c30daeefd6a2f0ca9  rl_trader/runs/a28s_base_all3_1h/checkpoint.pt
8af78827c781fe4a66b81daf395fcda7564936bf1110a74366eb545a2d3d0b7a  rl_trader/runs/a28s_base_all3_1h/train_meta.json
dbe2a118ed7ecfb56bab588932f3fd2be80033a19f4fb7d90d6c0d3c2d048111  rl_trader/runs/a28s_base_base_15m/checkpoint.pt
85af0031ab89757cc1bc537bfd786674dc7d122a99b614c88cb86517914e2ce1  rl_trader/runs/a28s_base_base_15m/train_meta.json
685773ca5e36c7c63d973ef8de36af32f41f17ce17a04d607adb6d1b802f754a  rl_trader/runs/a28s_base_base_15m_conf42/checkpoint.pt
71123a9e7966d7480ab67ce304d7ee54da9817a1dc61fc2fe17722cf8452457e  rl_trader/runs/a28s_base_base_15m_conf42/train_meta.json
1a4fe066a69ec8be6f6291c2ba1eecc43dee7d4f51c16611b42fa0dcdc4585a3  rl_trader/runs/a28s_base_base_15m_conf7/checkpoint.pt
b3e2c052b23721edb4b9b076e72236820730580cbc07e276163cb1be9f0f1b5c  rl_trader/runs/a28s_base_base_15m_conf7/train_meta.json
23924a554dcd2bdee629573216b8e09f607508733bf3be4f7df6745aefb1cc8f  rl_trader/runs/a28s_base_base_1h/checkpoint.pt
0edba46ecb50ae8fb1b82ebcd18a91f6e16f5d2bc76d03002cbacd5c932b4c55  rl_trader/runs/a28s_base_base_1h/train_meta.json
11d55a7255240876a7b398d9c194d9af58bfbc380167fea572be460af2c1c3a5  rl_trader/runs/a28s_base_base_1h_conf42/checkpoint.pt
bc21b3ca532e3ccc5dcd983c055dbdf3e2fbc519d5d74d867cb49d1035c40b20  rl_trader/runs/a28s_base_base_1h_conf42/train_meta.json
13b5e781410a72a682d116dfe862069db20865b83350ff38c246a5eb9711956a  rl_trader/runs/a28s_base_base_1h_conf7/checkpoint.pt
36f0440e03a833b1fd2d7f2ca39bb2881448a64e7cea8c857012ab7339ceb0af  rl_trader/runs/a28s_base_base_1h_conf7/train_meta.json
b65f39b9c4293c0c3206519096108cc5bdbe4ddfe534fbf989d80b08631ef78c  rl_trader/runs/a28s_base_ml4t_15m/checkpoint.pt
6de98c0a5883060a1573cef17d2bef1e0acaf692671448509b16ae599041c324  rl_trader/runs/a28s_base_ml4t_15m/train_meta.json
b9d07aa5a4f443a7a1160b20efa5403ac1106780df52e14f0d608a07a3a378f7  rl_trader/runs/a28s_base_ml4t_1h/checkpoint.pt
b959fba4fdcf5b73b348d8e496f0f4c29faf8ae282c1d0a80476ef566a329ae0  rl_trader/runs/a28s_base_ml4t_1h/train_meta.json
79f517085b5ca69039f3e6dfba8572e2471409e8e40b2bd2b6d52ac1f296e397  rl_trader/runs/a28s_base_sma_15m/checkpoint.pt
f289d60587f39ae8a9e02d38c45230335a156f8fa1a0e3dbf809b4cf7ffc7a59  rl_trader/runs/a28s_base_sma_15m/train_meta.json
fffa88509d0472cf752c9cb68c6841abce57bae753201965ac66e788167fb9ab  rl_trader/runs/a28s_base_sma_1h/checkpoint.pt
428efbdb81b427d7a1eabb17159f956abe1ae04ccbdf965a1acddba584bfe82a  rl_trader/runs/a28s_base_sma_1h/train_meta.json
3f8c432aa06e503a1973efe6c096afd0fdda35dd6d5365498258520d2ba34e6e  rl_trader/runs/a28s_smoke_1h/checkpoint.pt
033a22dfa5f814fa672cd323f64306bcab0a198e907cc96ff595fedccf1b1b63  rl_trader/runs/a28s_smoke_1h/train_meta.json
2de6d9de7aa686d4d15982223bd8e612ea84c1b0851ebc2145a1a92092eb1ecb  rl_trader/runs/a28s_v7a_base_15m/checkpoint.pt
fec48a26f0a9ce0e5f185c55cd798b75cd109810a5ef48e0410468e85f1b7899  rl_trader/runs/a28s_v7a_base_15m/train_meta.json
3862f8b9f899fde48ff0b1ea7459000b089ceed09919d4cec0ab76f76902dcd8  rl_trader/runs/a28s_v7a_base_15m_conf42/checkpoint.pt
a7fe60ae2fdec2da17a1db6f5d4408e2da29f9aade1862c2676f7c16ef1a3412  rl_trader/runs/a28s_v7a_base_15m_conf42/train_meta.json
12777c7f2482f9ef1d9b1f028bbf126ea58992ed78abd46c2874482d6420983b  rl_trader/runs/a28s_v7a_base_15m_conf7/checkpoint.pt
0c99b7ca1ab1eb9f04a7058d5d7579c58233eca5119e58960adb060e3d4b76fc  rl_trader/runs/a28s_v7a_base_15m_conf7/train_meta.json
69cd6e6a50c679622ceebefe8347bb2e5756529406adb5675b59bf895b845c53  rl_trader/runs/a28s_v7a_base_1h/checkpoint.pt
428b164a759d3c0b46d5c1b22e8dacddc2332aaa837cedf800677b90fcc25a50  rl_trader/runs/a28s_v7a_base_1h/train_meta.json
34d7183dd003ae3b79fa8fed8d5a976a7eba30d6b46eb18e42fd5a5913a44f24  rl_trader/runs/a28s_v7a_base_1h_conf42/checkpoint.pt
15a3cfa46ad8023b5f89e97c18bb509647b8a1df42b627f5add8b993f9c1f464  rl_trader/runs/a28s_v7a_base_1h_conf42/train_meta.json
43efa1761fcdabd9e9a196246d96c04b47efa0941857983a291b93645486ab7d  rl_trader/runs/a28s_v7a_base_1h_conf7/checkpoint.pt
0bc6c001f0debd1a9bfa3cfa3f026be4f8f9e4b63798edb72de817f9d12af56a  rl_trader/runs/a28s_v7a_base_1h_conf7/train_meta.json
6d2e2a5c1336a153860b42d5d3101e4f903ca5f63a426ccb49a1362a8c10972d  rl_trader/runs/a28s_v7b_base_15m/checkpoint.pt
d205af5899a2cd112c7e522e6a0c0fb73bbb44d8a8190bf08ea73513b93f237d  rl_trader/runs/a28s_v7b_base_15m/train_meta.json
6d2711b57acaae230ba055f9dcc060b51c2db45d875ffd9904595ea7ba358677  rl_trader/runs/a28s_v7b_base_15m_conf42/checkpoint.pt
c8a1bc6f6990eb13cc43b7c9b3d98110ac595e95f0c91513b4cfe696367a38d3  rl_trader/runs/a28s_v7b_base_15m_conf42/train_meta.json
cd7f1d4154abe2b6ce9d169928e8b62ca2afab126cf563c7e86f6568c54ec090  rl_trader/runs/a28s_v7b_base_15m_conf7/checkpoint.pt
c2846dac23eb2936b8e7cf88fa430f3d0883b2d7d0f3e1520f7f183cb002206d  rl_trader/runs/a28s_v7b_base_15m_conf7/train_meta.json
e4f1238841b5a22c016f91cb25d93392b4f6aa0cdcbf7ad381b1de088ec35d1f  rl_trader/runs/a28s_v7b_base_1h/checkpoint.pt
257c2dc60d6b66b99d839b620e8539c75dc9110bdd2444911551b571cb68fea2  rl_trader/runs/a28s_v7b_base_1h/train_meta.json
ad29cbcc415afb8caa3bd3a62d7fef5521ec7987a49d87fae9a0778d9b72cd25  rl_trader/runs/a28s_v7b_base_1h_conf42/checkpoint.pt
9c0c38c67fb9b7e13127fb231dc3fc49219268c197aa57160603e4ff6fa38928  rl_trader/runs/a28s_v7b_base_1h_conf42/train_meta.json
59fcbbd81ecc74ddc6362e74439fca2d979ef0291027f020019a3d363a9c77aa  rl_trader/runs/a28s_v7b_base_1h_conf7/checkpoint.pt
d9a0f6b4ce0ec54af5c9e0136535afb1dce1f1f74ed66400e23240313ba34896  rl_trader/runs/a28s_v7b_base_1h_conf7/train_meta.json
757988946b77151251509f8724bca7b3eaf342a6ccec46583bfd8c3d83ad5985  rl_trader/runs/a28s_v8_base_15m/checkpoint.pt
3bcdda7145b7860ed1f183e3f6b8cfd6978aaf5e2b6b1836997a47e364bc441e  rl_trader/runs/a28s_v8_base_15m/train_meta.json
d41bbd4ac1ed1d3eb1afd12dc098126b6981a2527763b042802363559730a6b4  rl_trader/runs/a28s_v8_base_1h/checkpoint.pt
a22bc794bb9f2e3a1a92ba914ebbd24abc6f395310540017673a5432536a9766  rl_trader/runs/a28s_v8_base_1h/train_meta.json
2b3b69134f1418ccd3ae48cb5bbebb486481ee4f3ea17566a02db06554a8d369  rl_trader/runs/a28s_v8b_all3_15m/checkpoint.pt
a76abb0d28cad133c3f5a16f2c784231c5df88e6fbce607b1cc2f83b0b216f6b  rl_trader/runs/a28s_v8b_all3_15m/train_meta.json
d7e6bb38dfc7ee70ca4cc4bfdde4cfc19563b0838c62b16575498f960491d82f  rl_trader/runs/a28s_v8b_all3_1h/checkpoint.pt
a63a13f5099b2ba0de1965961042feaf28d0e24d0d1a1710f58eb019d46cc9a4  rl_trader/runs/a28s_v8b_all3_1h/train_meta.json
3bc9d6d4afa92ed7c7158f60b21438ccd59006b6a407e44ae72ba1f79b6d6696  rl_trader/runs/a28s_v8b_base_15m/checkpoint.pt
681e81059b46d23feb6a6a01ea197783cbdb5d28b3d75211eb74b4fe137c9e42  rl_trader/runs/a28s_v8b_base_15m/train_meta.json
80d8b98d161281510c463c146313bc1b38fd44d5a9d198e530d8e447838f2137  rl_trader/runs/a28s_v8b_base_1h/checkpoint.pt
0932afa42d1a2ae3ef3a1ac074f14e749fb00aeeca76823c5cd26821531ee5a5  rl_trader/runs/a28s_v8b_base_1h/train_meta.json
8542679eda0387a2b6ada85182e2b767b9a42e153d294ead51cbd15314b61581  rl_trader/runs/a28s_v8b_be05_base_15m/checkpoint.pt
116a4253c24b3324400ffbf42bbced71eec40dc001aba672d7203661b4a54a21  rl_trader/runs/a28s_v8b_be05_base_15m/train_meta.json
c221ceeaacd9f12f2d6ac5536b40ebb9972b47e6d78e5959d01b5eb261953a6c  rl_trader/runs/a28s_v8b_be05_base_1h/checkpoint.pt
ad386fb507799ddab2e772e2a1be01192db8eecaf1c37a4720b36c640d3b6231  rl_trader/runs/a28s_v8b_be05_base_1h/train_meta.json
518020c43d3053871684841d3dd24752e33ca8eeb7eb60823d71c5959239dace  rl_trader/runs/a28s_v8b_be08_base_15m/checkpoint.pt
da24245010890fa07f6f36a7d28c216accffdce85a92f3b4147bf5296b42c33e  rl_trader/runs/a28s_v8b_be08_base_15m/train_meta.json
1af16b63612fd72e5385442e4d8bda7d486268af3575c579b8004908f9f70683  rl_trader/runs/a28s_v8b_be08_base_1h/checkpoint.pt
07f2676e3b5bbf2960e241e86c055df9869da5d8b6ac10e2545db5d3796ff8e9  rl_trader/runs/a28s_v8b_be08_base_1h/train_meta.json
df56bded62971a0c91558a13d7ac0463ce0fe8cc0c935000398b730a9ad25cef  rl_trader/runs/a28s_v8b_cap60_base_15m/checkpoint.pt
810b35530f31a6c62fbee7d9a3dfa4cd543396fd594a18f5a44ccbca6eaa718d  rl_trader/runs/a28s_v8b_cap60_base_15m/train_meta.json
a03a6153e7446df4fc12df0c3d0f8cfaa3c7ae996b6911d3a2858479eaf08457  rl_trader/runs/a28s_v8b_cap60_base_1h/checkpoint.pt
dfb5a4be6fb600fcfe70f8221385dd2a0a7933abe2a23a0b0256f1fc2750644f  rl_trader/runs/a28s_v8b_cap60_base_1h/train_meta.json
9be7a1d71b0248de90199af7af661f2324865b873929cdaeb4e8c6314512421d  rl_trader/runs/a28s_v8b_ent003_base_15m/checkpoint.pt
037177191f9b6119df83785d92923602cc12431e504fb06c958feb748f78f07b  rl_trader/runs/a28s_v8b_ent003_base_15m/train_meta.json
b1f2fb25e9209b86adbcf26865495ace5ee12f092679abced36c041b7f380c95  rl_trader/runs/a28s_v8b_ent003_base_1h/checkpoint.pt
6c80de012096ff221a3e6f471582a90b2c4afac47a43bbbee560e1c726653bef  rl_trader/runs/a28s_v8b_ent003_base_1h/train_meta.json
dc85f753f379aba7a6add684739ec96ed8a056071843c66b3fb3e6db8ea928c8  rl_trader/runs/a28s_v8b_gamma95_base_15m/checkpoint.pt
25b0e3891cb925b77e1d7a6fe93dd0ab8e890ac42acb40811477dd39a67ed373  rl_trader/runs/a28s_v8b_gamma95_base_15m/train_meta.json
192fca62359db571290d67f5cb8887d9774fc74bdde570fe0ea94d8418d0604a  rl_trader/runs/a28s_v8b_gamma95_base_1h/checkpoint.pt
5fd5e863231eb5ce9c81efb3562936b4a9c15b93f996a1117ea501b1c65dddd6  rl_trader/runs/a28s_v8b_gamma95_base_1h/train_meta.json
33456fcce0437a5f0e833446e3236431cb7f0a67ded5d707e6d94420a461a418  rl_trader/runs/a28s_v8b_lr1e4_base_15m/checkpoint.pt
e94e33a37a9533123496022d316eedf265920984e00345ff34911c8b2a004f1b  rl_trader/runs/a28s_v8b_lr1e4_base_15m/train_meta.json
00c673c5167288796a83f73dc98981c768e469fa4d9dab4e183c853d63f82623  rl_trader/runs/a28s_v8b_lr1e4_base_1h/checkpoint.pt
1ea5ad8523a582e80be8d1d4b304817a66dc481abe57943004d83295da3cfbaa  rl_trader/runs/a28s_v8b_lr1e4_base_1h/train_meta.json
e190032a89231d25a66b4e06a60aa5b5843dbc0542adc3334e094911f34d1eb9  rl_trader/runs/a28s_v8b_lr6e4_base_15m/checkpoint.pt
54b4785f1165cec3a7c5c4100eda0589f213e501b4a4ab663dce99994d1c79db  rl_trader/runs/a28s_v8b_lr6e4_base_15m/train_meta.json
55e2b7c8142b167b40b3b16ee1aedff68687f3d5196074e111cb6e13cc7be07d  rl_trader/runs/a28s_v8b_lr6e4_base_1h/checkpoint.pt
cd0427bb365cc28203039ced887bc5c7472492050c98cd1cc4e47703b0985bb1  rl_trader/runs/a28s_v8b_lr6e4_base_1h/train_meta.json
b45fe0f5ba510d36ffcae9241546c98b0b59cd17864671e965d96a3c7b8d4d09  rl_trader/runs/a28s_v8b_ml4t_15m/checkpoint.pt
f5207bbe65be7de92ed7c3820f777ff83bd2e83cb1c075d8eed0856c77ec2703  rl_trader/runs/a28s_v8b_ml4t_15m/train_meta.json
07da0c32b82675d1c6a2bf1bb50c120ea2ad1c2511d87e22671ad65c70f770f5  rl_trader/runs/a28s_v8b_ml4t_1h/checkpoint.pt
03f428bc194aa2bff12f5bb5cab696287871985e3495e8bff7a88b018cfab5d7  rl_trader/runs/a28s_v8b_ml4t_1h/train_meta.json
aadc27df5188d393382e98b5cb3f2dc34a4d637aceea89bdcf24cbf9c51395c6  rl_trader/runs/a28s_v8b_sma_15m/checkpoint.pt
959c0fba58f0c7d5087a82218b739d22754dcf1b72a4581bfc37b1c4d8d4c5e9  rl_trader/runs/a28s_v8b_sma_15m/train_meta.json
265b6bc243ac16d0410c2d212423a74bd8bbc6e760d54784c2245c669f843bcf  rl_trader/runs/a28s_v8b_sma_1h/checkpoint.pt
151e0befbef972f9a3f011054ed28b3b1fcba1d29dcb6efa5a00d3782312b3e7  rl_trader/runs/a28s_v8b_sma_1h/train_meta.json
a98b4ea41d93efadb17c287de4204013a273810c6c3f6f941632191d7a229b42  rl_trader/runs/a28t_base_base_1h/checkpoint.pt
c4c7843fd527f6256f3a5c86e409e0ec3677652aa5681f08b029102869329673  rl_trader/runs/a28t_base_base_1h/train_meta.json
8152ad0431051b8ac7c1ad38203765c6f85e75648297ce7cb5bba6e32b5ca6ac  rl_trader/runs/v7a_smoke/checkpoint.pt
ccb39e45571efe80d3e1fad6ef2b1f5a49537ab3022df2e21444ffd8fd6e94a8  rl_trader/runs/v7a_smoke/train_meta.json
1771a21a797684934b44db39865a4af41389172374a8992cdd5f177bd0808576  rl_trader/runs/v7a_v6mid_1h/checkpoint.pt
6fde266d8b612fbb2d1684c8a334a32324613f6b5698404c994f652016483aa2  rl_trader/runs/v7a_v6mid_1h/train_meta.json
8815fb4d13858325284ba46059fad2c50a69b9d9287326e1d15b941fa7e67ea2  rl_trader/runs/v7b_v6mid_1h/checkpoint.pt
17729b08f9b1e473f41bc17a369fc45d595ca1ead893fd237d68c1c065b8201f  rl_trader/runs/v7b_v6mid_1h/train_meta.json
427a7c4ef75592854963543efd12b2bbed4560280a390e6e82e1920972d6a8ad  rl_trader/runs/v7c_v6mid_1h/checkpoint.pt
c18d03fc433e3ef4e1f29920e51e7128211367b50a1d5b8fa2f13447ee952c84  rl_trader/runs/v7c_v6mid_1h/train_meta.json
986ec707f6ca11e18df373e08ea2acd2d617c06ca839c835f3f6fbe131856ce8  rl_trader/runs/v8_mr_latebe_1h/checkpoint.pt
e4bedff5836f4b5afa9d6f0ed241deea69e3026b4ddbab78457b37abc9d74330  rl_trader/runs/v8_mr_latebe_1h/train_meta.json
e9cc175b2d0870498a620e9ba51ad4e90a6d2cb6aa628515b03e9d2dc970fbda  rl_trader/runs/v8a_v6mid_1h/checkpoint.pt
a02c696ad4500e0d8b597b06347d6141593f7ea04919dba915055dffab77201d  rl_trader/runs/v8a_v6mid_1h/train_meta.json
00e01d9afaee5074f0497500fe5c73cd91fadb20767c143fe4f80f269d2f943a  rl_trader/runs/v8b_v6mid_1h/checkpoint.pt
91d2ce17c29668aa864c634f58fb5a9bec4c2fe328ba1a51c80382976f90a40b  rl_trader/runs/v8b_v6mid_1h/train_meta.json
93109ee60e7966f52f99cc3169b6dab150d6b4e35cabe0cf7f5184b25d74086c  rl_trader/runs/v8c_v6mid_1h/checkpoint.pt
84b201a236ea915714891f7c8cb17e2409f8b4137c58fbad94f1a4b0f94f1335  rl_trader/runs/v8c_v6mid_1h/train_meta.json
```

## 5. Ergebnisse (wird nach den Läufen ergänzt)

_Nocht keine Läufe ausgeführt (Manifest vor dem ersten Lauf angelegt)._
