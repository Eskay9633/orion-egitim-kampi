"""Hedef uzaklığı vadeye göre ölçeklenmeli.

Uygulamada görülen: karne %100 isabet gösteriyor ve bildirim
listesi baştan sona "hedefe ulaştı" ile dolu. Sebep modelin
iyimserliği değil, hedefin yakınlığıydı.

Ölçüldü: on günlük (1g × 10 mum) bir sinyalin ilk hedefi %1,65
uzaktaydı — iki günlük sinyalinkinden (%2,35) bile yakın. O mesafe
saatler içinde geçilir, kayıt anında "tuttu" olur ve karne
anlamını yitirir.

Sebep: en yakın yapısal seviye hedef sayılıyordu ve taban,
beklenen hareketin yalnızca %15'iydi. Beklenen hareket vadeye
göre karekökle ölçekleniyor; taban da onunla ölçeklenmeli.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import HORIZONS, HORIZON_ORDER

# Testin beklentisi ayarla birlikte kaymamalı.
#
# Eşikleri config'ten okusaydık, biri tabanı eski değerine geri
# çekince beklenti de onunla düşer ve test hiçbir şey korumazdı
# (denendi: taban 0,5'ten 0,15'e indirildiğinde beş test de
# geçmeye devam ediyordu). Buradaki sayılar **gereksinimdir**:
# ayar daha sıkı olabilir, daha gevşek olamaz.
MIN_REACH = 0.40
MIN_GAP = 0.25
from signals.forecast import (
    build_targets,
    expected_move_percent,
    forecast_all,
)
from tests.synthetic import make_candles


def candles_by_interval() -> dict:
    return {
        "15m": make_candles(count=300, drift=0.0004, noise=0.004),
        "4h": make_candles(count=300, drift=0.0010, noise=0.010),
        "1d": make_candles(count=300, drift=0.0025, noise=0.020),
    }


def order_book() -> dict:
    return {
        "bids": [[100.0 - index * 0.01, 10] for index in range(100)],
        "asks": [[100.0 + index * 0.01, 10] for index in range(100)],
        "bid_volume": 1000,
        "ask_volume": 1000,
        "imbalance": 0.5,
        "spread_percent": 0.02,
        "walls": [],
    }


def forecast() -> dict:
    return forecast_all(
        symbol="TESTUSDT",
        candles_by_interval=candles_by_interval(),
        order_book=order_book(),
        trade_summary={"buy_ratio": 0.5, "count": 100, "volume": 1000},
        change_24h=2.0,
        futures=None,
        data_confidence={
            "score": 90,
            "level": "yüksek",
            "reasons": [],
        },
    )


def levels_close_to_price(price: float) -> list[dict]:
    """Fiyata yapışık yapısal seviyeler."""

    return [
        {
            "price": price * (1 + step / 100),
            "strength": 0.9,
            "sources": ["Test"],
        }
        for step in (0.4, 0.9, 1.4, 2.0, 3.0, 5.0, 9.0)
    ]


class TargetReachTest(unittest.TestCase):
    def first_distances(self) -> dict:
        horizons = forecast()["horizons"]

        return {
            key: horizons[key]["primary_targets"][0]["distance_percent"]
            for key in HORIZON_ORDER
            if horizons[key].get("primary_targets")
        }

    def test_long_horizon_target_is_not_a_few_hours_away(self) -> None:
        """Hatanın tam biçimi: on günlük hedef %1,65 uzaktaydı.

        Sıralama testi tek başına yetmiyor — eski eşiklerle
        sıralama doğru ama mesafeler 0,27 / 0,59 / 1,65 oluyordu;
        üçü de saatler içinde geçilecek kadar yakın.
        """

        distances = self.first_distances()

        # Uzun vade on günlük; hedefi en az birkaç yüzde olmalı.
        self.assertGreater(
            distances["long"],
            2.5,
            f"uzun vade hedefi yalnızca %{distances['long']:.2f} uzakta",
        )

        self.assertGreater(distances["short"], 0.6)

    def test_longer_horizon_means_further_target(self) -> None:
        """Uzun vadenin hedefi orta vadeninkinden uzak olmalı.

        Aksi hâlde on günlük sinyal iki günlükten önce kapanır ve
        vade ayrımı anlamını yitirir.
        """

        distances = self.first_distances()

        self.assertEqual(len(distances), 3)

        self.assertLess(distances["short"], distances["medium"])
        self.assertLess(distances["medium"], distances["long"])

    def test_target_is_a_real_fraction_of_the_expected_move(self) -> None:
        """Hedef, beklenen hareketin anlamlı bir bölümü olmalı."""

        candles = candles_by_interval()
        horizons = forecast()["horizons"]

        for key in HORIZON_ORDER:
            horizon = horizons[key]
            interval = HORIZONS[key]["interval"]
            series = candles[interval]
            price = horizon["price"]

            move = expected_move_percent(
                series,
                price,
                HORIZONS[key]["horizon"],
                horizon["indicators"]["squeeze_ratio"],
            )

            distance = horizon["primary_targets"][0]["distance_percent"]

            self.assertGreaterEqual(
                distance,
                move * MIN_REACH - 0.01,
                f"{key}: hedef %{distance:.2f}, beklenen hareket "
                f"%{move:.2f}",
            )

    def test_nearby_levels_cannot_become_the_first_target(self) -> None:
        """Fiyata yapışık seviye hedef sayılmamalı.

        Hatanın tam biçimi buydu: %0,4 uzaktaki bir seviye on
        günlük sinyalin hedefi oluyordu.
        """

        price = 100.0
        move = 8.0

        targets = build_targets(
            price=price,
            levels=levels_close_to_price(price),
            direction="up",
            move_percent=move,
            bias=10.0,
            atr_value=1.0,
            precision_reference=price,
        )

        self.assertTrue(targets)

        self.assertGreaterEqual(
            targets[0]["distance_percent"],
            move * MIN_REACH - 0.01,
        )

    def test_targets_are_spaced_apart(self) -> None:
        """İki hedef ayırt edilemeyecek kadar yakın olmamalı."""

        price = 100.0
        move = 8.0

        targets = build_targets(
            price=price,
            levels=levels_close_to_price(price),
            direction="up",
            move_percent=move,
            bias=0.0,
            atr_value=1.0,
            precision_reference=price,
        )

        gap = move * MIN_GAP

        for earlier, later in zip(targets, targets[1:]):
            self.assertGreaterEqual(
                later["distance_percent"] - earlier["distance_percent"],
                gap - 0.01,
            )

    def test_down_scenario_scales_the_same_way(self) -> None:
        price = 100.0
        move = 8.0

        targets = build_targets(
            price=price,
            levels=[
                {
                    "price": price * (1 - step / 100),
                    "strength": 0.9,
                    "sources": ["Test"],
                }
                for step in (0.4, 0.9, 1.4, 2.0, 3.0, 5.0, 9.0)
            ],
            direction="down",
            move_percent=move,
            bias=-10.0,
            atr_value=1.0,
            precision_reference=price,
        )

        self.assertTrue(targets)

        self.assertGreaterEqual(
            targets[0]["distance_percent"],
            move * MIN_REACH - 0.01,
        )

        # Aşağı senaryoda hedef fiyatın altında olmalı.
        self.assertLess(targets[0]["price"], price)


if __name__ == "__main__":
    unittest.main()
