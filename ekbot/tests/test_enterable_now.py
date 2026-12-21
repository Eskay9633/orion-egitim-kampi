"""Şu anda girilebilir coinler.

Karnedeki "girilebilirdi" ölçüsü geçmişe bakar; bu liste **şu
ana** bakar: fiyatı bu dakika bir giriş bölgesinin içinde olan
coinler. Bölgeye giren düşer, çıkan kalkar.

Yeni analiz başlatmaz, ağa çıkmaz: bölgeler zaten defterde,
fiyatlar zaten taramanın elinde.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.journal import enterable_now

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


def signal(
    base: str,
    direction: str,
    low: float,
    high: float,
    target: float,
    invalidation: float,
) -> dict:
    return {
        "base_asset": base,
        "direction": direction,
        "entry_low": low,
        "entry_high": high,
        "target": target,
        "invalidation": invalidation,
        "horizon": "short",
        "horizon_title": "Kısa vade",
        "created_at": 1_700_000_000_000,
    }


UP = signal("A", "up", 10.0, 11.0, 13.0, 9.5)
DOWN = signal("B", "down", 20.0, 21.0, 18.0, 22.0)


class EnterableNowTest(unittest.TestCase):
    def symbols(self, signals, prices):
        return [
            coin["base_asset"] for coin in enterable_now(signals, prices)
        ]

    def test_price_inside_the_zone_is_listed(self):
        self.assertEqual(
            self.symbols({"AUSDT": UP}, {"AUSDT": 10.4}),
            ["A"],
        )

    def test_price_outside_the_zone_is_not_listed(self):
        for price in (9.9, 11.4):
            with self.subTest(price=price):
                self.assertEqual(
                    self.symbols({"AUSDT": UP}, {"AUSDT": price}),
                    [],
                )

    def test_a_broken_scenario_is_never_offered(self):
        """Geçersizlemeyi kırmış bir tahmine girilmez.

        Bölge ile sınır çakışabilir; fiyat bölgenin içinde ama
        senaryonun dışında olabilir.
        """

        broken_up = signal("C", "up", 10.0, 11.0, 13.0, 10.5)

        self.assertEqual(
            self.symbols({"CUSDT": broken_up}, {"CUSDT": 10.2}),
            [],
        )

        broken_down = signal("D", "down", 20.0, 21.0, 18.0, 20.5)

        self.assertEqual(
            self.symbols({"DUSDT": broken_down}, {"DUSDT": 20.8}),
            [],
        )

    def test_missing_price_is_skipped_not_guessed(self):
        self.assertEqual(self.symbols({"AUSDT": UP}, {}), [])

    def test_cheap_side_comes_first(self):
        """Sıralama oranı iyi olanı öne alır.

        Yukarı senaryoda bölgenin altı ucuz taraftır; aşağıda
        tersi. İkisi aynı ölçüyle sıralanmalı.
        """

        coins = enterable_now(
            {"AUSDT": UP, "BUSDT": DOWN},
            # A bölgenin %80'inde (pahalı), B %10'unda (ucuz)
            {"AUSDT": 10.8, "BUSDT": 20.9},
        )

        self.assertEqual(
            [coin["base_asset"] for coin in coins],
            ["B", "A"],
        )

        self.assertLess(coins[0]["position"], coins[1]["position"])

    def test_position_is_measured_from_the_cheap_edge(self):
        up = enterable_now({"AUSDT": UP}, {"AUSDT": 10.2})[0]
        down = enterable_now({"BUSDT": DOWN}, {"BUSDT": 20.8})[0]

        # İkisi de bölgenin ucuz ucuna aynı uzaklıkta.
        self.assertAlmostEqual(up["position"], 0.2, places=3)
        self.assertAlmostEqual(down["position"], 0.2, places=3)

    def test_a_zone_without_width_is_skipped(self):
        flat = signal("E", "up", 10.0, 10.0, 13.0, 9.0)

        self.assertEqual(self.symbols({"EUSDT": flat}, {"EUSDT": 10.0}), [])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_list_the_same_coins(self):
        signals = {
            "AUSDT": UP,
            "BUSDT": DOWN,
            "CUSDT": signal("C", "up", 30.0, 31.0, 33.0, 29.0),
            "DUSDT": signal("D", "up", 40.0, 41.0, 43.0, 42.0),
        }

        prices = {
            "AUSDT": 10.2,
            "BUSDT": 20.8,
            "CUSDT": 35.0,
            "DUSDT": 40.5,
        }

        mine = enterable_now(signals, prices)

        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({
                "mode": "journal",
                "operation": "enterable_now",
                "signals": signals,
                "prices": prices,
            }),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        theirs = json.loads(result.stdout)["coins"]

        self.assertEqual(len(mine), len(theirs))

        for left, right in zip(mine, theirs):
            self.assertEqual(left["symbol"], right["symbol"])
            self.assertAlmostEqual(
                left["position"],
                right["position"],
                places=6,
            )


if __name__ == "__main__":
    unittest.main()
