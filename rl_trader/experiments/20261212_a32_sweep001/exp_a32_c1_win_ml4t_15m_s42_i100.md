# Experiment a32_c1_win_ml4t_15m_s42_i100

- **Stufe:** P7/Bestaetigung C1 (win W15 ml4t 15Min, 100 Iter.) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 15Min | **Seed:** 42 | **Iterationen:** 100
- **Dauer Training (Wall-Clock, Shell):** 99 s (Log: Done in 96.0s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_win_ml4t_15m_s42_i100 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 50 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 2000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.10 --variant v8b --iterations 100 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_15m_s42_i100 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=2000; Log `BC dataset: 2000`; Log `collecting 2000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$50; config position_size=50.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.1
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Registry-v2 Zeile 5. Seed42 FLAT bei 100 Iterationen (Screening-Winner beruhte auf 1 Trade bei 60 Iterationen).

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.0 (+0.00 %) | trade_count: 0 **FLAT** | mean_max_drawdown: 0.0 (+0.00 %) | ko_rate: 0.0
- gross_pnl_usd: 0.0 | fees_usd: 0.0 | net_pnl_usd: 0.0 | fee/gross: n/a | ko_count: 0 | win_rate: 0.0
- exit_reason_counts: {} | cert_counts: [0, 0, 0, 0] | series_count: 7


## eval_final (P7, nur Bestätigungssieger Seed 42)

```
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_15m_s42_i100 --splits test,oot --out-dir rl_trader/runs/a32_c1_win_ml4t_15m_s42_i100/eval_final
```

- Dauer Eval (Wall-Clock): 19 s. Splits: test, oot (genau diese zwei). Keine Overrides.
- test Aggregat: mean_return 0.0, trades 0 FLAT, MaxDD 0, ko 0, gross 0, fees 0.
- oot Aggregat: mean_return 0.0, trades 0 FLAT; by_ticker oot AAPL 0.0/0 Trades, AMZN 0.0/0 Trades. by_ticker test: AAPL/AMZN nicht enthalten (Split-Definition, s. bestaetigung_summary.md).
- Details: bestaetigung_summary.md.
