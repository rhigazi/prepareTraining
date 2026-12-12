# Experiment a32_s2_lev60-80_ml4t_1h_s42

- **Stufe:** P4/S2 Stake/Hebel (Basis BC*=20000 extern 1Hour) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 113 s (Log: Done in 106.1s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s2_lev60-80_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s2_lev60-80_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(60.0, 80.0)`; Eval-Log `certs=[60.0, 80.0]`; n_actions (meta/Log): 10
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Erwartet n_actions=10 (Paar).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.01799204441735347 (+1.80 %) | trade_count: 54 | mean_max_drawdown: 0.04334675040104936 (+4.33 %) | ko_rate: 0.2962962962962963
- gross_pnl_usd: 2179.4431092147433 | fees_usd: 920.0 | net_pnl_usd: 1259.4431092147427 | fee/gross: 0.4221 | ko_count: 16 | win_rate: 0.4444444444444444
- exit_reason_counts: {'be_stop': 9, 'knockout': 16, 'mid_target': 11, 'eod': 6, 'close': 12} | cert_counts: [0, 54] | series_count: 7

