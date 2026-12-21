"""Liste satırındaki mini grafik.

Yüzde rozeti aynı %9'u düz bir tırmanış ile sıçrayıp geri dönmüş
bir hareket için aynı gösteriyor; 24 saatlik seyir bu farkı tek
bakışta veriyor.

Buradaki asıl kural veri değil **maliyet**: mini grafik listeyi
bekletmemeli ve liste her tazelendiğinde yeniden indirilmemeli.
Satır başına bir istek ucuzdur, saniyede bir tekrarlanırsa
değildir.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market.binance as binance
from signals import service
from tests.synthetic import fake_request_json


class SparkTest(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[str] = []

        def counting(path, params=None, timeout=15):
            self.calls.append(f"{path}:{(params or {}).get('symbol')}")

            return fake_request_json(path, params, timeout)

        self._original = binance.request_json
        binance.request_json = counting

        service._spark_cache._data.clear()

        self.addCleanup(self.restore)

    def restore(self) -> None:
        binance.request_json = self._original
        service._spark_cache._data.clear()

    def test_returns_a_closing_series_per_symbol(self) -> None:
        report = service.build_spark(["BTCUSDT", "ETHUSDT"])

        self.assertEqual(report["interval"], "1h")
        self.assertEqual(
            sorted(report["series"].keys()),
            ["BTCUSDT", "ETHUSDT"],
        )

        for closes in report["series"].values():
            self.assertGreaterEqual(len(closes), 2)
            self.assertTrue(all(isinstance(x, float) for x in closes))

    def test_repeats_and_case_do_not_cost_a_request(self) -> None:
        service.build_spark(["BTCUSDT", "btcusdt", "BTCUSDT", ""])

        self.assertEqual(len(self.calls), 1)

    def test_second_call_is_served_from_cache(self) -> None:
        """Liste tazelendiğinde mini grafik yeniden indirilmez."""

        service.build_spark(["BTCUSDT", "ETHUSDT"])

        first = len(self.calls)

        service.build_spark(["BTCUSDT", "ETHUSDT"])

        self.assertEqual(len(self.calls), first)

    def test_symbol_count_is_capped(self) -> None:
        """Sınırsız sembol, sınırsız istek demektir."""

        many = [f"C{index}USDT" for index in range(200)]

        service.build_spark(many)

        self.assertLessEqual(len(self.calls), config_max())

    def test_a_failing_symbol_does_not_break_the_rest(self) -> None:
        def flaky(path, params=None, timeout=15):
            symbol = (params or {}).get("symbol")

            if symbol == "ETHUSDT":
                raise binance.MarketDataError("ulaşılamadı")

            return fake_request_json(path, params, timeout)

        binance.request_json = flaky

        report = service.build_spark(["BTCUSDT", "ETHUSDT"])

        self.assertTrue(report["series"]["BTCUSDT"])
        self.assertEqual(report["series"]["ETHUSDT"], [])


def config_max() -> int:
    from config import SPARK_MAX_SYMBOLS

    return SPARK_MAX_SYMBOLS


if __name__ == "__main__":
    unittest.main()
