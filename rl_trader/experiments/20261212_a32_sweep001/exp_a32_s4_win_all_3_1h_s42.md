# Experiment a32_s4_win_all_3_1h_s42

- **Stufe:** P6/S4 Profil-Transfer (W 1Hour: bc20000/Stake200/voll/R0-Rewards) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `all_3` (profiles=['ml4t', 'baseline', 'sma_auto']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 83 s (Log: Done in 78.2s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile all_3 --run-name a32_s4_win_all_3_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s4_win_all_3_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: T19: profiles-Liste (alle drei) und Serienzahlen in S4-Summary geprueft.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.015912871852313253 (+1.59 %) | trade_count: 187 | mean_max_drawdown: 0.06084002789560177 (+6.08 %) | ko_rate: 0.22459893048128343
- gross_pnl_usd: 4433.901029661946 | fees_usd: 3320.0 | net_pnl_usd: 1113.9010296619458 | fee/gross: 0.7488 | ko_count: 42 | win_rate: 0.5614973262032086
- exit_reason_counts: {'be_stop': 14, 'knockout': 42, 'close': 94, 'mid_target': 30, 'eod': 7} | cert_counts: [0, 0, 0, 187] | series_count: 7

