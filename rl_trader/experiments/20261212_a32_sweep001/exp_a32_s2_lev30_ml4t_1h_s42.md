# Experiment a32_s2_lev30_ml4t_1h_s42

- **Stufe:** P4/S2 Stake/Hebel (Basis BC*=20000 extern 1Hour) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 90 s (Log: Done in 85.6s) | **Dauer Eval (Wall-Clock):** 30 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s2_lev30_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 30 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s2_lev30_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(30.0,)`; Eval-Log `certs=[30.0]`; n_actions (meta/Log): 6
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=30
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Erwartet n_actions=6 (einzeln).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.0059177492057467095 (-0.59 %) | trade_count: 31 | mean_max_drawdown: 0.021046889857564883 (+2.10 %) | ko_rate: 0.16129032258064516
- gross_pnl_usd: 155.75755559773083 | fees_usd: 570.0 | net_pnl_usd: -414.24244440226914 | fee/gross: 3.6595 | ko_count: 5 | win_rate: 0.5161290322580645
- exit_reason_counts: {'close': 10, 'be_stop': 3, 'mid_target': 9, 'knockout': 5, 'eod': 4} | cert_counts: [31] | series_count: 7

