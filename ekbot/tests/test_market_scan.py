"""Tarama listesi piyasayı olduğu gibi göstermeli.

Uygulamada görülen hata: Binance'in "İlk 20 yükselen" listesinde
olan AMP, ONG, AERO, VELODROME ve COTI bizde yoktu. Sebep ağ ya
da sıralama değildi — aynı hacim eşiği iki ayrı iş için
kullanılıyordu:

    "listede görünsün mü"   (tarama)
    "sinyal üretilsin mi"   (kural K2)

İkisi de 10M $ olduğu için gerçekten yükselen bir coin yalnızca
hacmi düşük diye hiç taranmıyordu. Artık tarama geniş, sinyal
sıkıdır: coin listede görünür, "ince" işaretlenir ve K2 sinyali
yine de engeller.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from signals import rules, service


def ticker(symbol: str, change: float, volume: float) -> dict:
    return {
        "symbol": symbol,
        "base_asset": symbol.replace("USDT", ""),
        "quote_asset": "USDT",
        "price": 1.0,
        "change_percent": change,
        "quote_volume": volume,
        "volume": volume,
        "trade_count": 1000,
        "high": 1.1,
        "low": 0.9,
        "open": 1.0,
        "range_position": 0.5,
        "price_precision": 4,
    }


class ThresholdSeparationTest(unittest.TestCase):
    """İki eşik ayrı olmalı ve tarama daha geniş olmalı."""

    def test_scan_threshold_is_lower_than_the_signal_threshold(
        self,
    ) -> None:
        self.assertLess(
            config.SCAN_MIN_QUOTE_VOLUME,
            config.RULE_MIN_QUOTE_VOLUME,
        )

    def test_engines_agree_on_both_thresholds(self) -> None:
        """config.js ile config.py aynı sayıları taşımalı."""

        source = Path("web/engine/config.js").read_text(
            encoding="utf-8"
        )

        self.assertIn(
            f"scanMinQuoteVolume: {int(config.SCAN_MIN_QUOTE_VOLUME)}",
            source,
        )

        self.assertIn(
            f"minQuoteVolume: {int(config.RULE_MIN_QUOTE_VOLUME)}",
            source,
        )


class GainerListTest(unittest.TestCase):
    """Ekrandaki hata: aradaki coinler listeden düşüyordu."""

    def setUp(self) -> None:
        # Binance ekranındaki sıralamanın sadeleştirilmiş hâli.
        # Hacimler eşiklerin iki yanına düşecek şekilde seçildi.
        self.tickers = [
            ticker("PROMUSDT", 30.29, 19_330_000),
            ticker("PORTALUSDT", 27.93, 14_170_000),
            ticker("AMPUSDT", 23.76, 4_500_000),
            ticker("STORJUSDT", 17.31, 10_380_000),
            ticker("ONGUSDT", 14.68, 2_100_000),
            ticker("AEROUSDT", 13.95, 6_800_000),
            ticker("VIRTUALUSDT", 10.78, 21_550_000),
            ticker("VELODROMEUSDT", 10.54, 3_200_000),
            ticker("COTIUSDT", 9.17, 5_400_000),
            ticker("SUPERUSDT", 7.34, 10_200_000),
            # Gerçekten ölü piyasa: tarama eşiğinin de altında.
            ticker("OLUUSDT", 95.00, 120_000),
        ]

    def scanned(self) -> list[dict]:
        return [
            item
            for item in self.tickers
            if item["quote_volume"] >= config.SCAN_MIN_QUOTE_VOLUME
        ]

    def test_mid_volume_gainers_are_listed(self) -> None:
        """Eksik olan beş coin artık listede olmalı."""

        market = service.compose_market(self.scanned())

        listed = [item["base_asset"] for item in market["gainers"]]

        for missing in ("AMP", "ONG", "AERO", "VELODROME", "COTI"):
            self.assertIn(missing, listed)

    def test_order_matches_the_exchange(self) -> None:
        market = service.compose_market(self.scanned())

        self.assertEqual(
            [item["base_asset"] for item in market["gainers"]][:6],
            ["PROM", "PORTAL", "AMP", "STORJ", "ONG", "AERO"],
        )

    def test_thin_coins_are_marked(self) -> None:
        market = service.compose_market(self.scanned())

        thin = {
            item["base_asset"]
            for item in market["gainers"]
            if item["thin"]
        }

        self.assertEqual(
            thin,
            {"AMP", "ONG", "AERO", "VELODROME", "COTI"},
        )

    def test_liquid_coins_are_not_marked(self) -> None:
        market = service.compose_market(self.scanned())

        for item in market["gainers"]:
            if item["base_asset"] in ("PROM", "VIRTUAL", "SUPER"):
                self.assertFalse(item["thin"], item["base_asset"])

    def test_dead_market_is_still_excluded(self) -> None:
        """Tarama genişledi diye çöp listeye girmemeli."""

        market = service.compose_market(self.scanned())

        listed = [item["base_asset"] for item in market["gainers"]]

        self.assertNotIn("OLU", listed)


class ThinCoinStillBlockedTest(unittest.TestCase):
    """Liste genişledi ama sinyal eşiği gevşemedi."""

    def test_liquidity_rule_blocks_a_thin_coin(self) -> None:
        thin = ticker("AMPUSDT", 23.76, 4_500_000)

        check = rules.rule_liquidity(thin, None)

        self.assertEqual(check["status"], rules.BLOCK)
        self.assertEqual(check["code"], "K2")

    def test_liquidity_rule_passes_a_liquid_coin(self) -> None:
        liquid = ticker("PROMUSDT", 30.29, 19_330_000)

        check = rules.rule_liquidity(
            liquid,
            {"spread_percent": 0.05},
        )

        self.assertEqual(check["status"], rules.PASS)


if __name__ == "__main__":
    unittest.main()
