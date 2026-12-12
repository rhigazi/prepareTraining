# Experiment a32_s4_win_baseline_15m_s42

- **Stufe:** P6/S4 Profil-Transfer (W 15Min: bc2000/Stake50/voll/hlk0.10) | **Status:** ok | **Gültigkeit:** gültig
- **Profil:** `baseline` (profiles=['baseline']) | **TF:** 15Min | **Seed:** 42 | **Iterationen:** 60
- **Dauer Training (Wall-Clock, Shell):** 64 s (Log: Done in 60.2s) | **Dauer Eval (Wall-Clock):** 12 s

## Trainingsbefehl

```
python3 rl_trader/train_rl.py --profile baseline --run-name a32_s4_win_baseline_15m_s42 --timeframes 15Min --env ko --mid-mode v6 --mr-only --mid-target-exit --trade-fee 10 --position-size 50 --cert-leverages 22,30,60,80 --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-samples 2000 --bc-epochs 8 --bc-anchor 0.5 --dd-penalty 0.10 --ko-penalty 0.05 --ko-event-penalty 0.5 --high-lev-ko-penalty 0.10 --variant v8b --iterations 60 --seed 42
```

## Eval-Befehl

```
python3 rl_trader/eval_rl.py --run-name a32_s4_win_baseline_15m_s42 --splits val
```

## Log-Kernstellen / Konfiguration

- BC: bc_samples (Soll, config)=2000; Log `BC dataset: 2000`; Log `collecting 2000`; BC-Log-OK (Soll>0): True
- Train `certs=(22.0, 30.0, 60.0, 80.0)`; Eval-Log `certs=[22.0, 30.0, 60.0, 80.0]`; n_actions (meta/Log): 18
- Stake/Fee (Train-Log): fee=$10.00/order stake=$50; config position_size=50.0, trade_fee=10.0, cert_leverages=22,30,60,80
- Reward (config): dd_penalty=0.1, ko_penalty=0.05, ko_event_penalty=0.5, high_lev_ko_penalty=0.1
- Übrige Basis-Flags: --env ko --mid-mode v6 --mr-only --mid-target-exit --oot-tickers AAPL,AMZN --train-frac 0.70 --val-frac 0.15 --bc-epochs 8 --bc-anchor 0.5 --variant v8b
- Hinweis: T19: profiles-Liste und Serienzahlen in S4-Summary geprueft.

## Val-Ergebnis (splits.val.aggregate.rl_agent, greedy)

- mean_return: -0.004962652087905266 (-0.50 %) | trade_count: 17 | mean_max_drawdown: 0.0051279559591780165 (+0.51 %) | ko_rate: 0.0
- gross_pnl_usd: -7.385646153373221 | fees_usd: 340.0 | net_pnl_usd: -347.3856461533732 | fee/gross: 46.0352 | ko_count: 0 | win_rate: 0.0
- exit_reason_counts: {'mid_target': 2, 'close': 13, 'be_stop': 2} | cert_counts: [0, 0, 0, 17] | series_count: 7

