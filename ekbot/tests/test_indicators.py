"""Gösterge fonksiyonlarının davranış testleri."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis import indicators as ind
from tests.synthetic import make_candles


class IndicatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.up = make_candles(drift=0.004, seed=11)
        self.down = make_candles(drift=-0.004, seed=12)
        self.flat = make_candles(drift=0.0, noise=0.001, seed=13)

    def closes(self, candles):
        return [candle["close"] for candle in candles]

    def test_ema_follows_price(self) -> None:
        closes = self.closes(self.up)

        self.assertGreater(ind.ema_last(closes, 20), ind.ema_last(closes, 50))

    def test_rsi_ranges(self) -> None:
        self.assertGreater(ind.rsi(self.closes(self.up)), 50)
        self.assertLess(ind.rsi(self.closes(self.down)), 50)

        for candles in (self.up, self.down, self.flat):
            value = ind.rsi(self.closes(candles))
            self.assertGreaterEqual(value, 0)
            self.assertLessEqual(value, 100)

    def test_rsi_series_length_matches(self) -> None:
        closes = self.closes(self.up)

        self.assertEqual(len(ind.rsi_series(closes)), len(closes))

    def test_macd_line_follows_trend(self) -> None:
        # Histogram yavaşlamayı gösterir; yönü MACD çizgisi verir.
        self.assertGreater(ind.macd(self.closes(self.up))["macd"], 0)
        self.assertLess(ind.macd(self.closes(self.down))["macd"], 0)

    def test_atr_positive(self) -> None:
        self.assertGreater(ind.atr(self.up), 0)
        self.assertEqual(ind.atr(self.up[:1]), 0.0)

    def test_bollinger_bounds(self) -> None:
        bands = ind.bollinger(self.closes(self.up))

        self.assertGreater(bands["upper"], bands["middle"])
        self.assertLess(bands["lower"], bands["middle"])

    def test_adx_directional(self) -> None:
        rising = ind.adx(self.up)
        falling = ind.adx(self.down)

        self.assertGreater(rising["plus_di"], rising["minus_di"])
        self.assertGreater(falling["minus_di"], falling["plus_di"])

    def test_linear_regression_slope_sign(self) -> None:
        self.assertGreater(
            ind.linear_regression(self.closes(self.up))["slope"],
            0,
        )

        self.assertLess(
            ind.linear_regression(self.closes(self.down))["slope"],
            0,
        )

    def test_obv_trend_direction(self) -> None:
        self.assertGreater(ind.obv_trend(self.up), 0)
        self.assertLess(ind.obv_trend(self.down), 0)

    def test_taker_ratio_bounds(self) -> None:
        value = ind.taker_buy_ratio(
            make_candles(taker_share=0.8, seed=14)
        )

        self.assertGreater(value, 0.7)
        self.assertLessEqual(value, 1.0)

    def test_volume_profile_inside_range(self) -> None:
        profile = ind.volume_profile(self.up)

        lowest = min(candle["low"] for candle in self.up)
        highest = max(candle["high"] for candle in self.up)

        self.assertGreaterEqual(profile["poc"], lowest)
        self.assertLessEqual(profile["poc"], highest)
        self.assertGreater(profile["value_high"], profile["value_low"])

    def test_swing_points_found(self) -> None:
        swings = ind.swing_points(self.up)

        self.assertTrue(swings["highs"])
        self.assertTrue(swings["lows"])

    def test_cluster_merges_close_levels(self) -> None:
        points = [
            {"price": 100.0, "index": 1},
            {"price": 100.2, "index": 2},
            {"price": 140.0, "index": 3},
        ]

        clusters = ind.cluster_levels(points, tolerance_percent=1.0)

        self.assertEqual(len(clusters), 2)
        self.assertEqual(clusters[0]["touches"], 2)

    def test_fibonacci_between_extremes(self) -> None:
        levels = ind.fibonacci_levels(self.up)

        self.assertGreater(levels["high"], levels["low"])

        for value in levels["retracements"].values():
            self.assertGreaterEqual(value, levels["low"])
            self.assertLessEqual(value, levels["high"])

    def test_empty_inputs_are_safe(self) -> None:
        self.assertEqual(ind.ema_series([], 20), [])
        self.assertEqual(ind.sma([], 5), 0.0)
        self.assertEqual(ind.atr([], 14), 0.0)
        self.assertEqual(ind.volume_profile([])["poc"], 0.0)
        self.assertEqual(ind.candle_body_stats([])["bullish_ratio"], 0.5)


if __name__ == "__main__":
    unittest.main()
