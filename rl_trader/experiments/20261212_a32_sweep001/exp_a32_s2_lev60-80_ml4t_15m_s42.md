# Experiment a32_s2_lev60-80_ml4t_15m_s42

- **Stufe:** P4/S2 Stake/Hebel (Basis BC*=2000 15Min) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 15Min | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 130 s (Log: Done in 125.2s) | **Dauer Eval (Wall-Clock):** 17 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s2_lev60-80_ml4t_15m_s42 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 2000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s2_lev60-80_ml4t_15m_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=2000; Log `BC dataset: 2000`; Log `collecting 2000`; BC-Log-OK (Soll>0): True
- Train `certs=(60.0, 80.0)`; Eval-Log `certs=[60.0, 80.0]`; n_actions (meta/Log): 10
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Erwartet n_actions=10 (Paar).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.00911191209534612 (-0.91 %) | trade_count: 22 | mean_max_drawdown: 0.023863163746705145 (+2.39 %) | ko_rate: 0.45454545454545453
- gross_pnl_usd: -297.8338466742337 | fees_usd: 340.0 | net_pnl_usd: -637.8338466742337 | fee/gross: 1.1416 | ko_count: 10 | win_rate: 0.2727272727272727
- exit_reason_counts: {'eod': 6, 'knockout': 10, 'be_stop': 4, 'mid_target': 2} | cert_counts: [0, 22] | series_count: 7

