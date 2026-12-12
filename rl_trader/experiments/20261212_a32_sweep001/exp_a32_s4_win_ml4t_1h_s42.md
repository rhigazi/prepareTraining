# Experiment a32_s4_win_ml4t_1h_s42

- **Stufe:** P6/S4 Profil-Transfer (W 1Hour: bc20000/Stake200/voll/R0-Rewards) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `ml4t` (profiles=['ml4t']) | **TF:** 1Hour | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 74 s (Log: Done in 70.3s) | **Dauer Eval (Wall-Clock):** 12 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile ml4t --run-name a32_s4_win_ml4t_1h_s42 --timeframes 1Hour --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 200 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 20000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.05 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s4_win_ml4t_1h_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=20000; Log `BC dataset: 20000`; Log `collecting 20000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$200; config position_size=200.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.05
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: W/ml4t als A32-Neulauf (Kombination lag in A32 nur als externer Anker vor); Ergebnis reproduziert Anker-Werte praktisch exakt (53 Trades) - Determinismus-Beleg.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: 0.02832209806933759 (+2.83 %) | trade_count: 53 | mean_max_drawdown: 0.03857858583267864 (+3.86 %) | ko_rate: 0.2830188679245283
- gross_pnl_usd: 2892.5468648536316 | fees_usd: 910.0 | net_pnl_usd: 1982.5468648536316 | fee/gross: 0.3146 | ko_count: 15 | win_rate: 0.4716981132075472
- exit_reason_counts: {'knockout': 15, 'be_stop': 7, 'mid_target': 13, 'eod': 6, 'close': 12} | cert_counts: [0, 0, 0, 53] | series_count: 7

