# Experiment a32_c1_win_ml4t_1h_s42_i100

- **Stufe:** P7/Bestaetigung C1 (win W1 ml4t 1Hour, 100 Iter.) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 100
- **Dauer Training (Wall-Clock, Shell):** 115 s (Log: Done in 111.2s) | **Dauer Eval (Wall-Clock):** 13 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_c1_win_ml4t_1h_s42_i100 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 100 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_1h_s42_i100 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: Registry-v2 Zeile 1. Konfigurativ identisch mit ref 1Hour (W1=R0); Ergebnisgleichheit mit ref s42 wird in der Bestaetigungs-Summary vermerkt.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.02894046539494986 (+2.89 %) | trade_count: 59 | mean_max_drawdown: 0.03625658468405928 (+3.63 %) | ko_rate: 0.3220338983050847
- gross_pnl_usd: 3015.832577646489 | fees_usd: 990.0 | net_pnl_usd: 2025.8325776464887 | fee/gross: 0.3283 | ko_count: 19 | win_rate: 0.4406779661016949
- exit_reason_counts: {'knockout': 19, 'be_stop': 6, 'mid_target': 14, 'eod': 6, 'close': 14} | cert_counts: [0, 0, 0, 59] | series_count: 7


## eval_final (P7, nur Bestätigungssieger Seed 42)

```
python3 rl_trader/eval_rl.py --run-name a32_c1_win_ml4t_1h_s42_i100 --splits test,oot --out-dir rl_trader/runs/a32_c1_win_ml4t_1h_s42_i100/eval_final
```

- Dauer Eval (Wall-Clock): 18 s. Splits: test, oot (genau diese zwei). Keine Overrides.
- test Aggregat: mean_return -0.007239 (-0.72 %), trades 70, MaxDD 6.20 %, ko_rate 34.29 %, gross 653.24 $, fees 1160 $, net -506.76 $.
- oot Aggregat: mean_return 0.220413 (+22.04 %), trades 84, MaxDD 9.97 %, ko_rate 40.48 %, gross 5748.26 $, fees 1340 $, net +4408.26 $.
- by_ticker oot: AAPL +20.273 % (38 Trades), AMZN +23.8096 % (46 Trades). by_ticker test: AAPL/AMZN nicht enthalten (Test-Ticker DIA/GOOG/JNJ/JPM/MSFT/NVDA/V; AAPL/AMZN sind OOT-Ticker).
- Details: bestaetigung_summary.md.
