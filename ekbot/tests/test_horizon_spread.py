"""Vade ayrımı testi.

Kullanıcının bildirdiği hata buydu: kısa, orta ve uzun vade
tahminleri birbirine yapışıktı. Uzun vade kısa vadeden belirgin
ölçüde uzağa bakmazsa üç tahmin aynı şeyi söyler, defter bir
doğru tahmini üç isabet gibi sayar ve karne şişer.

Ayrım sabit bir katsayıdan değil, mumun kendi oynaklığından
gelir; bu yüzden test tam analizi çalıştırıp gerçek hedef
mesafelerini okur.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market.binance as binance
import market.exchanges as exchanges
from config import HORIZON_ORDER
from signals import service
from tests.synthetic import (
    fake_exchange_price,
    fake_futures_request_json,
    fake_request_json,
)

# Bir sonraki vade en az bu kadar uzağa bakmalı. Ekrandaki
# denetim paneli de aynı ölçüyü kullanır (SPREAD_MIN_RATIO).
MIN_RATIO = 1.25


class HorizonSpreadTest(unittest.TestCase):
    def setUp(self):
        binance.request_json = fake_request_json
        binance.futures_request_json = fake_futures_request_json
        exchanges.fetch_price = fake_exchange_price
        binance._exchange_cache["expires_at"] = 0.0
        service._detail_cache._data.clear()

    def reaches(self, symbol):
        """Üç vadenin ilk hedef mesafesi (%)."""

        detail = service.build_coin_detail(symbol, "15m")
        horizons = detail["forecast"]["horizons"]

        found = []

        for key in HORIZON_ORDER:
            targets = horizons[key]["primary_targets"]

            self.assertTrue(
                targets,
                f"{key} vadesi hedefsiz kaldı",
            )

            found.append(abs(targets[0]["distance_percent"]))

        return found

    def test_longer_horizon_looks_further(self):
        """Her vade bir öncekinden belirgin ölçüde uzağa bakmalı."""

        for symbol in ("SOLUSDT", "BTCUSDT", "ETHUSDT"):
            with self.subTest(symbol=symbol):
                reaches = self.reaches(symbol)

                for index in range(1, len(reaches)):
                    self.assertGreaterEqual(
                        reaches[index],
                        reaches[index - 1] * MIN_RATIO,
                        f"{symbol}: {HORIZON_ORDER[index]} "
                        f"({reaches[index]:.2f}%) "
                        f"{HORIZON_ORDER[index - 1]} "
                        f"({reaches[index - 1]:.2f}%) ile yapışık",
                    )

    def test_expected_move_grows_with_the_candle(self):
        """Beklenen hareket vade uzadıkça büyümeli.

        Hedef mesafesi buradan türer; taban bozulursa hedefler de
        yapışır.
        """

        detail = service.build_coin_detail("SOLUSDT", "15m")
        horizons = detail["forecast"]["horizons"]

        moves = [
            horizons[key]["expected_range"]["move_percent"]
            for key in HORIZON_ORDER
        ]

        for index in range(1, len(moves)):
            self.assertGreater(
                moves[index],
                moves[index - 1],
                f"beklenen hareket büyümüyor: {moves}",
            )

    def test_synthetic_candles_carry_interval_volatility(self):
        """Sahte veri gerçeği taklit etmeli.

        Günlük mum on beş dakikalıkla aynı yüzdeyi oynasaydı üç
        vade kaçınılmaz olarak yapışırdı ve yukarıdaki testler
        bir şey ölçmezdi.
        """

        def band(interval):
            rows = fake_request_json(
                "/api/v3/klines",
                {"symbol": "SOLUSDT", "interval": interval, "limit": 200},
            )

            spans = [
                (float(row[2]) - float(row[3])) / float(row[4]) * 100
                for row in rows
                if float(row[4]) > 0
            ]

            spans.sort()

            return spans[len(spans) // 2]

        self.assertGreater(band("1d"), band("4h") * 1.5)
        self.assertGreater(band("4h"), band("15m") * 1.5)


if __name__ == "__main__":
    unittest.main()
