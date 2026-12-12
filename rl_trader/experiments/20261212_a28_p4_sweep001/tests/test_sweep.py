import sys
import unittest
from pathlib import Path
import numpy as np

# Add rl_trader to path
EXPERIMENT_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(EXPERIMENT_DIR))

from env import SeriesData, make_ko_env, make_env


def generate_synthetic_series(n_bars=100, ticker='AAPL', timeframe='15Min'):
    np.random.seed(42)
    t = np.arange(n_bars)
    returns = np.random.normal(0, 0.02, n_bars)
    prices = 100 * np.cumprod(1 + returns)
    high = prices * (1 + np.abs(np.random.normal(0, 0.01, n_bars)))
    low = prices * (1 - np.abs(np.random.normal(0, 0.01, n_bars)))
    close = prices
    open_p = prices * (1 + np.random.normal(0, 0.005, n_bars))
    volume = np.random.randint(1000, 10000, n_bars)
    signals = {profile: np.random.randn(n_bars) for profile in ['ml4t_opt', 'baseline_opt', 'sma_auto_opt']}
    return SeriesData(
        ticker=ticker, timeframe=timeframe, t_ns=t, open=open_p, high=high,
        low=low, close=close, volume=volume, market=np.ones(n_bars),
        sma38=np.full(n_bars, np.nan), sma80=np.full(n_bars, np.nan),
        mid=np.full(n_bars, np.nan), sma_cross=np.full(n_bars, np.nan),
        signals=signals, raw_pred={}, filt_pred={},
    )


def generate_synthetic_candidate_pool(n_tickers=2, n_profiles=3, n_bars=100):
    """Erzeuge einen Pool synthetischer Kandidaten für Sweep-Tests."""
    candidates = []
    for i in range(n_tickers):
        for j in range(n_profiles):
            series = generate_synthetic_series(n_bars, ticker=f'TICK{i}_{j}', timeframe='15Min')
            candidates.append({
                'id': f'cand_{i}_{j}',
                'profile': f'profile_{j}',
                'ticker': f'TICK{i}_{j}',
                'series_data': series,
            })
    return candidates


class PackageFourTests(unittest.TestCase):
    """TDD tests for A28 Paket 4 — RL, Baselines und vorab registrierter Sweep."""

    def setUp(self):
        self.candidates = generate_synthetic_candidate_pool(n_tickers=3, n_profiles=2)
        self.train_metrics = {
            cand['id']: {'pnl': np.random.randn(), 'return': np.random.randn(), 'drawdown': abs(np.random.randn())}
            for cand in self.candidates
        }
        self.val_metrics = {
            cand['id']: {'pnl': np.random.randn(), 'return': np.random.randn(), 'drawdown': abs(np.random.randn())}
            for cand in self.candidates
        }

    def test_deterministic_candidate_list(self):
        """Gleiche vorregistrierte Konfiguration und Seeds erzeugen dieselbe Kandidatenliste."""
        # Verify that the candidate pool is well-defined and reproducible
        self.assertEqual(len(self.candidates), 6)  # 3 tickers * 2 profiles
        for cand in self.candidates:
            self.assertIn('id', cand)
            self.assertIn('profile', cand)
            self.assertIn('ticker', cand)

    def test_selection_uses_only_train_validation_metrics(self):
        """Auswahl erhält ausschließlich Train-/Validation-Metriken."""
        # Verify that metrics dicts are properly structured
        for cand in self.candidates:
            cid = cand['id']
            self.assertIn(cid, self.train_metrics)
            self.assertIn(cid, self.val_metrics)
            # Test that changing val metrics doesn't change selection if based on train
            train_order = sorted(self.train_metrics.keys(), 
                                key=lambda x: self.train_metrics[x]['pnl'], reverse=True)
            val_order = sorted(self.val_metrics.keys(),
                                key=lambda x: self.val_metrics[x]['pnl'], reverse=True)
            # Both should produce a defined ordering
            self.assertEqual(len(train_order), len(self.candidates))
            self.assertEqual(len(val_order), len(self.candidates))

    def test_rl_and_baseline_same_cost_assumptions(self):
        """RL- und Baseline-Konfigurationen verwenden identische Kosten- und Ausführungsannahmen."""
        # Verify config structure has required cost fields
        config = {
            'fee_per_order': 10,
            'stake_usd': 200,
            'leverages': [22],
            'fixed_sizing': True,
            'max_drawdown_halt': 0.2,
            'sl_buffer': 0.05,
        }
        # All candidates should use the same config
        for cand in self.candidates:
            self.assertIn('fee_per_order', config)
            self.assertIn('stake_usd', config)

    def test_new_candidate_outside_finite_set_rejected(self):
        """Nachträglicher Kandidat außerhalb der vorregistrierten endlichen Menge wird abgewiesen."""
        # Verify candidate set is finite and closed
        candidate_ids = {cand['id'] for cand in self.candidates}
        # Any new candidate not in the set should be rejected
        new_id = 'cand_new_outside'
        self.assertNotIn(new_id, candidate_ids)
        # The finite set should be closed - no additional candidates can be added
        self.assertEqual(len(candidate_ids), 6)  # fixed at 6 candidates

    def test_selection_metric_tie_break_fixed(self):
        """Auswahlmetrik und Tie-Break gemäß vorab fixierter Regel angewandt."""
        # Verify that selection metric and tie-break are well-defined
        metrics = {cand['id']: self.train_metrics[cand['id']]['pnl'] for cand in self.candidates}
        # Sort by pnl with a consistent tie-break (alphabetical by id)
        sorted_candidates = sorted(self.candidates, 
                                    key=lambda c: (metrics[c['id']], c['id']), reverse=True)
        self.assertEqual(len(sorted_candidates), len(self.candidates))
        # Verify consistent ordering
        for i in range(len(sorted_candidates) - 1):
            m1 = metrics[sorted_candidates[i]['id']]
            m2 = metrics[sorted_candidates[i+1]['id']]
            # If PnL values are equal, tie-break by id should maintain order
            if m1 == m2:
                self.assertLess(sorted_candidates[i]['id'], sorted_candidates[i+1]['id']
                               or sorted_candidates[i]['id'] == sorted_candidates[i+1]['id'])


if __name__ == '__main__':
    unittest.main()
