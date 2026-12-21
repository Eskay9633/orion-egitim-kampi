"""Zaman dilimi uyumu.

Alt dilimdeki işaret üst dilimin trendine ters ise bu sinyal
zayıftır. İki motor aynı okumayı üretmelidir.
"""

from __future__ import annotations

import unittest

from signals.rules import rule_timeframe_agreement
from signals.timeframes import build, read_frame
from tests.test_parity import NODE, differences, run_engine as run


def series(start: float, step: float, count: int = 80) -> list[dict]:
    """Sabit eğimli mum serisi üretir."""

    candles = []
    price = start

    for index in range(count):
        open_price = price
        price = price + step
        high = max(open_price, price) * 1.001
        low = min(open_price, price) * 0.999

        candles.append({
            "open": open_price,
            "high": high,
            "low": low,
            "close": price,
            "volume": 100.0,
            "open_time": index * 60000,
            "close_time": index * 60000 + 59999,
            "quote_volume": 100.0,
            "taker_buy_quote": 50.0,
        })

    return candles


class TimeframeTest(unittest.TestCase):
    def test_rising_series_reads_up(self) -> None:
        frame = read_frame("1h", series(100.0, 0.5))

        self.assertEqual(frame["direction"], "up")
        self.assertGreater(frame["separation_percent"], 0)

    def test_falling_series_reads_down(self) -> None:
        frame = read_frame("1h", series(200.0, -0.5))

        self.assertEqual(frame["direction"], "down")

    def test_flat_series_is_neutral(self) -> None:
        frame = read_frame("1h", series(100.0, 0.0))

        self.assertEqual(frame["direction"], "neutral")

    def test_short_series_is_not_read(self) -> None:
        self.assertIsNone(read_frame("1h", series(100.0, 0.5, 20)))

    def test_all_up_is_full_agreement(self) -> None:
        result = build({
            "15m": series(100.0, 0.4),
            "4h": series(100.0, 0.6),
            "1d": series(100.0, 0.8),
        }, ["15m", "4h", "1d"])

        self.assertTrue(result["available"])
        self.assertEqual(result["dominant"], "up")
        self.assertEqual(result["label"], "TAM UYUM")
        self.assertEqual(result["aligned"], 3)

    def test_higher_frame_against_is_warned(self) -> None:
        """Alt dilim yukarı, günlük aşağı: tepki hareketi uyarısı."""

        result = build({
            "15m": series(100.0, 0.9),
            "4h": series(100.0, 0.2),
            "1d": series(200.0, -1.2),
        }, ["15m", "4h", "1d"])

        self.assertTrue(
            any("ters yönde" in note for note in result["notes"]),
            result["notes"],
        )

    def test_daily_outweighs_fifteen_minute(self) -> None:
        """Günlük trend, on beş dakikalıktan ağır basmalı."""

        result = build({
            "15m": series(100.0, 0.5),
            "1d": series(200.0, -0.5),
        }, ["15m", "1d"])

        self.assertEqual(result["dominant"], "down")

    def test_single_frame_is_not_a_comparison(self) -> None:
        result = build({"1h": series(100.0, 0.5)}, ["1h"])

        self.assertFalse(result["available"])

    def test_rule_fails_when_direction_opposes_frames(self) -> None:
        frames = build({
            "15m": series(200.0, -0.5),
            "4h": series(200.0, -0.6),
            "1d": series(200.0, -0.8),
        }, ["15m", "4h", "1d"])

        check = rule_timeframe_agreement(frames, "up")

        self.assertEqual(check["code"], "K14")
        self.assertEqual(check["status"], "fail")

    def test_rule_is_informational_without_data(self) -> None:
        check = rule_timeframe_agreement(None, "up")

        self.assertEqual(check["status"], "info")
        self.assertEqual(check["weight"], 0.0)


@unittest.skipUnless(NODE, "node bulunamadı")
class TimeframeParityTest(unittest.TestCase):
    def check(self, candles_by_interval, order) -> None:
        expected = build(candles_by_interval, order)

        actual = run({
            "mode": "tape",
            "operation": "timeframes",
            "candles_by_interval": candles_by_interval,
            "order": order,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:8]))

    def test_aligned_frames_match(self) -> None:
        self.check({
            "15m": series(100.0, 0.4),
            "4h": series(100.0, 0.6),
            "1d": series(100.0, 0.8),
        }, ["15m", "4h", "1d"])

    def test_conflicting_frames_match(self) -> None:
        self.check({
            "15m": series(100.0, 0.9),
            "4h": series(100.0, 0.1),
            "1d": series(200.0, -1.2),
        }, ["15m", "4h", "1d"])

    def test_flat_frames_match(self) -> None:
        self.check({
            "15m": series(100.0, 0.0),
            "4h": series(100.0, 0.0),
        }, ["15m", "4h"])


if __name__ == "__main__":
    unittest.main()
