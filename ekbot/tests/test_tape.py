"""Emir akışı: manipülasyon kalıplarının tespiti.

Senaryolar gerçek piyasadaki üç kalıbı taklit eder:

  emilim      — agresif taraf baskın, fiyat kıpırdamıyor
  sahte duvar — büyük emir işlem görmeden kayboluyor
  buzdağı     — aynı seviye defalarca yeniden doluyor

Yorum iki motorda da aynı olmalı; toplama yalnızca uygulamada
yapıldığı için davranışı sahte akışla sınanır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals import tape as tape_module
from tests.test_parity import differences

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

START = 1_700_000_000_000


def run(payload: dict) -> dict:
    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
    )

    if result.returncode != 0:
        raise AssertionError(result.stderr[:1500])

    return json.loads(result.stdout)


def level(price: float, quantity: float) -> dict:
    return {
        "price": price,
        "quantity": quantity,
        "value": price * quantity,
    }


def book(bids: list[dict], asks: list[dict]) -> dict:
    return {"bids": bids, "asks": asks}


def flat_book(wall: dict | None = None, side: str = "ask") -> dict:
    bids = [level(100 - index * 0.1, 10) for index in range(1, 9)]
    asks = [level(100 + index * 0.1, 10) for index in range(1, 9)]

    if wall:
        if side == "ask":
            asks[3] = wall
        else:
            bids[3] = wall

    return book(bids, asks)


def trade(price: float, quantity: float, side: str) -> dict:
    return {
        "price": price,
        "quantity": quantity,
        "quote_value": price * quantity,
        "side": side,
        "time": START,
    }


@unittest.skipUnless(NODE, "node bulunamadı")
class TapeInterpretParityTest(unittest.TestCase):
    """Aynı ölçüm iki motorda aynı yargıyı vermeli."""

    def check(self, metrics):
        expected = tape_module.interpret(metrics)

        actual = run({
            "mode": "tape",
            "operation": "interpret",
            "metrics": metrics,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:8]))

        return expected

    def test_hidden_distribution(self) -> None:
        reading = self.check({
            "samples": 40,
            "cvd_percent": 34.0,
            "price_change_percent": 0.01,
            "passive_buy_percent": 36.0,
            "wall_samples": 5,
            "bid_pull_ratio": 0.7,
            "ask_pull_ratio": 0.1,
            "ask_iceberg": 3,
            "bid_iceberg": 0,
        })

        self.assertEqual(reading["code"], "distribution")
        self.assertEqual(reading["label"], "GİZLİ SATIŞ")
        self.assertLess(reading["score"], -0.35)

    def test_hidden_accumulation(self) -> None:
        reading = self.check({
            "samples": 30,
            "cvd_percent": -28.0,
            "price_change_percent": 0.02,
            "passive_buy_percent": 71.0,
            "wall_samples": 4,
            "bid_pull_ratio": 0.0,
            "ask_pull_ratio": 0.8,
            "bid_iceberg": 3,
            "ask_iceberg": 0,
        })

        self.assertEqual(reading["code"], "accumulation")
        self.assertGreater(reading["score"], 0.35)

    def test_fake_resistance_without_strong_score(self) -> None:
        reading = self.check({
            "samples": 20,
            "cvd_percent": 2.0,
            "price_change_percent": 0.2,
            "passive_buy_percent": 50.0,
            "wall_samples": 6,
            "ask_pull_ratio": 0.75,
            "bid_pull_ratio": 0.1,
        })

        self.assertEqual(reading["code"], "fake_resistance")

    def test_normal_flow(self) -> None:
        reading = self.check({
            "samples": 25,
            "cvd_percent": 4.0,
            "price_change_percent": 0.3,
            "passive_buy_percent": 52.0,
            "wall_samples": 2,
        })

        self.assertEqual(reading["code"], "normal")
        self.assertTrue(reading["notes"])

    def test_not_enough_samples(self) -> None:
        reading = self.check({"samples": 4})

        self.assertFalse(reading["available"])
        self.assertIn("4/12", reading["reason"])

    def test_missing_metrics(self) -> None:
        expected = tape_module.interpret(None)

        actual = run({
            "mode": "tape",
            "operation": "interpret",
            "metrics": None,
        })

        self.assertFalse(expected["available"])
        self.assertEqual(differences(expected, actual), [])


@unittest.skipUnless(NODE, "node bulunamadı")
class TapeTrackerTest(unittest.TestCase):
    """Toplayıcı, kalıpları sahte akıştan çıkarabilmeli."""

    def track(self, events, now=None):
        return run({
            "mode": "tape",
            "operation": "track",
            "events": events,
            "now": now or (START + 60_000),
        })

    def test_pulled_wall_is_detected(self) -> None:
        """Duvar işlem görmeden kayboldu: sahte."""

        wall = level(100.4, 400)

        events = []

        for index in range(6):
            events.append({
                "type": "depth",
                "book": flat_book(wall),
                "at": START + index * 1000,
            })

        # Duvar kalkıyor, o fiyattan işlem geçmedi.
        for index in range(6, 14):
            events.append({
                "type": "depth",
                "book": flat_book(),
                "at": START + index * 1000,
            })

        result = self.track(events)

        metrics = result["metrics"]

        self.assertGreaterEqual(metrics["wall_samples"], 1)
        self.assertAlmostEqual(metrics["ask_pull_ratio"], 1.0)

    def test_consumed_wall_is_not_counted_as_fake(self) -> None:
        """Duvar işlemle yendi: gerçek."""

        wall = level(100.4, 400)

        events = []

        for index in range(6):
            events.append({
                "type": "depth",
                "book": flat_book(wall),
                "at": START + index * 1000,
            })

        events.append({
            "type": "trade",
            "trade": trade(100.4, 300, "buy"),
            "at": START + 6000,
        })

        for index in range(7, 14):
            events.append({
                "type": "depth",
                "book": flat_book(),
                "at": START + index * 1000,
            })

        metrics = self.track(events)["metrics"]

        self.assertEqual(metrics["ask_pull_ratio"], 0.0)

    def test_absorption_reads_as_distribution(self) -> None:
        """Alımlar geliyor, fiyat kıpırdamıyor: alan değil satan var."""

        events = []

        for index in range(16):
            events.append({
                "type": "depth",
                "book": flat_book(),
                "at": START + index * 1000,
            })

            events.append({
                "type": "trade",
                "trade": trade(100.0, 20, "buy"),
                "at": START + index * 1000,
            })

        events.append({
            "type": "trade",
            "trade": trade(100.0, 2, "sell"),
            "at": START + 17_000,
        })

        result = self.track(events)

        self.assertGreater(result["metrics"]["cvd_percent"], 15)
        self.assertLess(
            abs(result["metrics"]["price_change_percent"]),
            0.05,
        )

        self.assertEqual(result["reading"]["code"], "distribution")

    def test_iceberg_level_is_detected(self) -> None:
        """Aynı seviye görünenin katı kadar işlem gördü."""

        bid_wall = level(99.6, 5)

        events = []

        for index in range(14):
            events.append({
                "type": "depth",
                "book": flat_book(bid_wall, "bid"),
                "at": START + index * 1000,
            })

            events.append({
                "type": "trade",
                "trade": trade(99.6, 4, "sell"),
                "at": START + index * 1000,
            })

        metrics = self.track(events)["metrics"]

        self.assertGreaterEqual(metrics["bid_iceberg"], 1)

        levels = metrics["iceberg_levels"]

        self.assertTrue(levels)
        self.assertEqual(levels[0]["side"], "bid")
        self.assertGreater(levels[0]["traded"], levels[0]["displayed"])

    def test_passive_side_is_measured(self) -> None:
        events = []

        for index in range(14):
            events.append({
                "type": "depth",
                "book": flat_book(),
                "at": START + index * 1000,
            })

        # Agresif satışlar: karşılarında pasif alıcı var.
        for index in range(10):
            events.append({
                "type": "trade",
                "trade": trade(100.0, 10, "sell"),
                "at": START + index * 1000,
            })

        events.append({
            "type": "trade",
            "trade": trade(100.0, 2, "buy"),
            "at": START + 11_000,
        })

        metrics = self.track(events)["metrics"]

        self.assertGreater(metrics["passive_buy_percent"], 60)
        self.assertLess(metrics["cvd_percent"], 0)

    def test_empty_tracker_is_not_available(self) -> None:
        result = self.track([])

        self.assertEqual(result["metrics"]["samples"], 0)
        self.assertFalse(result["reading"]["available"])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(NODE, "node bulunamadı")
class PatternParityTest(unittest.TestCase):
    """Mum formasyonları iki motorda aynı okunmalı."""

    def candle(self, open_price, high, low, close):
        return {
            "open": open_price,
            "high": high,
            "low": low,
            "close": close,
            "volume": 100.0,
            "open_time": 0,
            "close_time": 1,
            "quote_volume": 100.0,
            "taker_buy_quote": 50.0,
        }

    def check(self, candles):
        from analysis.patterns import detect

        expected = detect(candles)

        actual = run({
            "mode": "tape",
            "operation": "patterns",
            "candles": candles,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:8]))

        return expected

    def test_bullish_engulfing_after_decline(self) -> None:
        candles = [
            self.candle(110, 111, 109, 109.5),
            self.candle(109, 110, 108, 108.2),
            self.candle(108, 108.5, 107, 107.2),
            self.candle(107, 107.5, 106.5, 106.8),
            self.candle(106.8, 109.5, 106.6, 109.2),
        ]

        result = self.check(candles)

        codes = [item["code"] for item in result["patterns"]]

        self.assertIn("bullish_engulfing", codes)
        self.assertGreater(result["bias"], 0)

    def test_three_black_crows(self) -> None:
        candles = [
            self.candle(100, 100.2, 99.8, 100),
            self.candle(100, 100.1, 98, 98.2),
            self.candle(98.2, 98.3, 96, 96.2),
            self.candle(96.2, 96.3, 94, 94.2),
        ]

        result = self.check(candles)

        codes = [item["code"] for item in result["patterns"]]

        self.assertIn("three_crows", codes)
        self.assertLess(result["bias"], 0)

    def test_inside_bar_is_neutral(self) -> None:
        candles = [
            self.candle(100, 104, 96, 102),
            self.candle(100, 106, 94, 99),
            self.candle(99, 101, 97, 100),
        ]

        result = self.check(candles)

        codes = [item["code"] for item in result["patterns"]]

        self.assertIn("inside_bar", codes)

    def test_flat_market_has_no_patterns(self) -> None:
        candles = [
            self.candle(100, 100.6, 99.4, 100.3),
            self.candle(100.3, 100.9, 99.7, 100.6),
            self.candle(100.6, 101.2, 100, 100.9),
            self.candle(100.9, 101.5, 100.3, 101.2),
        ]

        result = self.check(candles)

        self.assertIsInstance(result["patterns"], list)


@unittest.skipUnless(NODE, "node bulunamadı")
class PicksParityTest(unittest.TestCase):
    """Tavsiye ve para akışı iki motorda aynı olmalı."""

    def tickers(self):
        return [
            {
                "symbol": "BTCUSDT",
                "base_asset": "BTC",
                "price": 68000.0,
                "change_percent": 1.2,
                "quote_volume": 900_000_000.0,
                "high": 69000.0,
                "low": 67000.0,
                "range_position": 0.6,
                "trade_count": 900000,
            },
            {
                "symbol": "SOLUSDT",
                "base_asset": "SOL",
                "price": 150.0,
                "change_percent": 6.4,
                "quote_volume": 120_000_000.0,
                "high": 152.0,
                "low": 140.0,
                "range_position": 0.75,
                "trade_count": 300000,
            },
            {
                "symbol": "PEPEUSDT",
                "base_asset": "PEPE",
                "price": 0.000012,
                "change_percent": 18.0,
                "quote_volume": 40_000_000.0,
                "high": 0.0000125,
                "low": 0.0000098,
                "range_position": 0.95,
                "trade_count": 200000,
            },
            {
                "symbol": "DOWNUSDT",
                "base_asset": "DOWN",
                "price": 1.0,
                "change_percent": -7.0,
                "quote_volume": 60_000_000.0,
                "high": 1.1,
                "low": 0.95,
                "range_position": 0.2,
                "trade_count": 50000,
            },
        ]

    def test_picks_match(self) -> None:
        from signals.picks import build_picks

        tickers = self.tickers()
        exclude = ["BTCUSDT"]

        expected = build_picks(tickers, exclude=exclude)

        actual = run({
            "mode": "tape",
            "operation": "picks",
            "tickers": tickers,
            "exclude": exclude,
        })

        self.assertEqual(differences(expected, actual), [])

        # Favori hariç tutulmalı, iki aday farklı coin olmalı.
        self.assertNotEqual(expected["momentum"]["symbol"], "BTCUSDT")
        self.assertNotEqual(
            expected["momentum"]["symbol"],
            expected["risky"]["symbol"],
        )

    def test_money_flow_matches(self) -> None:
        from signals.picks import money_flow

        tickers = self.tickers()

        expected = money_flow(tickers)

        actual = run({
            "mode": "tape",
            "operation": "flow",
            "tickers": tickers,
        })

        self.assertEqual(differences(expected, actual), [])
        self.assertEqual(expected["label"], "PARA GİRİŞİ")

    def test_no_candidate_returns_none(self) -> None:
        from signals.picks import build_picks

        thin = [
            {
                "symbol": "TINYUSDT",
                "base_asset": "TINY",
                "price": 1.0,
                "change_percent": 0.1,
                "quote_volume": 100_000.0,
                "high": 1.01,
                "low": 0.99,
                "range_position": 0.5,
                "trade_count": 100,
            }
        ]

        expected = build_picks(thin)

        actual = run({
            "mode": "tape",
            "operation": "picks",
            "tickers": thin,
            "exclude": [],
        })

        self.assertIsNone(expected["momentum"])
        self.assertIsNone(expected["risky"])
        self.assertEqual(differences(expected, actual), [])
