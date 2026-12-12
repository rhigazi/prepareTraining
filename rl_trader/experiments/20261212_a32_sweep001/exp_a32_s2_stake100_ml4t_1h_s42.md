# Experiment a32_s2_stake100_ml4t_1h_s42

- **Stufe:** P4/S2 Stake/Hebel (Basis BC*=20000 extern 1Hour) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 171 s (Log: Done in 167.3s) | **Dauer Eval (Wall-Clock):** 19 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s2_stake100_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 100 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s2_stake100_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$100; config position_size=100.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.0018405883349181013 (+0.18 %) | trade_count: 43 | mean_max_drawdown: 0.021676370982489028 (+2.17 %) | ko_rate: 0.3488372093023256
- gross_pnl_usd: 838.8411834442695 | fees_usd: 710.0 | net_pnl_usd: 128.84118344426952 | fee/gross: 0.8464 | ko_count: 15 | win_rate: 0.3953488372093023
- exit_reason_counts: {'knockout': 15, 'close': 10, 'be_stop': 6, 'mid_target': 8, 'eod': 4} | cert_counts: [0, 0, 0, 43] | series_count: 7

