"""Canlı akış (WebSocket) dönüştürücülerinin testleri.

Gerçek Binance akış mesajlarıyla aynı biçimdeki örnekler
kullanılır; motor bunları iç veri yapısına doğru çeviriyor mu
diye bakılır. Ağ bağlantısı gerekmez.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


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


@unittest.skipUnless(NODE, "node bulunamadı")
class StreamTest(unittest.TestCase):
    def test_stream_url_forms(self) -> None:
        result = run({
            "mode": "stream",
            "operation": "url",
            "streams": ["btcusdt@kline_1m"],
        })

        self.assertIn("/ws/btcusdt@kline_1m", result["single"])
        self.assertIn("/stream?streams=", result["combined"])
        self.assertIn("wss://", result["single"])

        # Bağlantı kurulamazsa sıradaki adres denenmeli.
        self.assertNotEqual(
            result["single"].split("/ws/")[0],
            result["rotated"].split("/ws/")[0],
        )

    def test_ticker_conversion(self) -> None:
        payload = {
            "e": "24hrTicker",
            "s": "BTCUSDT",
            "c": "68000.50",
            "o": "66000.00",
            "h": "68500.00",
            "l": "65500.00",
            "p": "2000.50",
            "P": "3.03",
            "v": "12000",
            "q": "810000000",
            "n": 950000,
        }

        meta = {"base_asset": "BTC", "price_precision": 2}

        ticker = run({
            "mode": "stream",
            "operation": "ticker",
            "payload": payload,
            "meta": meta,
        })

        self.assertEqual(ticker["symbol"], "BTCUSDT")
        self.assertEqual(ticker["base_asset"], "BTC")
        self.assertAlmostEqual(ticker["price"], 68000.50)
        self.assertAlmostEqual(ticker["change_percent"], 3.03)
        self.assertAlmostEqual(ticker["quote_volume"], 810000000)
        self.assertEqual(ticker["price_precision"], 2)

        # 24 saatlik aralıktaki konum 0 ile 1 arasında olmalı.
        self.assertGreater(ticker["range_position"], 0)
        self.assertLess(ticker["range_position"], 1)

    def test_ticker_without_meta_derives_asset(self) -> None:
        ticker = run({
            "mode": "stream",
            "operation": "ticker",
            "payload": {
                "s": "PEPEUSDT",
                "c": "0.0000112",
                "o": "0.0000110",
                "h": "0.0000115",
                "l": "0.0000108",
                "p": "0",
                "P": "1.8",
                "v": "1",
                "q": "1",
            },
            "meta": None,
        })

        self.assertEqual(ticker["base_asset"], "PEPE")

    def test_candle_conversion_marks_closed(self) -> None:
        payload = {
            "e": "kline",
            "s": "BTCUSDT",
            "k": {
                "t": 1700000000000,
                "T": 1700000059999,
                "o": "100",
                "h": "105",
                "l": "99",
                "c": "104",
                "v": "10",
                "q": "1040",
                "n": 42,
                "V": "6",
                "Q": "624",
                "x": True,
            },
        }

        candle = run({
            "mode": "stream",
            "operation": "candle",
            "payload": payload,
        })

        self.assertEqual(candle["open_time"], 1700000000000)
        self.assertEqual(candle["close_time"], 1700000059999)
        self.assertAlmostEqual(candle["close"], 104)
        self.assertAlmostEqual(candle["taker_buy_quote"], 624)
        self.assertTrue(candle["closed"])

    def test_trade_side_follows_maker_flag(self) -> None:
        buy = run({
            "mode": "stream",
            "operation": "trade",
            "payload": {
                "a": 1,
                "p": "100",
                "q": "2",
                "T": 1700000000000,
                "m": False,
            },
        })

        sell = run({
            "mode": "stream",
            "operation": "trade",
            "payload": {
                "a": 2,
                "p": "100",
                "q": "2",
                "T": 1700000000000,
                "m": True,
            },
        })

        self.assertEqual(buy["side"], "buy")
        self.assertEqual(sell["side"], "sell")
        self.assertAlmostEqual(buy["quote_value"], 200)

    def test_unwrap_handles_all_shapes(self) -> None:
        combined = run({
            "mode": "stream",
            "operation": "unwrap",
            "payload": {
                "stream": "btcusdt@kline_1m",
                "data": {"e": "kline"},
            },
        })

        self.assertEqual(combined["stream"], "btcusdt@kline_1m")

        single = run({
            "mode": "stream",
            "operation": "unwrap",
            "payload": {"e": "24hrTicker", "s": "BTCUSDT"},
        })

        self.assertEqual(single["data"]["s"], "BTCUSDT")

        array = run({
            "mode": "stream",
            "operation": "unwrap",
            "payload": [{"s": "BTCUSDT"}],
        })

        self.assertEqual(array["stream"], "!ticker@arr")

    def test_connection_parses_and_reconnects(self) -> None:
        """Sahte soketle: mesaj çözülüyor, kopunca tekrar bağlanıyor."""

        result = run({
            "mode": "stream",
            "operation": "connection",
            "streams": ["btcusdt@kline_1m", "btcusdt@ticker"],
            "messages": [
                {
                    "stream": "btcusdt@kline_1m",
                    "data": {"e": "kline", "k": {"t": 1, "c": "5"}},
                },
                {"e": "24hrTicker", "s": "BTCUSDT", "c": "5"},
                "bozuk-veri-degil-json",
            ],
        })

        self.assertEqual(len(result["opened"]), 1)
        self.assertTrue(result["open_before_drop"])
        self.assertIn("open", result["statuses"])

        # İki geçerli mesaj çözülmeli, bozuk olan atlanmalı.
        self.assertEqual(len(result["received"]), 2)

        self.assertEqual(
            result["received"][0]["stream"],
            "btcusdt@kline_1m",
        )

        self.assertEqual(
            result["received"][1]["data"]["s"],
            "BTCUSDT",
        )

        self.assertIn("closed", result["statuses"])

    def test_candle_merge_updates_then_appends(self) -> None:
        base = {
            "open_time": 1000,
            "close_time": 1999,
            "open": 1,
            "high": 2,
            "low": 1,
            "close": 2,
            "volume": 5,
        }

        result = run({
            "mode": "stream",
            "operation": "merge",
            "candles": [base],
            "updates": [
                dict(base, close=3),
                dict(base, open_time=2000, close_time=2999, close=4),
                dict(base, open_time=500),
            ],
        })

        candles = result["candles"]

        # Aynı zaman damgası güncellenir, yenisi eklenir,
        # geçmişe ait mum yoksayılır.
        self.assertEqual(result["count"], 2)
        self.assertAlmostEqual(candles[0]["close"], 3)
        self.assertEqual(candles[1]["open_time"], 2000)


if __name__ == "__main__":
    unittest.main()
