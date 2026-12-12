# Experiment a32_s3_dd0_ml4t_1h_s42

- **Stufe:** P5/S3 Reward-OFAT (Basis bc20000/Stake200/voll 1Hour) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 172 s (Log: Done in 165.1s) | **Dauer Eval (Wall-Clock):** 12 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s3_dd0_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s3_dd0_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.0, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.012360976723859749 (+1.24 %) | trade_count: 58 | mean_max_drawdown: 0.04311870063401835 (+4.31 %) | ko_rate: 0.3103448275862069
- gross_pnl_usd: 1845.2683706701814 | fees_usd: 980.0 | net_pnl_usd: 865.2683706701814 | fee/gross: 0.5311 | ko_count: 18 | win_rate: 0.43103448275862066
- exit_reason_counts: {'be_stop': 5, 'knockout': 18, 'close': 16, 'mid_target': 13, 'eod': 6} | cert_counts: [0, 0, 0, 58] | series_count: 7

