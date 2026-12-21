"""Giriş bölgesi — "nereden girilir".

Hedef "nereye kadar gider" sorusunu yanıtlar; giriş bölgesi
"nereden girilir" sorusunu. Traderın grafikte görmek istediği iki
aralık budur: alınacak yer ve satılacak yer.

Bu testler bölgenin yanlış tarafa düşmemesini ve senaryo sınırının
içine taşmamasını korur — taşarsa "gir" dediği yer aslında
senaryonun bozulduğu yer olur.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.forecast import build_entry_zone


def level(price: float) -> dict:
    return {"price": price, "strength": 1.0, "sources": ["test"]}


class EntryZoneTest(unittest.TestCase):
    def zone(self, direction: str, **overrides) -> dict:
        options = {
            "price": 100.0,
            "direction": direction,
            "atr_value": 2.0,
            "levels_below": [],
            "levels_above": [],
            "invalidation": 96.0 if direction == "up" else 104.0,
        }

        options.update(overrides)

        return build_entry_zone(**options)

    def test_up_zone_sits_below_the_price(self) -> None:
        """Yukarı senaryoda fiyatın peşinden koşulmaz."""

        zone = self.zone("up")

        self.assertLess(zone["low"], 100.0)
        self.assertLessEqual(zone["low"], zone["high"])
        self.assertGreaterEqual(zone["high"], 100.0)

    def test_down_zone_sits_above_the_price(self) -> None:
        zone = self.zone("down")

        self.assertGreater(zone["high"], 100.0)
        self.assertLessEqual(zone["low"], 100.0)

    def test_zone_never_crosses_the_invalidation(self) -> None:
        """Gir denen yer senaryonun bozulduğu yer olamaz."""

        # Geçersizleme fiyata çok yakın: bölge ona teslim olmamalı.
        up = self.zone("up", invalidation=99.5)

        self.assertGreater(up["low"], 99.5)

        down = self.zone("down", invalidation=100.5)

        self.assertLess(down["high"], 100.5)

    def test_structure_tightens_the_zone(self) -> None:
        """En yakın destek bölgenin dibini yukarı çeker."""

        genis = self.zone("up")
        dar = self.zone("up", levels_below=[level(99.4), level(97.0)])

        self.assertGreater(dar["low"], genis["low"])
        self.assertAlmostEqual(dar["low"], 99.4, places=6)

    def test_volatility_bounds_the_zone(self) -> None:
        """Bölge oynaklıkla büyür ama sınırsız değil."""

        sakin = self.zone("up", atr_value=0.5)
        oynak = self.zone("up", atr_value=4.0)

        self.assertGreater(
            oynak["width_percent"],
            sakin["width_percent"],
        )

        # ATR'nin katından geniş olmamalı.
        self.assertLessEqual(oynak["high"] - oynak["low"], 4.0 * 0.8)

    def test_missing_volatility_is_safe(self) -> None:
        zone = self.zone("up", atr_value=0.0)

        self.assertEqual(zone["low"], zone["high"])
        self.assertIn("hesaplanamadı", zone["text"])

    def test_zone_is_ordered(self) -> None:
        for direction in ("up", "down"):
            for invalidation in (80.0, 99.9, 100.1, 120.0):
                zone = self.zone(direction, invalidation=invalidation)

                self.assertLessEqual(
                    zone["low"],
                    zone["high"],
                    (direction, invalidation),
                )

    def test_text_names_the_side(self) -> None:
        self.assertIn("alım", self.zone("up")["text"])
        self.assertIn("satış", self.zone("down")["text"])


if __name__ == "__main__":
    unittest.main()
