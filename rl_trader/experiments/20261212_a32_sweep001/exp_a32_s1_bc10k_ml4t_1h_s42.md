# Experiment a32_s1_bc10k_ml4t_1h_s42

- **Stufe:** P3/S1 BC-Dosierung | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 345 s (Log: Done in 337.4s) | **Dauer Eval (Wall-Clock):** 26 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s1_bc10k_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 10000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s1_bc10k_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=10000; Log `BC dataset: 10000`; Log `collecting 10000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.007033993306541372 (+0.70 %) | trade_count: 44 | mean_max_drawdown: 0.04173915883712257 (+4.17 %) | ko_rate: 0.5
- gross_pnl_usd: 1152.3795314578965 | fees_usd: 660.0 | net_pnl_usd: 492.3795314578964 | fee/gross: 0.5727 | ko_count: 22 | win_rate: 0.36363636363636365
- exit_reason_counts: {'knockout': 22, 'be_stop': 7, 'close': 4, 'mid_target': 7, 'eod': 4} | cert_counts: [0, 0, 0, 44] | series_count: 7

