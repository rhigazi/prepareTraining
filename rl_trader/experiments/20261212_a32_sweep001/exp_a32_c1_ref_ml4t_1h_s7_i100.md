# Experiment a32_c1_ref_ml4t_1h_s7_i100

- **Stufe:** P7/Bestaetigung C1 (ref R0 ml4t 1Hour, 100 Iter.) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 7 | **Iterationen:** 100
- **Dauer Training (Wall-Clock, Shell):** 114 s (Log: Done in 109.7s) | **Dauer Eval (Wall-Clock):** 12 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_ref_ml4t_1h_s7_i100 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 7
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_c1_ref_ml4t_1h_s7_i100 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Registry-v2 Zeile 4. Identisch mit win s7 (Determinismus).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.011436050776017741 (+1.14 %) | trade_count: 53 | mean_max_drawdown: 0.03932254062458492 (+3.93 %) | ko_rate: 0.2830188679245283
- gross_pnl_usd: 1710.5235543212382 | fees_usd: 910.0 | net_pnl_usd: 800.5235543212381 | fee/gross: 0.5320 | ko_count: 15 | win_rate: 0.41509433962264153
- exit_reason_counts: {'knockout': 15, 'close': 19, 'be_stop': 4, 'mid_target': 11, 'eod': 4} | cert_counts: [0, 0, 0, 53] | series_count: 7

