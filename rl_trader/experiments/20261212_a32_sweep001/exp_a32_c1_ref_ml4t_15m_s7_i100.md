# Experiment a32_c1_ref_ml4t_15m_s7_i100

- **Stufe:** P7/Bestaetigung C1 (ref R0 ml4t 15Min, 100 Iter.) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 15Min | **Seed:** 7 | **Iterationen:** 100
- **Dauer Training (Wall-Clock, Shell):** 114 s (Log: Done in 111.1s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_ref_ml4t_15m_s7_i100 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 7
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_c1_ref_ml4t_15m_s7_i100 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Registry-v2 Zeile 8.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.01324075040602898 (-1.32 %) | trade_count: 54 | mean_max_drawdown: 0.03991644675139124 (+3.99 %) | ko_rate: 0.2037037037037037
- gross_pnl_usd: 43.14747157796674 | fees_usd: 970.0 | net_pnl_usd: -926.8525284220332 | fee/gross: 22.4810 | ko_count: 11 | win_rate: 0.46296296296296297
- exit_reason_counts: {'be_stop': 14, 'mid_target': 7, 'eod': 6, 'knockout': 11, 'close': 16} | cert_counts: [0, 0, 0, 54] | series_count: 7

