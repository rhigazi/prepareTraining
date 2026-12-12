# Experiment a32_c1_ref_ml4t_15m_s42_i100

- **Stufe:** P7/Bestaetigung C1 (ref R0 ml4t 15Min, 100 Iter.) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 15Min | **Seed:** 42 | **Iterationen:** 100
- **Dauer Training (Wall-Clock, Shell):** 115 s (Log: Done in 111.8s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_ref_ml4t_15m_s42_i100 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_c1_ref_ml4t_15m_s42_i100 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Registry-v2 Zeile 6.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.01931172902982048 (-1.93 %) | trade_count: 50 | mean_max_drawdown: 0.042812880862510325 (+4.28 %) | ko_rate: 0.26
- gross_pnl_usd: -481.821032087437 | fees_usd: 870.0 | net_pnl_usd: -1351.821032087437 | fee/gross: 1.8056 | ko_count: 13 | win_rate: 0.4
- exit_reason_counts: {'be_stop': 11, 'mid_target': 7, 'eod': 5, 'knockout': 13, 'close': 14} | cert_counts: [0, 0, 0, 50] | series_count: 7

