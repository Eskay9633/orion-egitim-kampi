"""Kural motoru ve veri kalitesi testleri."""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import HORIZONS
from market.binance import (
    candle_quality,
    is_closed,
    sanitize_klines,
    split_klines,
)
from signals import rules
from signals.forecast import forecast_all, forecast_horizon
from tests.synthetic import make_candles, make_order_book

STEP = 15 * 60_000


def raw_row(open_time: int, price: float = 10.0) -> list:
    return [
        open_time,
        f"{price:.8f}",
        f"{price * 1.01:.8f}",
        f"{price * 0.99:.8f}",
        f"{price:.8f}",
        "100.00000000",
        open_time + STEP - 1,
        "1000.00000000",
        50,
        "55.00000000",
        "550.00000000",
        "0",
    ]


class KlineHygieneTest(unittest.TestCase):
    def test_duplicates_and_broken_rows_dropped(self) -> None:
        base = 1_700_000_000_000

        rows = [
            raw_row(base),
            raw_row(base),  # tekrar
            raw_row(base + STEP),
            [base + STEP * 2, "0", "0", "0", "0", "1", 0, "1", 1, "1", "1", "0"],
            ["bozuk"],
        ]

        candles = sanitize_klines(rows, "15m")

        self.assertEqual(len(candles), 2)
        self.assertLess(candles[0]["open_time"], candles[1]["open_time"])

    def test_rows_are_sorted(self) -> None:
        base = 1_700_000_000_000

        candles = sanitize_klines(
            [raw_row(base + STEP), raw_row(base)],
            "15m",
        )

        self.assertEqual(candles[0]["open_time"], base)

    def test_forming_candle_is_separated(self) -> None:
        now = int(time.time() * 1000)

        candles = sanitize_klines(
            [raw_row(now - STEP * 2), raw_row(now - STEP), raw_row(now)],
            "15m",
        )

        closed, forming = split_klines(candles, now + 1000)

        self.assertEqual(len(closed), 2)
        self.assertIsNotNone(forming)
        self.assertFalse(is_closed(forming, now + 1000))

    def test_quality_report_flags_stale_data(self) -> None:
        now = int(time.time() * 1000)

        fresh = candle_quality(
            sanitize_klines(
                [raw_row(now - STEP * index) for index in range(4, 0, -1)],
                "15m",
            ),
            "15m",
            now,
        )

        self.assertFalse(fresh["stale"])

        old = candle_quality(
            sanitize_klines(
                [raw_row(now - STEP * index) for index in range(20, 16, -1)],
                "15m",
            ),
            "15m",
            now,
        )

        self.assertTrue(old["stale"])

    def test_quality_report_counts_gaps(self) -> None:
        now = int(time.time() * 1000)

        rows = [
            raw_row(now - STEP * 6),
            raw_row(now - STEP * 5),
            raw_row(now - STEP * 2),  # boşluk
            raw_row(now - STEP),
        ]

        report = candle_quality(sanitize_klines(rows, "15m"), "15m", now)

        self.assertEqual(report["gaps"], 1)

    def test_analysis_ignores_forming_candle(self) -> None:
        """Yarım mum göstergeleri bozmamalı."""

        from analysis.indicators import volume_ratio

        candles = make_candles(seed=3)

        forming = dict(candles[-1])
        forming["volume"] = candles[-1]["volume"] * 0.05

        closed, _ = split_klines(candles + [forming], 0)

        self.assertEqual(len(closed), len(candles))

        with_partial = volume_ratio(candles + [forming])
        without_partial = volume_ratio(candles)

        self.assertLess(with_partial, without_partial)


class RuleTest(unittest.TestCase):
    def build(
        self,
        drift: float,
        seed: int,
        noise: float = 0.006,
    ) -> dict:
        candles = {
            HORIZONS[key]["interval"]: make_candles(
                drift=drift,
                noise=noise,
                seed=seed + index,
            )
            for index, key in enumerate(("short", "medium", "long"))
        }

        book = make_order_book(
            candles[HORIZONS["short"]["interval"]][-1]["close"],
            imbalance=0.25 if drift > 0 else -0.25,
        )

        forecast = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=candles,
            order_book=book,
            trade_summary={"pressure": 0.2 if drift > 0 else -0.2},
            change_24h=4.0 if drift > 0 else -4.0,
        )

        return {
            "forecast": forecast,
            "order_book": book,
            "price": candles[HORIZONS["short"]["interval"]][-1]["close"],
        }

    def quality(self, stale: bool = False, gaps: int = 0) -> list[dict]:
        return [
            {
                "interval": interval,
                "closed_count": 200,
                "gaps": gaps,
                "stale": stale,
                "has_forming_candle": True,
            }
            for interval in ("15m", "4h", "1d")
        ]

    def ticker(self, change: float = 4.0, volume: float = 50_000_000) -> dict:
        return {
            "symbol": "TESTUSDT",
            "price": 100.0,
            "change_percent": change,
            "quote_volume": volume,
        }

    def test_healthy_uptrend_passes_rules(self) -> None:
        built = self.build(0.0008, 10)

        report = rules.evaluate(
            ticker=self.ticker(),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(),
        )

        self.assertFalse(report["blocked"])
        self.assertEqual(report["direction"], "up")
        self.assertIn("K3", report["passed"])
        self.assertGreater(report["score"], 50)
        self.assertEqual(report["verdict"]["action"], "ALIM İZLENEBİLİR")

    def test_parabolic_move_is_blocked(self) -> None:
        """Dikey yükselişte kovalama yapılmamalı."""

        built = self.build(0.004, 10)

        report = rules.evaluate(
            ticker=self.ticker(),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(),
        )

        self.assertTrue(report["blocked"])

        blocked = [
            item["code"]
            for item in report["rules"]
            if item["status"] == rules.BLOCK
        ]

        self.assertIn("K7", blocked)

    def test_stale_data_blocks_signal(self) -> None:
        built = self.build(0.0008, 20)

        report = rules.evaluate(
            ticker=self.ticker(),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(stale=True),
        )

        self.assertTrue(report["blocked"])
        self.assertEqual(report["verdict"]["action"], "UZAK DUR")
        self.assertIn("K1", [
            item["code"]
            for item in report["rules"]
            if item["status"] == rules.BLOCK
        ])

    def test_thin_liquidity_blocks_signal(self) -> None:
        built = self.build(0.0008, 30)

        report = rules.evaluate(
            ticker=self.ticker(volume=100_000),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(),
        )

        self.assertTrue(report["blocked"])

    def test_overextended_move_blocks_entry(self) -> None:
        built = self.build(0.004, 40)

        report = rules.evaluate(
            ticker=self.ticker(change=30.0),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(),
        )

        self.assertTrue(report["blocked"])

        blocked_codes = [
            item["code"]
            for item in report["rules"]
            if item["status"] == rules.BLOCK
        ]

        self.assertIn("K7", blocked_codes)

    def test_wide_spread_blocks_signal(self) -> None:
        built = self.build(0.0008, 50)

        book = dict(built["order_book"])
        book["spread_percent"] = 1.2

        report = rules.evaluate(
            ticker=self.ticker(),
            forecast=built["forecast"],
            order_book=book,
            quality_reports=self.quality(),
        )

        self.assertTrue(report["blocked"])

    def test_every_rule_reports_itself(self) -> None:
        built = self.build(0.0008, 60)

        report = rules.evaluate(
            ticker=self.ticker(),
            forecast=built["forecast"],
            order_book=built["order_book"],
            quality_reports=self.quality(),
        )

        codes = [item["code"] for item in report["rules"]]

        self.assertEqual(
            codes,
            [
                "K1", "K2", "K3", "K4", "K5", "K6",
                "K7", "K8", "K9", "K10", "K11", "K12",
                "K13", "K14", "K15",
            ],
        )

        for item in report["rules"]:
            self.assertTrue(item["detail"])
            self.assertIn(
                item["status"],
                (rules.PASS, rules.FAIL, rules.BLOCK, rules.INFO),
            )

    def test_order_book_wall_in_front_fails(self) -> None:
        candles = make_candles(drift=0.003, seed=70)
        price = candles[-1]["close"]

        book = make_order_book(price, imbalance=0.3)

        book["ask_walls"] = [
            {
                "price": price * 1.002,
                "value": 900_000.0,
                "quantity": 10.0,
                "ratio": 8.0,
                "side": "ask",
            }
        ]

        check = rules.rule_order_book(book, "up", price)

        self.assertEqual(check["status"], rules.FAIL)
        self.assertIn("duvar", check["detail"])

    def test_missing_forecast_blocks(self) -> None:
        report = rules.evaluate(
            ticker=self.ticker(),
            forecast={"horizons": {}, "consensus": {}},
            order_book=make_order_book(100.0),
            quality_reports=self.quality(),
        )

        self.assertTrue(report["blocked"])

    def test_risk_reward_rule_uses_first_target(self) -> None:
        horizon = forecast_horizon(
            symbol="TESTUSDT",
            horizon_config=HORIZONS["short"],
            candles=make_candles(drift=0.003, seed=80),
        )

        check = rules.rule_risk_reward(horizon, "up")

        self.assertIn(check["status"], (rules.PASS, rules.FAIL))
        self.assertIn("R", check["detail"])


class ConfirmationSummaryTest(unittest.TestCase):
    """Alım özeti yalnız gerçekten sağlanan onayı söyler (iki motor)."""

    CASES = (
        ("pass", "pass", "pass"),
        ("pass", "fail", "pass"),
        ("pass", "pass", "fail"),
        ("fail", "fail", "pass"),
        ("pass", "info", "fail"),
        ("fail", "fail", "fail"),
    )

    @staticmethod
    def checks(k4: str, k5: str, k6: str) -> list[dict]:
        return [
            rules.rule("K4", "Trend gücü", k4, "", 12),
            rules.rule("K5", "Hacim onayı", k5, "", 10),
            rules.rule("K6", "Emir defteri", k6, "", 10),
        ]

    def test_all_confirmed_keeps_the_old_sentence(self) -> None:
        text = rules.confirmation_summary(self.checks("pass", "pass", "pass"))
        self.assertTrue(text.startswith("Trend, hacim ve emir defteri aynı yönde"))

    def test_failed_volume_is_not_claimed(self) -> None:
        text = rules.confirmation_summary(self.checks("pass", "fail", "pass"))
        self.assertNotIn("aynı yönde", text)
        self.assertIn("onaylayan: trend ve emir defteri", text)
        self.assertIn("onaylamayan: hacim", text)

    def test_unmeasured_is_named(self) -> None:
        text = rules.confirmation_summary(self.checks("pass", "info", "fail"))
        self.assertIn("ölçülemeyen: hacim", text)
        self.assertIn("onaylamayan: emir defteri", text)

    def test_engines_agree(self) -> None:
        from tests.test_parity import NODE, run_engine

        if not NODE:
            self.skipTest("node yok")

        for case in self.CASES:
            checks = self.checks(*case)
            actual = run_engine({"mode": "confirmation", "checks": checks})
            self.assertEqual(actual["summary"], rules.confirmation_summary(checks), case)


if __name__ == "__main__":
    unittest.main()
