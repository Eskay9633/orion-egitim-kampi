"""Python motoru ile JavaScript motorunun eşlik testi.

Uygulama sunucusuz çalışırken analizi tarayıcıdaki motor yapar.
Bu testler aynı sentetik veriyle iki motoru da çalıştırıp
sonuçların aynı olduğunu doğrular; biri değişip diğeri unutulursa
test kırılır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from analysis import indicators as ind
from signals import futures as futures_module
from signals import rules
from signals.forecast import forecast_all
from tests.synthetic import make_candles, make_order_book

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

TOLERANCE = 1e-7

RULE_CONFIG = {
    "minQuoteVolume": config.RULE_MIN_QUOTE_VOLUME,
    "maxSpreadPercent": config.RULE_MAX_SPREAD_PERCENT,
    "minAdx": config.RULE_MIN_ADX,
    "minVolumeRatio": config.RULE_MIN_VOLUME_RATIO,
    "minImbalance": config.RULE_MIN_IMBALANCE,
    "overextendedPercent": config.RULE_OVEREXTENDED_PERCENT,
    "maxRsi": config.RULE_MAX_RSI,
    "minRsi": config.RULE_MIN_RSI,
    "minRiskReward": config.RULE_MIN_RISK_REWARD,
    "minConfidence": config.RULE_MIN_CONFIDENCE,
    "minClosedCandles": config.RULE_MIN_CLOSED_CANDLES,
    "maxGaps": config.RULE_MAX_GAPS,
    "signalScore": config.RULE_SIGNAL_SCORE,
    "quoteSpreadWarn": config.QUOTE_SPREAD_WARN,
    "quoteSpreadAlert": config.QUOTE_SPREAD_ALERT,
    "quoteMinSources": config.QUOTE_MIN_SOURCES,
}


def run_engine(payload: dict) -> dict:
    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        raise AssertionError(
            "JavaScript motoru hata verdi:\n" + result.stderr[:2000]
        )

    return json.loads(result.stdout)


def differences(expected, actual, path="") -> list[str]:
    problems: list[str] = []

    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [f"{path}: tip farkı"]

        for key in expected:
            problems += differences(
                expected[key],
                actual.get(key),
                f"{path}.{key}",
            )

    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return [f"{path}: liste uzunluğu farklı"]

        for index, (left, right) in enumerate(zip(expected, actual)):
            problems += differences(left, right, f"{path}[{index}]")

    elif isinstance(expected, bool) or isinstance(actual, bool):
        if expected != actual:
            problems.append(f"{path}: py={expected} js={actual}")

    elif isinstance(expected, (int, float)) and isinstance(
        actual, (int, float)
    ):
        if abs(expected - actual) > max(
            TOLERANCE,
            abs(expected) * TOLERANCE,
        ):
            problems.append(f"{path}: py={expected!r} js={actual!r}")

    elif expected != actual:
        problems.append(f"{path}: py={expected!r} js={actual!r}")

    return problems


@unittest.skipUnless(NODE, "node bulunamadı")
class IndicatorParityTest(unittest.TestCase):
    def test_indicators_match(self) -> None:
        candles = make_candles(300, drift=0.002, seed=5)
        closes = [candle["close"] for candle in candles]

        expected = {
            "ema20": ind.ema_last(closes, 20),
            "ema50": ind.ema_last(closes, 50),
            "rsi": ind.rsi(closes),
            "stoch_rsi": ind.stochastic_rsi(closes),
            "macd": ind.macd(closes),
            "atr": ind.atr(candles),
            "bollinger": ind.bollinger(closes),
            "squeeze": ind.squeeze_ratio(closes),
            "adx": ind.adx(candles),
            "regression": ind.linear_regression(closes[-60:]),
            "volume_ratio": ind.volume_ratio(candles),
            "obv_trend": ind.obv_trend(candles),
            "taker": ind.taker_buy_ratio(candles),
            "vwap": ind.vwap(candles),
            "fibonacci": ind.fibonacci_levels(candles)["retracements"],
            "body": ind.candle_body_stats(candles),
            "support_resistance": ind.support_resistance(candles),
        }

        actual = run_engine({"mode": "indicators", "candles": candles})

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:10]))

    def test_volume_profile_and_swings_match(self) -> None:
        candles = make_candles(240, drift=-0.001, seed=9)

        actual = run_engine({"mode": "indicators", "candles": candles})

        profile = ind.volume_profile(candles)

        for key in ("poc", "value_high", "value_low"):
            self.assertAlmostEqual(
                profile[key],
                actual["profile"][key],
                places=6,
            )

        swings = ind.swing_points(candles)

        self.assertEqual(actual["swings"]["highs"], len(swings["highs"]))
        self.assertEqual(actual["swings"]["lows"], len(swings["lows"]))

        self.assertEqual(
            actual["swings"]["clusters"],
            len(ind.cluster_levels(swings["highs"])),
        )


@unittest.skipUnless(NODE, "node bulunamadı")
class ForecastParityTest(unittest.TestCase):
    def build(self, drifts, seed):
        candles = {}

        for index, key in enumerate(("short", "medium", "long")):
            candles[config.HORIZONS[key]["interval"]] = make_candles(
                300,
                drift=drifts[index],
                seed=seed + index,
            )

        return candles

    def check(self, drifts, seed, change_24h, imbalance, futures=None):
        candles = self.build(drifts, seed)

        book = make_order_book(
            candles[config.HORIZONS["short"]["interval"]][-1]["close"],
            imbalance=imbalance,
            wall_index=12,
        )

        trade_summary = {"pressure": imbalance * 0.7}

        expected = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=candles,
            order_book=book,
            trade_summary=trade_summary,
            change_24h=change_24h,
            futures=futures,
        )

        actual = run_engine({
            "mode": "forecast",
            "symbol": "TESTUSDT",
            "candles_by_interval": candles,
            "order_book": book,
            "trade_summary": trade_summary,
            "change_24h": change_24h,
            "futures": futures,
            "horizons": config.HORIZONS,
            "horizon_order": list(config.HORIZON_ORDER),
            "interval_minutes": config.INTERVAL_MINUTES,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:10]))

        return expected

    def test_uptrend_forecast_matches(self) -> None:
        result = self.check((0.001, 0.002, 0.001), 1, 5.0, 0.2)

        self.assertEqual(
            set(result["horizons"]),
            {"short", "medium", "long"},
        )

    def test_downtrend_forecast_matches(self) -> None:
        self.check((-0.002, -0.001, -0.003), 40, -7.0, -0.25)

    def test_flat_market_forecast_matches(self) -> None:
        self.check((0.0, 0.0, 0.0), 80, 0.4, 0.02)

    def test_forecast_with_futures_context_matches(self) -> None:
        context = futures_module.build_context(
            premium={
                "lastFundingRate": "0.0009",
                "markPrice": "100.30",
                "indexPrice": "100.00",
            },
            open_interest_history=[
                {"sumOpenInterest": "1000"},
                {"sumOpenInterest": "1150"},
            ],
            long_short={"longShortRatio": "2.9"},
            change_24h=7.0,
        )

        self.assertTrue(context["available"])

        self.check((0.002, 0.001, 0.001), 120, 7.0, 0.15, context)


@unittest.skipUnless(NODE, "node bulunamadı")
class RuleParityTest(unittest.TestCase):
    def scenario(
        self,
        drift,
        change_24h,
        volume,
        stale,
        gaps,
        seed,
        futures=None,
    ):
        candles = {}

        for index, key in enumerate(("short", "medium", "long")):
            candles[config.HORIZONS[key]["interval"]] = make_candles(
                300,
                drift=drift,
                seed=seed + index,
            )

        price = candles[config.HORIZONS["short"]["interval"]][-1]["close"]

        book = make_order_book(
            price,
            imbalance=0.2 if drift >= 0 else -0.2,
        )

        trade_summary = {"pressure": 0.15 if drift >= 0 else -0.15}

        forecast = forecast_all(
            symbol="TESTUSDT",
            candles_by_interval=candles,
            order_book=book,
            trade_summary=trade_summary,
            change_24h=change_24h,
        )

        ticker = {
            "symbol": "TESTUSDT",
            "price": price,
            "change_percent": change_24h,
            "quote_volume": volume,
        }

        quality = [
            {
                "interval": interval,
                "closed_count": 200,
                "gaps": gaps,
                "stale": stale,
                "has_forming_candle": True,
            }
            for interval in ("15m", "4h", "1d")
        ]

        expected = rules.evaluate(
            ticker=ticker,
            forecast=forecast,
            order_book=book,
            quality_reports=quality,
            futures=futures,
        )

        actual = run_engine({
            "mode": "rules",
            "ticker": ticker,
            "forecast": forecast,
            "order_book": book,
            "quality_reports": quality,
            "futures": futures,
            "config": RULE_CONFIG,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:10]))

        return expected

    def test_healthy_market_rules_match(self) -> None:
        report = self.scenario(0.0008, 4.0, 50_000_000, False, 0, 11)

        self.assertFalse(report["blocked"])

    def test_parabolic_market_rules_match(self) -> None:
        report = self.scenario(0.004, 25.0, 50_000_000, False, 0, 21)

        self.assertTrue(report["blocked"])

    def test_downtrend_rules_match(self) -> None:
        self.scenario(-0.001, -6.0, 90_000_000, False, 0, 31)

    def test_stale_data_rules_match(self) -> None:
        report = self.scenario(0.0008, 3.0, 50_000_000, True, 0, 41)

        self.assertTrue(report["blocked"])

    def test_thin_liquidity_rules_match(self) -> None:
        report = self.scenario(0.0008, 3.0, 200_000, False, 0, 51)

        self.assertTrue(report["blocked"])

    def test_gapped_data_rules_match(self) -> None:
        self.scenario(0.0008, 3.0, 50_000_000, False, 5, 61)

    def test_rules_with_futures_context_match(self) -> None:
        context = futures_module.build_context(
            premium={
                "lastFundingRate": "-0.0008",
                "markPrice": "99.90",
                "indexPrice": "100.00",
            },
            open_interest_history=[
                {"sumOpenInterest": "1200"},
                {"sumOpenInterest": "1000"},
            ],
            long_short={"longShortRatio": "0.55"},
            change_24h=-4.0,
        )

        report = self.scenario(
            -0.001,
            -4.0,
            80_000_000,
            False,
            0,
            71,
            context,
        )

        codes = [item["code"] for item in report["rules"]]

        self.assertIn("K11", codes)


@unittest.skipUnless(NODE, "node bulunamadı")
class FuturesParityTest(unittest.TestCase):
    """Vadeli bağlam iki motorda aynı okunmalı."""

    def check(self, premium, history, long_short, change_24h):
        expected = futures_module.build_context(
            premium=premium,
            open_interest_history=history,
            long_short=long_short,
            change_24h=change_24h,
        )

        actual = run_engine({
            "mode": "stream",
            "operation": "context",
            "premium": premium,
            "open_interest_history": history,
            "long_short": long_short,
            "change_24h": change_24h,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:10]))

        return expected

    def test_crowded_long_context(self) -> None:
        context = self.check(
            {
                "lastFundingRate": "0.0012",
                "markPrice": "100.40",
                "indexPrice": "100.00",
            },
            [
                {"sumOpenInterest": "900"},
                {"sumOpenInterest": "1050"},
            ],
            {"longShortRatio": "3.1"},
            8.0,
        )

        self.assertTrue(context["available"])
        self.assertLess(context["bias"], 0)

    def test_crowded_short_context(self) -> None:
        context = self.check(
            {
                "lastFundingRate": "-0.0011",
                "markPrice": "99.80",
                "indexPrice": "100.00",
            },
            [
                {"sumOpenInterest": "1300"},
                {"sumOpenInterest": "1100"},
            ],
            {"longShortRatio": "0.5"},
            -6.0,
        )

        self.assertGreater(context["bias"], 0)

    def test_balanced_context(self) -> None:
        self.check(
            {
                "lastFundingRate": "0.00005",
                "markPrice": "100.00",
                "indexPrice": "100.00",
            },
            [
                {"sumOpenInterest": "1000"},
                {"sumOpenInterest": "1005"},
            ],
            {"longShortRatio": "1.1"},
            0.5,
        )

    def test_missing_data_is_unavailable(self) -> None:
        expected = futures_module.build_context(
            premium=None,
            open_interest_history=None,
            long_short=None,
        )

        actual = run_engine({
            "mode": "stream",
            "operation": "context",
            "premium": None,
            "open_interest_history": None,
            "long_short": None,
            "change_24h": 0,
        })

        self.assertFalse(expected["available"])
        self.assertEqual(differences(expected, actual), [])


if __name__ == "__main__":
    unittest.main()
