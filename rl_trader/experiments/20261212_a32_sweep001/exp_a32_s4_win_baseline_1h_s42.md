# Experiment a32_s4_win_baseline_1h_s42

- **Stufe:** P6/S4 Profil-Transfer (W 1Hour: bc20000/Stake200/voll/R0-Rewards) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `baseline` (profiles=['baseline']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 79 s (Log: Done in 75.9s) | **Dauer Eval (Wall-Clock):** 12 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile baseline --run-name a32_s4_win_baseline_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s4_win_baseline_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: T19: profiles-Liste und Serienzahlen in S4-Summary geprueft.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.02396038987872435 (+2.40 %) | trade_count: 156 | mean_max_drawdown: 0.05442012104877288 (+5.44 %) | ko_rate: 0.20512820512820512
- gross_pnl_usd: 4477.227291510706 | fees_usd: 2800.0 | net_pnl_usd: 1677.2272915107062 | fee/gross: 0.6254 | ko_count: 32 | win_rate: 0.6025641025641025
- exit_reason_counts: {'be_stop': 14, 'knockout': 32, 'close': 76, 'mid_target': 27, 'eod': 7} | cert_counts: [0, 0, 0, 156] | series_count: 7

