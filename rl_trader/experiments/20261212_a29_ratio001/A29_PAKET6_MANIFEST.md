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

## 5. Ergebnisse (nach den Läufen ergänzt, 2026-12-12)

### 5.0 Smoke (R29.01) und Hauptläufe — Ausführung

| Lauf | Kommando (Abschnitt 2) | Train-Dauer (`elapsed_sec`/`Done`) | Eval-Dauer | Exit | obs_dim | a29_ratio |
|---|---|---|---|---|---|---|
| `a29_smoke_p6_1h` | 2.1 (1 Iteration, 1Hour) | 55.6 s (real 62.9 s) | — | 0 | 68 | False |
| `a29_smoke_p6_15m` | 2.1 (1 Iteration, 15Min) | 55.2 s (real 64.9 s) | — | 0 | 68 | False |
| `a29_c0_1h` | 2.2 | 408.4 s | 49.5 s | 0 | 68 | False |
| `a29_c0_15m` | 2.2 | 435.4 s | 41.1 s | 0 | 68 | False |
| `a29_c1_1h` | 2.3 | 529.6 s | 62.0 s | 0 | 76 | True |
| `a29_c1_15m` | 2.3 | 532.5 s | 70.8 s | 0 | 76 | True |

Alle Artefakte je Hauptlauf vorhanden und nicht leer (R29.02): `checkpoint.pt`, `train_meta.json`, `learning_curve.csv/.png`, `training_run.log`, `eval/` mit 40 Dateien (`eval_metrics.json`, `eval_report.md`, `by_ticker_<split>.csv`, `by_timeframe_<split>.csv`, `trades_<split>_rl_agent.csv`, `per_series_*`, PNGs für `val/test/oot`). Trennung (R29.03): `train_meta.timeframes` je Run einstufig (`['1Hour']` bzw. `['15Min']`). OOT-Isolation (R29.04): `train_meta.oot_tickers == ['AAPL','AMZN']` in allen 4 Läufen; Eval-OOT enthält AAPL+AMZN, Val/Test enthalten keinen der beiden (Pools laut Smoke-Log: train=7, val=7, test=7, oot=2 Serien). **Kein Flat-Kollaps:** jeder Split jedes Laufs hat Trades > 0 (s. Tabellen). Alle 4 Hauptläufe + 4 Evals Exit 0.

### 5.1 Schlüsselmetriken je Lauf und Split (Agent `rl_agent`, aus `eval/eval_metrics.json`)

Netto/Gross/Fees in USD. `fee/gross` roh aus den Metriken (bei negativem Gross nicht interpretierbar). Schein-Verteilung in **allen** Läufen/Splits `[22x,30x,60x,80x] = [0,0,0,N]` mit N=`trade_count` (100 % 80x, 50 %-Größe) — s. Lücken.

#### `a29_c0_1h` (C0, 1Hour, a29_ratio=False)

| Split | Netto $ | Gross $ | Fees $ | Fee/Gross | Trades (closed/open) | Win | KO (Rate) | Mid-Exits | Ø Hold | MeanMaxDD | Exits (aus `trades_<split>_rl_agent.csv`) |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---|
| val | 2060.08 | 2990.08 | 930.00 | 0.311 | 57 (51/6) | 0.439 | 21 (0.368) | 15 | 20.9 | 0.0387 | close:15, eod:6, knockout:21, mid_target:15 |
| test | -1031.93 | -81.93 | 950.00 | 11.596 | 64 (63/1) | 0.312 | 33 (0.516) | 12 | 20.7 | 0.0670 | close:18, eod:1, knockout:33, mid_target:12 |
| oot | 4187.19 | 5377.19 | 1190.00 | 0.221 | 77 (77/0) | 0.364 | 35 (0.455) | 22 | 26.6 | 0.0921 | close:20, knockout:35, mid_target:22 |

Je Ticker (Netto $ / Trades / KO / Win / Fees $) und je Timeframe (= Gesamt, da einstufig):

| Split | Ticker | Netto $ | Gross $ | Trades | Closed/Open | KO | Win | Fees $ | MaxDD |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| val | DIA | -127.15 | -67.15 | 4 | 3/1 | 2 | 0.250 | 60.00 | 0.0178 |
| val | GOOG | 302.28 | 472.28 | 11 | 10/1 | 5 | 0.455 | 170.00 | 0.0477 |
| val | JNJ | 1216.66 | 1396.66 | 10 | 9/1 | 2 | 0.500 | 180.00 | 0.0287 |
| val | JPM | 19.74 | 109.74 | 5 | 5/0 | 1 | 0.600 | 90.00 | 0.0425 |
| val | MSFT | 427.73 | 547.73 | 8 | 7/1 | 4 | 0.500 | 120.00 | 0.0349 |
| val | NVDA | -117.82 | 52.18 | 12 | 11/1 | 7 | 0.250 | 170.00 | 0.0654 |
| val | V | 338.62 | 478.62 | 7 | 6/1 | 0 | 0.571 | 140.00 | 0.0337 |
| test | DIA | -139.62 | -39.62 | 6 | 6/0 | 2 | 0.500 | 100.00 | 0.0367 |
| test | GOOG | -299.54 | -129.54 | 12 | 11/1 | 7 | 0.250 | 170.00 | 0.0826 |
| test | JNJ | -171.56 | -1.56 | 11 | 11/0 | 5 | 0.364 | 170.00 | 0.0545 |
| test | JPM | -397.58 | -317.58 | 6 | 6/0 | 4 | 0.167 | 80.00 | 0.0602 |
| test | MSFT | 1491.17 | 1641.17 | 8 | 8/0 | 1 | 0.750 | 150.00 | 0.0208 |
| test | NVDA | -781.23 | -641.23 | 11 | 11/0 | 8 | 0.091 | 140.00 | 0.1265 |
| test | V | -733.57 | -593.57 | 10 | 10/0 | 6 | 0.200 | 140.00 | 0.0879 |
| oot | AAPL | 1808.71 | 2398.71 | 37 | 37/0 | 15 | 0.405 | 590.00 | 0.0881 |
| oot | AMZN | 2378.49 | 2978.49 | 40 | 40/0 | 20 | 0.325 | 600.00 | 0.0962 |

#### `a29_c0_15m` (C0, 15Min, a29_ratio=False)

| Split | Netto $ | Gross $ | Fees $ | Fee/Gross | Trades (closed/open) | Win | KO (Rate) | Mid-Exits | Ø Hold | MeanMaxDD | Exits (aus `trades_<split>_rl_agent.csv`) |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---|
| val | -465.76 | 424.24 | 890.00 | 2.098 | 50 (44/6) | 0.420 | 11 (0.220) | 16 | 32.6 | 0.0430 | close:17, eod:6, knockout:11, mid_target:16 |
| test | -357.22 | 412.78 | 770.00 | 1.865 | 44 (40/4) | 0.409 | 11 (0.250) | 9 | 30.4 | 0.0317 | close:20, eod:4, knockout:11, mid_target:9 |
| oot | 213.72 | 1503.72 | 1290.00 | 0.858 | 72 (70/2) | 0.500 | 15 (0.208) | 24 | 34.7 | 0.0551 | close:31, eod:2, knockout:15, mid_target:24 |

Je Ticker (Netto $ / Trades / KO / Win / Fees $) und je Timeframe (= Gesamt, da einstufig):

| Split | Ticker | Netto $ | Gross $ | Trades | Closed/Open | KO | Win | Fees $ | MaxDD |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| val | DIA | -92.09 | 7.91 | 5 | 4/1 | 0 | 0.600 | 100.00 | 0.0195 |
| val | GOOG | -798.84 | -688.84 | 7 | 6/1 | 3 | 0.000 | 110.00 | 0.0799 |
| val | JNJ | 1231.83 | 1381.83 | 8 | 7/1 | 1 | 0.750 | 150.00 | 0.0120 |
| val | JPM | 173.33 | 293.33 | 7 | 6/1 | 2 | 0.571 | 120.00 | 0.0215 |
| val | MSFT | -104.75 | -4.75 | 6 | 5/1 | 2 | 0.500 | 100.00 | 0.0294 |
| val | NVDA | 59.91 | 229.91 | 9 | 9/0 | 1 | 0.556 | 170.00 | 0.0439 |
| val | V | -935.16 | -795.16 | 8 | 7/1 | 2 | 0.000 | 140.00 | 0.0944 |
| test | DIA | 158.81 | 258.81 | 5 | 4/1 | 0 | 0.800 | 100.00 | 0.0088 |
| test | GOOG | -34.21 | 85.79 | 7 | 6/1 | 2 | 0.286 | 120.00 | 0.0500 |
| test | JNJ | -379.19 | -239.19 | 8 | 8/0 | 2 | 0.250 | 140.00 | 0.0502 |
| test | JPM | -75.40 | 4.60 | 4 | 4/0 | 0 | 0.500 | 80.00 | 0.0151 |
| test | MSFT | 274.07 | 354.07 | 5 | 4/1 | 2 | 0.400 | 80.00 | 0.0256 |
| test | NVDA | -149.34 | 0.66 | 9 | 9/0 | 3 | 0.444 | 150.00 | 0.0417 |
| test | V | -151.97 | -51.97 | 6 | 5/1 | 2 | 0.333 | 100.00 | 0.0306 |
| oot | AAPL | 106.21 | 706.21 | 34 | 33/1 | 8 | 0.500 | 600.00 | 0.0632 |
| oot | AMZN | 107.51 | 797.51 | 38 | 37/1 | 7 | 0.500 | 690.00 | 0.0470 |

#### `a29_c1_1h` (C1, 1Hour, a29_ratio=True)

| Split | Netto $ | Gross $ | Fees $ | Fee/Gross | Trades (closed/open) | Win | KO (Rate) | Mid-Exits | Ø Hold | MeanMaxDD | Exits (aus `trades_<split>_rl_agent.csv`) |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---|
| val | 2146.69 | 2856.69 | 710.00 | 0.249 | 42 (38/4) | 0.476 | 13 (0.310) | 16 | 20.0 | 0.0334 | close:9, eod:4, knockout:13, mid_target:16 |
| test | 14.50 | 754.50 | 740.00 | 0.981 | 49 (48/1) | 0.327 | 24 (0.490) | 13 | 22.3 | 0.0536 | close:11, eod:1, knockout:24, mid_target:13 |
| oot | 3209.00 | 4229.00 | 1020.00 | 0.241 | 67 (67/0) | 0.328 | 32 (0.478) | 20 | 31.2 | 0.0996 | close:15, knockout:32, mid_target:20 |

Je Ticker (Netto $ / Trades / KO / Win / Fees $) und je Timeframe (= Gesamt, da einstufig):

| Split | Ticker | Netto $ | Gross $ | Trades | Closed/Open | KO | Win | Fees $ | MaxDD |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| val | DIA | 87.83 | 157.83 | 4 | 3/1 | 1 | 0.500 | 70.00 | 0.0145 |
| val | GOOG | 457.14 | 557.14 | 7 | 7/0 | 4 | 0.429 | 100.00 | 0.0383 |
| val | JNJ | 1122.93 | 1252.93 | 7 | 7/0 | 1 | 0.571 | 130.00 | 0.0287 |
| val | JPM | 435.00 | 515.00 | 4 | 4/0 | 0 | 1.000 | 80.00 | 0.0104 |
| val | MSFT | -151.06 | -51.06 | 6 | 5/1 | 2 | 0.333 | 100.00 | 0.0495 |
| val | NVDA | -191.40 | -41.40 | 10 | 9/1 | 5 | 0.200 | 150.00 | 0.0727 |
| val | V | 386.24 | 466.24 | 4 | 3/1 | 0 | 0.750 | 80.00 | 0.0199 |
| test | DIA | 125.39 | 185.39 | 3 | 3/0 | 0 | 0.667 | 60.00 | 0.0233 |
| test | GOOG | -381.74 | -251.74 | 10 | 9/1 | 7 | 0.200 | 130.00 | 0.0832 |
| test | JNJ | 204.30 | 384.30 | 11 | 11/0 | 4 | 0.455 | 180.00 | 0.0397 |
| test | JPM | 4.67 | 74.67 | 5 | 5/0 | 3 | 0.200 | 70.00 | 0.0602 |
| test | MSFT | 1009.05 | 1119.05 | 6 | 6/0 | 1 | 0.667 | 110.00 | 0.0213 |
| test | NVDA | -647.39 | -517.39 | 10 | 10/0 | 7 | 0.100 | 130.00 | 0.1022 |
| test | V | -299.78 | -239.78 | 4 | 4/0 | 2 | 0.250 | 60.00 | 0.0452 |
| oot | AAPL | 2156.12 | 2736.12 | 36 | 36/0 | 14 | 0.417 | 580.00 | 0.1041 |
| oot | AMZN | 1052.88 | 1492.88 | 31 | 31/0 | 18 | 0.226 | 440.00 | 0.0950 |

#### `a29_c1_15m` (C1, 15Min, a29_ratio=True)

| Split | Netto $ | Gross $ | Fees $ | Fee/Gross | Trades (closed/open) | Win | KO (Rate) | Mid-Exits | Ø Hold | MeanMaxDD | Exits (aus `trades_<split>_rl_agent.csv`) |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---|
| val | -349.18 | 500.82 | 850.00 | 1.697 | 46 (41/5) | 0.413 | 7 (0.152) | 15 | 30.5 | 0.0390 | close:19, eod:5, knockout:7, mid_target:15 |
| test | -623.34 | 16.66 | 640.00 | 38.415 | 36 (32/4) | 0.389 | 8 (0.222) | 9 | 28.6 | 0.0316 | close:15, eod:4, knockout:8, mid_target:9 |
| oot | -82.24 | 947.76 | 1030.00 | 1.087 | 57 (55/2) | 0.474 | 11 (0.193) | 21 | 35.2 | 0.0623 | close:23, eod:2, knockout:11, mid_target:21 |

Je Ticker (Netto $ / Trades / KO / Win / Fees $) und je Timeframe (= Gesamt, da einstufig):

| Split | Ticker | Netto $ | Gross $ | Trades | Closed/Open | KO | Win | Fees $ | MaxDD |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|
| val | DIA | -78.60 | 1.40 | 4 | 3/1 | 0 | 0.500 | 80.00 | 0.0189 |
| val | GOOG | -700.21 | -600.21 | 6 | 6/0 | 2 | 0.000 | 100.00 | 0.0700 |
| val | JNJ | 1093.62 | 1263.62 | 9 | 8/1 | 1 | 0.667 | 170.00 | 0.0210 |
| val | JPM | 283.33 | 393.33 | 6 | 5/1 | 1 | 0.667 | 110.00 | 0.0181 |
| val | MSFT | 121.43 | 211.43 | 5 | 4/1 | 1 | 0.600 | 90.00 | 0.0203 |
| val | NVDA | -165.01 | -5.01 | 8 | 8/0 | 0 | 0.500 | 160.00 | 0.0335 |
| val | V | -903.74 | -763.74 | 8 | 7/1 | 2 | 0.000 | 140.00 | 0.0913 |
| test | DIA | 158.81 | 258.81 | 5 | 4/1 | 0 | 0.800 | 100.00 | 0.0088 |
| test | GOOG | -156.67 | -116.67 | 3 | 2/1 | 2 | 0.333 | 40.00 | 0.0267 |
| test | JNJ | -300.94 | -160.94 | 8 | 8/0 | 2 | 0.250 | 140.00 | 0.0480 |
| test | JPM | 91.65 | 151.65 | 3 | 3/0 | 0 | 0.667 | 60.00 | 0.0148 |
| test | MSFT | 151.09 | 251.09 | 6 | 5/1 | 2 | 0.333 | 100.00 | 0.0379 |
| test | NVDA | -340.20 | -250.20 | 5 | 5/0 | 1 | 0.200 | 90.00 | 0.0535 |
| test | V | -227.09 | -117.09 | 6 | 5/1 | 1 | 0.333 | 110.00 | 0.0312 |
| oot | AAPL | 474.59 | 974.59 | 28 | 27/1 | 6 | 0.536 | 500.00 | 0.0472 |
| oot | AMZN | -556.84 | -26.84 | 29 | 28/1 | 5 | 0.414 | 530.00 | 0.0775 |

### 5.2 C0-vs.-C1-Einordnung ausschließlich über `val`-Netto (R29.05)

| Timeframe | C0 `val`-Netto $ | C1 `val`-Netto $ | Differenz C1−C0 | Höheres `val`-Netto | Tie-Break (falls nötig) |
|---|---:|---:|---:|---|---|
| 1Hour | +2060.08 (57 Trades, KO-Rate 0.368, MaxDD 0.0387) | +2146.69 (42 Trades, KO-Rate 0.310, MaxDD 0.0334) | +86.62 | **C1** | nicht nötig (kein Gleichstand); Tie-Break-Kriterien würden ebenfalls C1 stützen |
| 15Min | −465.76 (50 Trades, KO-Rate 0.220, MaxDD 0.0430) | −349.18 (46 Trades, KO-Rate 0.152, MaxDD 0.0390) | +116.59 | **C1** | nicht nötig (kein Gleichstand); Tie-Break-Kriterien würden ebenfalls C1 stützen |

Test/OOT wurden **nicht** zur Auswahl verwendet (nur final berichtet, s. 5.1). Hinweis ohne Auswahlwirkung: Im 15Min-OOT liegt C0 (+213.72 $) über C1 (−82.24 $) und im 1Hour-OOT liegt C0 (+4187.19 $) über C1 (+3209.00 $) — das ändert die vorregistrierte Val-Einordnung nicht und wurde nicht gegengesteuert (kein Fischen). Für den Pflichtbericht werden gemäß Vorgabe/Entscheidungslog ausschließlich die C1-Läufe übergeben.

### 5.3 Pflichtbericht (Generator)

Kommando Abschnitt 2.5, ausgeführt 2026-12-12T11:14:46Z–11:14:52Z: **Exit 0**, „Vollständig: True | Fehlstellen: 0“. Erzeugt `reports/a29_report.md` (6.071 Byte, Status „vollständig“, Datenquellen-Tabelle 1Hour=`a29_c1_1h`, 15Min=`a29_c1_15m`) und `reports/a29_comparison.png` (4800×1350 px, DPI ≈300). Keine Fehlstellen.

### 5.4 Lücken / Beobachtungen / nächste Schritte

- **Schein-Monokultur:** In allen 4 Läufen und allen Splits ausschließlich 80x-Scheine (50 %-Größe); 22x/30x/60x nie gewählt. Die Ratio-Features (C1) ändern daran nichts (BC-Anker `bc_anchor=0.5` bzw. Regel-Policy dominiert die Scheinwahl). Keine Parameter-Nachsteuerung (kein Fischen) — nur dokumentiert.
- **KEIN Flat-Kollaps** in keinem Lauf/Split (alle `trade_count > 0`); Trainings-Episoden enthalten intermittierend 0-Trades-Iterationen, die finale Eval-Policy handelt aber in allen Splits.
- **15Min bleibt auf Val/Test negativ** (C0 und C1); 1Hour auf Val positiv, auf Test gemischt (C0 −1031.93 $, C1 +14.50 $). OOT-1Hour stark positiv, OOT-15Min schwach (C0 +213.72 $, C1 −82.24 $). Keine Auswahl daraus abgeleitet.
- **BE-Stops = 0** überall (kein `--be-trail` in der vorregistrierten Basis); Exits sind `mid_target`/`knockout`/`close`/`eod`.
- Smoke-Verzeichnisse `runs/a29_smoke_p6_1h|15m` verbleiben im Baum (nicht Teil der Generator-Eingabe).
- Bekannte Kleinigkeit aus dem Re-Review (nicht abnahmeblockierend): 5Min-Dash-Zeile in den TF-Tabellen des Berichts.
- Nächste Schritte (PM-Entscheidung, nicht Teil von Paket 6): Abnahme/Review der Läufe, Push-Sicherung des Baumstands, Entscheidung über Zurückkopieren der A29-Module in die gemeinsamen `rl_trader/`-Module.

## 6. Hash-Gegenprobe NACH den Läufen (R29.07)

Gegenprobe 2026-12-12T11:14:56Z über `checkpoint.pt`+`train_meta.json` aller Bestands-Runs in `rl_trader/runs/`: **alle 122 Dateien der Vorher-Liste (Abschnitt 4) hash-identisch unverändert** (`changed=[]`, `removed=[]`). In `rl_trader/runs/` existiert **kein** `a29_*`-Verzeichnis — A29-Läufe liegen ausschließlich im Baum (`runs/a29_c0_*`, `runs/a29_c1_*`).

Abweichung der Gesamtzahl (122 → 136): +14 Dateien = 7 neue `a28t_*`-Runs (`a28t_base_all3_1h`, `a28t_base_ml4t_1h`, `a28t_base_sma_1h`, `a28t_v8b_all3_1h`, `a28t_v8b_base_1h`, `a28t_v8b_ml4t_1h`, `a28t_v8b_sma_1h`, je `checkpoint.pt`+`train_meta.json`), die ein paralleler A28-Experimenter im selben Zeitfenster (mtime 10:38–11:12Z) in das Original-`runs/` geschrieben hat — **nicht** durch A29 verursacht und von A29 nicht berührt. Durch A29 unveränderter Bestand ist damit belegt; die `a28t_*`-Neuzugänge sind dem A28-Kontext zuzuordnen (PM klärt Reihenfolge/Push).

Neue Hashes der 14 hinzugekommenen (a28t) Dateien:

- `162c0ca0a5cfa8eb7ae536c8170fa0e8b314965b08c021666202669845387017`  rl_trader/runs/a28t_base_all3_1h/checkpoint.pt
- `4446c3109855d00c0a72eebca41fbba9e52069b62b982fbe3faad4f18eb75d6a`  rl_trader/runs/a28t_base_all3_1h/train_meta.json
- `aefe2a21458545bf46c1edb15250def95f70863d0a54fa1a70610e846c7c8d13`  rl_trader/runs/a28t_base_ml4t_1h/checkpoint.pt
- `c111a02dd37a72154ea9130cb79bb11439fa34a3c34b7e67615284145b5e7960`  rl_trader/runs/a28t_base_ml4t_1h/train_meta.json
- `70027d348971b3a21f7e573c502b7b850b66b65e1a2c012c7dd5a1a205191390`  rl_trader/runs/a28t_base_sma_1h/checkpoint.pt
- `499558c8aa45407004f4c85161115a7877b0cf8bcbffa0f9eb5eca88633ce143`  rl_trader/runs/a28t_base_sma_1h/train_meta.json
- `74ecb8a1a33fe0e7c54bbbccdcbf52fc14dae25f90d7cff3c2bddbcc73b1f241`  rl_trader/runs/a28t_v8b_all3_1h/checkpoint.pt
- `53fd1baa20a86c8403dc8da870f9abe9f5cea4e2c41145d5d818b7ba5c2aaade`  rl_trader/runs/a28t_v8b_all3_1h/train_meta.json
- `a9d776c4d722184984c2ab9ad8cee7a784c79e9c33f727c572dfd5f530361e85`  rl_trader/runs/a28t_v8b_base_1h/checkpoint.pt
- `30713ce3d58d83f19aaeea26e581f1e69c9119c480176047f01aedac6e33bb0c`  rl_trader/runs/a28t_v8b_base_1h/train_meta.json
- `e46ee466e12c983d0c6225f64dae34adf3ec379a0628ceeb344b4d38c3ae7cda`  rl_trader/runs/a28t_v8b_ml4t_1h/checkpoint.pt
- `f7325aefcdf938cc5faadeaff23bdaaa827034d21cca211ec6b6a7941c015a1d`  rl_trader/runs/a28t_v8b_ml4t_1h/train_meta.json
- `bbf1d820b38a81bb8242cd5bc6de53b27525b293434fbc57f41f50d70eabf1a2`  rl_trader/runs/a28t_v8b_sma_1h/checkpoint.pt
- `876881b9a3329531b98e53dfe10cf21867188d6bfb9a0cf90812af1d17b6f9ae`  rl_trader/runs/a28t_v8b_sma_1h/train_meta.json

## 7. Abweichungen von der Vorregistrierung

- Keine Parameter-Abweichung: gefahren wurde exakt der in Abschnitt 2 fixierte Satz (inkl. BC-Warmstart, 100 Iterationen, Seed 42).
- Einzige formale Abweichung: Abschnitt 5/6/7 wurden wie vorgesehen erst nach den Läufen ergänzt; Abschnitt 4 (Hashes VORHER) und alle Kommandos/Parameter unverändert belassen. Die Platzhalterzeile zu Abschnitt 5 wurde durch diesen Anhang ersetzt.
- Parallelbetrieb: fremde `a28t_*`-Schreibzugriffe ins Original-`runs/` während des A29-Fensters (s. Abschnitt 6) — kein A29-Einfluss, dokumentiert statt ignoriert.
- Frontmatter der Aufgaben-Datei wurde nicht geändert (nur gelesen).

## 8. Wiederherstellung der verlorenen A29-C1-Läufe (2026-12-12, exakte Replikation §2)

- **Zweck/Auftrag:** Wiederherstellung der verlorenen C1-Trainingsläufe durch exakte Replikation der vorregistrierten Kommandos aus Abschnitt 2. Keine Parameteränderung, keine neue Auswahl. Additiv C0 wurde NICHT neu gefahren (`runs/a29_c0_1h`, `runs/a29_c0_15m` existieren nicht).
- **Arbeitsverzeichnis:** `rl_trader/experiments/20261212_a29_ratio001/`; Schreibzugriffe nur in `runs/`, `reports/` und diesem Manifest-Abschnitt 8. Keine Codeänderung, kein Commit (macht PM), keine Frontmatter-Änderung in `wissen/`.
- **Datum/Zeitfenster (UTC):** 2026-12-12T14:08:38Z (Sicherung) bis 2026-12-12T14:37:51Z (Generator-Ende).

### 8.1 Sicherung der committeten Reports (vor Smoke)

| Datei | SHA-256 (committet = Backup = regeneriert) | Bytes |
|---|---|---:|
| `reports/a29_report.md` | `cbcb9ba9b96d318675f7e4838a3e44da65c8021f1add1e853732cfef2b7bdf7a` | 6071 |
| `reports/a29_comparison.png` | `e7582bf536e77da4b96a84f763c4aa966f5d7c81b216f105e7250dcd5de11a18` | 328663 |

Backup-Kopien: `runs/restore_backup_committed/a29_report.md`, `runs/restore_backup_committed/a29_comparison.png` (SHA-256 identisch zu oben). Vor den Hauptläufen geprüft: `runs/a29_c1_1h` und `runs/a29_c1_15m` existierten nicht (kein `--allow-run-overwrite` verwendet).

### 8.2 Ausgeführte Kommandos, Zeiten, Exit-Codes (exakt §2, sequenziell)

Smoke §2.1 (ohne `--a29-ratio`, je 1 Iteration):

```bash
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 1 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 1Hour --run-name a29_smoke_p6_1h
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 1 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --timeframes 15Min --run-name a29_smoke_p6_15m
```

Hauptläufe C1 §2.3 (mit `--a29-ratio`, 100 Iterationen, sonst keine weiteren Flags):

```bash
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --a29-ratio --timeframes 1Hour --run-name a29_c1_1h
python3 train_rl.py --profile ml4t --env ko --mid-mode v6 --mid-target-exit --mr-only --position-size 200 --trade-fee 10 --initial-cash 10000 --iterations 100 --seed 42 --oot-tickers AAPL,AMZN --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --a29-ratio --timeframes 15Min --run-name a29_c1_15m
```

Eval §2.4 nur C1:

```bash
python3 eval_rl.py --run-name a29_c1_1h --splits val,test,oot
python3 eval_rl.py --run-name a29_c1_15m --splits val,test,oot
```

Generator §2.5 nur bei Match (s. 8.4), nur C1-Paar mit expliziten `--eval-dir`:

```bash
python3 generate_a29_report.py --eval-dir runs/a29_c1_1h/eval --eval-dir runs/a29_c1_15m/eval --out-md reports/a29_report.md --out-png reports/a29_comparison.png
```

| Lauf | Start (UTC) | Ende (UTC) | Real-Dauer | Train-`elapsed_sec` / Log-`Done` | Eval-Dauer (Log) | Exit | obs_dim | a29_ratio |
|---|---|---|---:|---:|---:|---:|---:|---|
| `a29_smoke_p6_1h` | 2026-12-12T14:08:49Z | 2026-12-12T14:09:43Z | 54.5 s | 46.8 s | — | 0 | 68 | False |
| `a29_smoke_p6_15m` | 2026-12-12T14:09:45Z | 2026-12-12T14:10:38Z | 53.1 s | 43.6 s | — | 0 | 68 | False |
| `a29_c1_1h` (Train) | 2026-12-12T14:10:43Z | 2026-12-12T14:20:40Z | 597.3 s | 588.6 s | — | 0 | 76 | True |
| `a29_c1_15m` (Train) | 2026-12-12T14:20:45Z | 2026-12-12T14:33:26Z | 761.1 s | 745.2 s | — | 0 | 76 | True |
| `a29_c1_1h` (Eval) | 2026-12-12T14:33:29Z | 2026-12-12T14:35:31Z | 122.6 s | — | 105.2 s | 0 | 76 | True |
| `a29_c1_15m` (Eval) | 2026-12-12T14:35:31Z | 2026-12-12T14:37:30Z | 118.4 s | — | 96.7 s | 0 | 76 | True |
| Generator §2.5 | 2026-12-12T14:37:47Z | 2026-12-12T14:37:51Z | 4.3 s | — | — | 0 | — | — |

Hinweis Dauer: C1-15m-Train fiel mit 745.2 s (`elapsed_sec`) länger aus als die alte Messung in §5.0 (532.5 s); Parameter/Kommando unverändert, kein Eingriff.

Erzeugte Artefakte je Hauptlauf: `checkpoint.pt`, `train_meta.json`, `learning_curve.csv`, `learning_curve.png`, `training_run.log`, `eval/` mit je 40 Dateien (gesamt 80 Eval-Dateien für C1-1h + C1-15m).

### 8.3 Abgleich je Split (Soll §5.1 vs. Ist `eval_metrics.json`, Agent `rl_agent`)

Zähler exakt, USD auf 0.01 gerundet. Alle geprüften Kernaggregate (Netto/Gross/Fees, Trades closed/open, Win, KO, Mid-Exits, Ø Hold, MeanMaxDD) stimmen überein:

| Lauf | Split | Netto $ Ist | Netto $ Soll §5.1 | Gross $ Ist/Soll | Fees $ Ist/Soll | Trades Ist/Soll | Match |
|---|---|---:|---:|---:|---:|---|---|
| `a29_c1_1h` | val | 2146.69 | 2146.69 | 2856.69 / 2856.69 | 710.00 / 710.00 | 42 (38/4) / 42 (38/4) | ja |
| `a29_c1_1h` | test | 14.50 | 14.50 | 754.50 / 754.50 | 740.00 / 740.00 | 49 (48/1) / 49 (48/1) | ja |
| `a29_c1_1h` | oot | 3209.00 | 3209.00 | 4229.00 / 4229.00 | 1020.00 / 1020.00 | 67 (67/0) / 67 (67/0) | ja |
| `a29_c1_15m` | val | -349.18 | -349.18 | 500.82 / 500.82 | 850.00 / 850.00 | 46 (41/5) / 46 (41/5) | ja |
| `a29_c1_15m` | test | -623.34 | -623.34 | 16.66 / 16.66 | 640.00 / 640.00 | 36 (32/4) / 36 (32/4) | ja |
| `a29_c1_15m` | oot | -82.24 | -82.24 | 947.76 / 947.76 | 1030.00 / 1030.00 | 57 (55/2) / 57 (55/2) | ja |

Zusätzlich geprüft ohne Differenz: Win-Raten (1h val/test/oot 0.476/0.327/0.328; 15m 0.413/0.389/0.474), KO-Zahlen (13/24/32 bzw. 7/8/11), Mid-Exits (16/13/20 bzw. 15/9/21), Ø Hold und MeanMaxDD lt. §5.1. Die TF-Tabellen des committeten `reports/a29_report.md` (gerundete USD) entsprechen ebenfalls diesen Ist-Werten.

**Ergebnis Abgleich: MATCH ja (alle 6 Split-Aggregate exakt).**

### 8.4 Generator-Ergebnis

- Da Match: Generator §2.5 ausgeführt, Exit 0, Ausgabe „Vollständig: True | Fehlstellen: 0“, „3 Panels, 300 DPI“.
- Regeneriert vs. Backup `runs/restore_backup_committed/`: `a29_report.md` byte-identisch (MD-Diff leer, SHA-256 `cbcb9ba9b96d318675f7e4838a3e44da65c8021f1add1e853732cfef2b7bdf7a`, 6071 Byte); `a29_comparison.png` byte-identisch (SHA-256 `e7582bf536e77da4b96a84f763c4aa966f5d7c81b216f105e7250dcd5de11a18`, 328663 Byte, 4800×1350 px, DPI 299.9994 ≈300).
- Abweichung: keine. Keine Parameteränderung, keine neue Auswahl, C0 nicht neu gefahren.
