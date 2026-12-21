"""Hız bütçesi testi.

Gerçek ağ yerine, her Binance isteğine yapay gecikme eklenir.
Böylece paralelliğin ve önbelleğin işe yaradığı, tam analizin
bütçe içinde tamamlandığı ağ olmadan kanıtlanır.
"""

from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market.binance as binance
import market.exchanges as exchanges
import news.feed as feed
from config import ANALYSIS_BUDGET_SECONDS
from signals import service
from tests.synthetic import (
    fake_exchange_price,
    fake_futures_request_json,
    fake_request_json,
)

# Mobil bağlantıda tek bir Binance isteği için kötümser süre.
LATENCY_SECONDS = 0.35


def slow_request_json(path, params=None, timeout=15):
    time.sleep(LATENCY_SECONDS)
    return fake_request_json(path, params, timeout)


def slow_futures_request_json(path, params=None, timeout=15):
    time.sleep(LATENCY_SECONDS)
    return fake_futures_request_json(path, params, timeout)


def slow_exchange_price(exchange, symbol):
    """Diğer borsalar da gecikmeli yanıt verir."""

    time.sleep(LATENCY_SECONDS)
    return fake_exchange_price(exchange, symbol)


class SpeedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.original = binance.request_json
        cls.original_futures = binance.futures_request_json
        cls.original_exchange = exchanges.fetch_price

        binance.request_json = slow_request_json
        binance.futures_request_json = slow_futures_request_json
        exchanges.fetch_price = slow_exchange_price
        binance._exchange_cache["expires_at"] = 0.0
        binance.get_spot_symbols(force_refresh=True)

        feed._cache["created_at"] = time.time()
        feed._cache["items"] = []
        feed._cache["errors"] = []

    @classmethod
    def tearDownClass(cls) -> None:
        binance.request_json = cls.original
        binance.futures_request_json = cls.original_futures
        exchanges.fetch_price = cls.original_exchange

    def setUp(self) -> None:
        service._detail_cache._data.clear()
        service._forecast_cache._data.clear()
        service._market_cache._data.clear()

    def test_full_detail_fits_the_budget(self) -> None:
        started = time.perf_counter()

        detail = service.build_coin_detail("BTCUSDT", "15m")

        elapsed = time.perf_counter() - started

        self.assertLess(elapsed, ANALYSIS_BUDGET_SECONDS)
        self.assertTrue(detail["timing"]["within_budget"])

    def test_requests_run_in_parallel(self) -> None:
        """Altı istek sırayla yapılsaydı bütçe aşılırdı."""

        started = time.perf_counter()

        service.build_coin_detail("ETHUSDT", "15m")

        elapsed = time.perf_counter() - started

        # 6 istek × gecikme = seri süre. Paralellik bunun belirgin
        # altında kalmalı.
        self.assertLess(elapsed, LATENCY_SECONDS * 4)

    def test_fetching_is_a_single_wave(self) -> None:
        """Veri toplama tek dalga olmalı, iki değil.

        İşçi sayısı isteğe göre değil sabit tutulursa fazladan
        istekler boş işçi bekler; paralel sanılan bölüm sessizce
        dalgalara bölünür. Ölçülen fark üç katına kadar çıkıyordu,
        bu yüzden test hesaba değil **veri aşamasının süresine**
        bakar.
        """

        # Önbellek ölçümü gizlemesin.
        service._detail_cache._data.clear()

        detail = service.build_coin_detail("SOLUSDT", "15m")

        veri = detail["timing"]["stages_ms"]["veri"]

        # Tek dalga = tek gecikme. Pay bırakılır ama iki dalgayı
        # (2 × gecikme) geçemez.
        self.assertLess(veri, LATENCY_SECONDS * 1000 * 1.8)

    def test_dead_exchange_does_not_block_analysis(self) -> None:
        """Yanıt vermeyen borsa analizi durdurmamalı.

        Borsa fiyatı yan veridir: hepsi düşse bile tahmin üretilir,
        yalnızca karşılaştırma kartı boş kalır.
        """

        def dead(exchange, symbol):
            time.sleep(LATENCY_SECONDS)
            return None

        exchanges.fetch_price = dead

        try:
            started = time.perf_counter()

            detail = service.build_coin_detail("BTCUSDT", "15m")

            elapsed = time.perf_counter() - started
        finally:
            exchanges.fetch_price = slow_exchange_price

        self.assertLess(elapsed, ANALYSIS_BUDGET_SECONDS)

        # Analiz yine üretildi; yalnızca karşılaştırma yok.
        self.assertIn("forecast", detail)
        self.assertFalse(detail["quotes"]["available"])

        # Kural bunu engel değil, bilgi olarak yazar.
        check = next(
            item
            for item in detail["rules"]["rules"]
            if item["code"] == "K13"
        )

        self.assertEqual(check["status"], "info")

    def test_second_call_is_served_from_cache(self) -> None:
        service.build_coin_detail("SOLUSDT", "15m")

        started = time.perf_counter()
        cached = service.build_coin_detail("SOLUSDT", "15m")
        elapsed = time.perf_counter() - started

        self.assertTrue(cached["cached"])
        self.assertLess(elapsed, 0.05)

    def test_news_does_not_block_analysis(self) -> None:
        """Haber beslemesi boşken analiz beklememeli."""

        started = time.perf_counter()

        detail = service.build_coin_detail("BTCUSDT", "1h")

        elapsed = time.perf_counter() - started

        self.assertLess(
            detail["timing"]["stages_ms"].get("haber", 0),
            100,
        )

        self.assertLess(elapsed, ANALYSIS_BUDGET_SECONDS)


if __name__ == "__main__":
    unittest.main()
