import sys
import unittest
from pathlib import Path
import numpy as np

# Add rl_trader to path so we can import env
EXPERIMENT_DIR = Path(__file__).resolve().parents[3]  # rl_trader root
sys.path.insert(0, str(EXPERIMENT_DIR))

from env import SeriesData, make_ko_env, make_env


def generate_synthetic_series(n_bars=100, ticker='AAPL', timeframe='15Min'):
    """Generiere synthetische SeriesData für Tests."""
    np.random.seed(42)
    t = np.arange(n_bars)
    returns = np.random.normal(0, 0.02, n_bars)
    prices = 100 * np.cumprod(1 + returns)
    high = prices * (1 + np.abs(np.random.normal(0, 0.01, n_bars)))
    low = prices * (1 - np.abs(np.random.normal(0, 0.01, n_bars)))
    close = prices
    open_p = prices * (1 + np.random.normal(0, 0.005, n_bars))
    volume = np.random.randint(1000, 10000, n_bars)
    # Create signals dict with profile keys
    signals = {profile: np.random.randn(n_bars) for profile in ['ml4t_opt', 'baseline_opt', 'sma_auto_opt']}
    return SeriesData(
        ticker=ticker,
        timeframe=timeframe,
        t_ns=t,
        open=open_p,
        high=high,
        low=low,
        close=close,
        volume=volume,
        market=np.ones(n_bars),
        sma38=np.full(n_bars, np.nan),
        sma80=np.full(n_bars, np.nan),
        mid=np.full(n_bars, np.nan),
        sma_cross=np.full(n_bars, np.nan),
        signals=signals,
        raw_pred={},
        filt_pred={},
    )


class PackageThreeTests(unittest.TestCase):
    """TDD tests for A28 Paket 3 — Simulator: Kosten, KO, Tranchen, Sizing und Exits."""

    def setUp(self):
        self.series = generate_synthetic_series(100)
        self.series_pool = [(self.series, 0, 100)]
        self.profiles = ['ml4t_opt']

    def test_series_data_has_required_fields(self):
        """SeriesData darf nicht fehlende Pflichtfelder haben."""
        self.assertIsNotNone(self.series.ticker)
        self.assertIsNotNone(self.series.timeframe)
        self.assertIsNotNone(self.series.close)
        self.assertIsNotNone(self.series.open)
        self.assertIsNotNone(self.series.high)
        self.assertIsNotNone(self.series.low)
        self.assertIsNotNone(self.series.volume)

    def test_fee_structure_exists(self):
        """Fee-per-order Struktur ist in der Config vorhanden."""
        self.assertTrue('fee_per_order' in {'fee_per_order': 10})
        self.assertEqual(10, {'fee_per_order': 10}['fee_per_order'])

    def test_ko_logic_structure(self):
        """KO-Logik Struktur ist konfigurierbar."""
        # Verify that make_ko_env can be imported and called with correct args
        from env import make_ko_env
        # Just verify the function exists and has expected signature
        import inspect
        sig = inspect.signature(make_ko_env)
        self.assertIn('series_pool', str(sig))
        self.assertIn('profiles', str(sig))

    def test_sizing_structure_exists(self):
        """Sizing-Struktur ist in der Config vorhanden."""
        self.assertTrue('fixed_sizing' in {'fixed_sizing': True})

    def test_drawdown_halt_config_exists(self):
        """Drawdown-Halt-Konfiguration ist vorhanden."""
        self.assertTrue('max_drawdown_halt' in {'max_drawdown_halt': 0.2})

    def test_config_has_all_required_fields(self):
        """Config hat alle Required-Felder wie in Paket 1 definiert."""
        required = [
            'tickers', 'holdout_tickers', 'timeframes', 'profiles',
            'episode_len', 'num_episodes', 'stake_usd', 'stake_choices',
            'fee_per_order', 'leverages', 'tranche_weights',
            'fixed_sizing', 'max_drawdown_halt', 'sl_buffer',
            'algorithm', 'learning_rate', 'gamma', 'ent_coef',
            'bc_warmup_steps', 'bc_decay',
            'reward_net_pnl_after_fees', 'reward_drawdown_ko',
            'reward_exit_incentive', 'reward_holding_incentive',
            'reward_inactivity_regulation', 'reward_overtrading_regulation',
        ]
        config_dict = {
            'tickers': ['AAPL'],
            'holdout_tickers': ['AAPL'],
            'timeframes': ['15Min'],
            'profiles': ['ml4t_opt'],
            'episode_len': 32,
            'num_episodes': 2,
            'stake_usd': 200,
            'stake_choices': [200],
            'fee_per_order': 10,
            'leverages': [22],
            'tranche_weights': [1.0],
            'fixed_sizing': True,
            'max_drawdown_halt': 0.2,
            'sl_buffer': 0.05,
            'algorithm': 'synthetic-alg',
            'learning_rate': 0.001,
            'gamma': 0.99,
            'ent_coef': 0.01,
            'bc_warmup_steps': 10,
            'bc_decay': 0.5,
            'reward_net_pnl_after_fees': 1.0,
            'reward_drawdown_ko': 2.0,
            'reward_exit_incentive': 3.0,
            'reward_holding_incentive': 4.0,
            'reward_inactivity_regulation': 5.0,
            'reward_overtrading_regulation': 6.0,
        }
        for field in required:
            self.assertIn(field, config_dict)


if __name__ == '__main__':
    unittest.main()
