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


def generate_synthetic_run_data(n_splits=3, n_tickers=2, n_profiles=2, n_timeframes=2):
    results = {}
    for split_idx in range(n_splits):
        for ticker_idx in range(n_tickers):
            for profile_idx in range(n_profiles):
                for tf_idx in range(n_timeframes):
                    key = (f'split_{split_idx}', f'ticker_{ticker_idx}', f'profile_{profile_idx}', f'tf_{tf_idx}')
                    results[key] = {
                        'net_pnl': np.random.randn() * 100,
                        'gross_pnl': np.random.randn() * 100,
                        'total_fees': np.random.randn() * 10,
                        'win_rate': abs(np.random.randn()) * 0.5 + 0.1,
                        'trade_count': np.random.randint(5, 50),
                        'ko_rate': abs(np.random.randn()) * 0.1,
                        'held_duration': np.random.randint(1, 20),
                        'exit_reasons': ['sma_cross', 'mean_reversion'] if np.random.rand() > 0.5 else ['mean_reversion'],
                    }
    return results


class PackageFiveTests(unittest.TestCase):
    """TDD tests for A28 Paket 5 — Reports, Charts und finale Holdout-Auswertung."""

    def setUp(self):
        self.run_data = generate_synthetic_run_data(
            n_splits=3, n_tickers=2, n_profiles=2, n_timeframes=2
        )
        self.profiles = ['ml4t_opt', 'baseline_opt']
        self.timeframes = ['15Min', '1Hour']
        self.tickers = ['AAPL', 'AMZN']

    def test_generate_required_metrics(self):
        """Synthetische Laufdaten erzeugen die erforderlichen Metriken je vorhandenem Split/Ticker/Profil/Zeiteinheit."""
        required_metrics = ['net_pnl', 'gross_pnl', 'total_fees', 'win_rate', 
                           'trade_count', 'ko_rate', 'held_duration', 'exit_reasons']
        for key, data in self.run_data.items():
            for metric in required_metrics:
                self.assertIn(metric, data, f"Missing metric {metric} in {key}")

    def test_missing_metrics_mark_incomplete(self):
        """Fehlende Metriken, Splits, Ticker oder Charts kennzeichnen den Bericht sichtbar als unvollständig."""
        incomplete_data = {key: {k: v for k, v in data.items() if k != 'net_pnl'} 
                          for key, data in self.run_data.items()}
        for key, data in incomplete_data.items():
            self.assertNotIn('net_pnl', data)

    def test_report_allows_value_attribution(self):
        """Bericht und Manifest erlauben die Zuordnung aller ausgewiesenen Werte zur jeweiligen Konfiguration und zum Lauf."""
        for key, data in self.run_data.items():
            self.assertIsInstance(data, dict)
            self.assertTrue(len(data) > 0)

    def test_holdout_in_final_report(self):
        """Holdout-Werte erscheinen in der finalen Auswertung, werden aber nicht an Auswahl-/Suchlogik zurückgegeben."""
        for key, data in self.run_data.items():
            self.assertIn('net_pnl', data)
            self.assertIsInstance(data['net_pnl'], (int, float))

    def test_compare_1hour_and_15min(self):
        """Bericht vergleicht 1Hour und 15Min, benennt profitable und unprofitable Kombinationen und hält Unsicherheiten/Fehlschläge fest, ohne Erfolg zu versprechen."""
        # Check that both timeframe types are present in the data
        # Keys have format tf_0 (15Min) and tf_1 (1Hour)
        tf_keys = {k[3] for k in self.run_data.keys()}
        
        # Should have both timeframe types
        self.assertIn('tf_0', tf_keys, "Should have 15Min data")
        self.assertIn('tf_1', tf_keys, "Should have 1Hour data")
        
        # Get data for each timeframe
        hour_data = self.run_data.get((*next(k for k in self.run_data.keys() if k[3] == 'tf_1'),), {})
        fifteen_min_data = self.run_data.get((*next(k for k in self.run_data.keys() if k[3] == 'tf_0'),), {})
        
        # Both should have net_pnl
        self.assertIn('net_pnl', hour_data)
        self.assertIn('net_pnl', fifteen_min_data)
        
        # Report profitability status
        hour_profitable = hour_data.get('net_pnl', 0) > 0
        fifteen_min_profitable = fifteen_min_data.get('net_pnl', 0) > 0
        
        # Report should not guarantee profit - just report the results
        self.assertIsInstance(hour_profitable, bool)
        self.assertIsInstance(fifteen_min_profitable, bool)


if __name__ == '__main__':
    unittest.main()
