# Experiment a32_s2_lev30_ml4t_15m_s42

- **Stufe:** P4/S2 Stake/Hebel (Basis BC*=2000 15Min) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 15Min | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 74 s (Log: Done in 69.6s) | **Dauer Eval (Wall-Clock):** 11 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s2_lev30_ml4t_15m_s42 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 30 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 2000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s2_lev30_ml4t_15m_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=2000; Log `BC dataset: 2000`; Log `collecting 2000`; BC-Log-OK (Soll>0): True
- Train `certs=(30.0,)`; Eval-Log `certs=[30.0]`; n_actions (meta/Log): 6
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=30
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Erwartet n_actions=6 (einzeln).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.004594317735915137 (-0.46 %) | trade_count: 13 | mean_max_drawdown: 0.008998317239178164 (+0.90 %) | ko_rate: 0.23076923076923078
- gross_pnl_usd: -91.60224151405966 | fees_usd: 230.0 | net_pnl_usd: -321.60224151405964 | fee/gross: 2.5109 | ko_count: 3 | win_rate: 0.46153846153846156
- exit_reason_counts: {'knockout': 3, 'eod': 4, 'be_stop': 6} | cert_counts: [13] | series_count: 7

