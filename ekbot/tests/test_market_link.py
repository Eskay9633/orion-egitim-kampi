"""Ayrışma ve piyasa lokomotifi.

Piyasadaki sinyal botlarıyla karşılaştırıldığında botta eksik olan
teknik iki şeydi; ikisi de burada ölçülür.

**Ayrışma:** Fiyat yeni tepe yapıyor ama RSI ve MACD onu
doğrulamıyorsa yükseliş kendi içinde zayıflıyor demektir. Bu,
göstergenin kendi değerinden ayrı bir bilgidir — RSI 62 olabilir
ve yine de bir önceki tepesinin altında kalabilir.

**Lokomotif:** Bir altcoinin kendi grafiği ne söylerse söylesin,
BTC sert hareket ettiğinde çoğu parite onu takip eder. Ama
korelasyon zayıfsa BTC'nin yönü o coin için bilgi taşımaz;
zorlama bir sinyal üretilmemelidir.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.indicators import correlation, divergence, market_alignment
from config import MARKET_LINK_MIN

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


def candle(price: float, index: int, wick: float = 0.001) -> dict:
    return {
        "open": price,
        "high": price * (1 + wick),
        "low": price * (1 - wick),
        "close": price,
        "volume": 10.0,
        "open_time": index * 900_000,
    }


def shaped(prices: list[float]) -> list[dict]:
    return [candle(price, index) for index, price in enumerate(prices)]


def two_peaks() -> list[float]:
    """İki tepeli seri: ikincisi daha yüksek ama çok daha yavaş.

    Klasik ayı ayrışması. Fiyat yeni zirveyi görüyor, ama oraya
    yarı hızla çıktığı için RSI ve MACD önceki zirvenin altında
    kalıyor.
    """

    prices: list[float] = []
    value = 100.0

    # Taban
    for _ in range(25):
        prices.append(value)

    # Güçlü ralli
    for _ in range(12):
        value *= 1.025
        prices.append(value)

    # Derin geri çekilme
    for _ in range(12):
        value *= 0.985
        prices.append(value)

    # Zayıf ralli: zirveyi aşıyor ama ivme yok
    for _ in range(22):
        value *= 1.0095
        prices.append(value)

    for _ in range(6):
        value *= 0.995
        prices.append(value)

    return prices


def lower_second_peak() -> list[float]:
    """İkinci tepe daha düşük: sıradan alçalan tepe.

    Momentum da düşmüştür ama bu ayrışma **değildir**. Ayrışmanın
    tanımı fiyatın yeni bir uç yapmasıdır; bu şart kalkarsa
    "ayrışma" her iki tepede bulunur ve hiçbir şey anlatmaz.
    """

    prices: list[float] = []
    value = 100.0

    for _ in range(25):
        prices.append(value)

    for _ in range(12):
        value *= 1.025
        prices.append(value)

    for _ in range(12):
        value *= 0.985
        prices.append(value)

    # Zirveye ulaşamayan ikinci ralli
    for _ in range(14):
        value *= 1.009
        prices.append(value)

    for _ in range(6):
        value *= 0.995
        prices.append(value)

    return prices


def walk(
    seed: int,
    drift: float = 0.0,
    noise: float = 0.01,
    count: int = 140,
    follow: list[dict] | None = None,
    beta: float = 1.0,
) -> list[dict]:
    """Rassal yürüyüş; `follow` verilirse onu beta katıyla izler."""

    generator = random.Random(seed)

    price = 100.0
    out: list[dict] = []

    for index in range(count):
        if follow is not None and index > 0:
            previous = follow[index - 1]["close"]

            move = beta * (
                (follow[index]["close"] - previous) / previous
            )
        else:
            move = drift + generator.gauss(0, noise)

        price = max(price * (1 + move), 0.01)
        out.append(candle(price, index))

    return out


class DivergenceTest(unittest.TestCase):
    def test_higher_high_without_momentum_is_bearish(self):
        """Fiyat daha yüksek tepe, momentum daha düşük tepe."""

        found = divergence(shaped(two_peaks()))

        self.assertEqual(found["direction"], -1)
        self.assertEqual(found["kind"], "ayi")
        self.assertIn("RSI", found["sources"])
        self.assertIn("MACD", found["sources"])

        # İki gösterge birden ayrışıyorsa güç tamdır.
        self.assertEqual(found["strength"], 1.0)
        self.assertIn("doğrulamadı", found["text"])

    def test_lower_high_is_not_a_divergence(self):
        """Fiyat yeni uç yapmadıysa ayrışma yoktur.

        Bu şart kalkarsa "ayrışma" neredeyse her iki tepede
        bulunur: momentum zaten çoğu geri çekilmede düşer.
        Bulgu her yerde çıkıyorsa hiçbir şey anlatmıyor demektir.
        """

        found = divergence(shaped(lower_second_peak()))

        self.assertEqual(found["direction"], 0)
        self.assertEqual(found["sources"], [])

    def test_flat_series_has_no_divergence(self):
        found = divergence(shaped([100.0] * 120))

        self.assertEqual(found["direction"], 0)
        self.assertEqual(found["text"], "")

    def test_short_series_is_not_forced(self):
        """Az mumda ayrışma aranmaz."""

        self.assertEqual(divergence(shaped([100.0] * 20))["direction"], 0)

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_see_the_same_divergence(self):
        candles = shaped(two_peaks())

        mine = divergence(candles)

        theirs = run({"mode": "divergence", "candles": candles})

        self.assertEqual(mine["direction"], theirs["direction"])
        self.assertAlmostEqual(
            mine["strength"],
            theirs["strength"],
            places=9,
        )
        self.assertEqual(mine["sources"], theirs["sources"])
        self.assertEqual(mine["text"], theirs["text"])


class MarketAlignmentTest(unittest.TestCase):
    def test_following_coin_is_pulled_by_the_market(self):
        reference = walk(1, drift=0.004, noise=0.004)
        coin = walk(2, follow=reference, beta=1.5)

        link = market_alignment(coin, reference)

        self.assertAlmostEqual(link["correlation"], 1.0, places=2)
        self.assertGreater(link["beta"], 1.2)
        self.assertNotEqual(link["direction"], 0)
        self.assertGreater(link["strength"], 0)

    def test_independent_coin_gets_no_forced_signal(self):
        """Korelasyon zayıfsa lokomotifin yönü bilgi taşımaz.

        Bu, testin en önemli maddesi: bağı olmayan bir coine
        BTC'nin yönünü dayatmak sinyali bozar.
        """

        reference = walk(1, drift=0.004, noise=0.004)
        coin = walk(99, drift=0.0, noise=0.01)

        link = market_alignment(coin, reference)

        self.assertLess(abs(link["correlation"]), MARKET_LINK_MIN)
        self.assertEqual(link["direction"], 0)
        self.assertEqual(link["strength"], 0.0)
        self.assertIn("zayıf", link["text"])

    def test_inverse_coin_is_pulled_the_other_way(self):
        reference = walk(1, drift=0.004, noise=0.004)

        with_market = market_alignment(
            walk(2, follow=reference, beta=1.0),
            reference,
        )

        against = market_alignment(
            walk(3, follow=reference, beta=-1.0),
            reference,
        )

        self.assertGreater(with_market["correlation"], 0.9)
        self.assertLess(against["correlation"], -0.9)

        # Aynı BTC hareketi, iki coini ters yöne çeker.
        self.assertEqual(
            with_market["direction"],
            -against["direction"],
        )

    def test_flat_market_dictates_nothing(self):
        reference = walk(4, drift=0.0, noise=0.00005)
        coin = walk(5, follow=reference, beta=1.0)

        link = market_alignment(coin, reference)

        self.assertEqual(link["direction"], 0)

    def test_short_series_is_empty_not_broken(self):
        link = market_alignment(shaped([100.0] * 5), shaped([100.0] * 5))

        self.assertEqual(link["direction"], 0)
        self.assertEqual(link["correlation"], 0.0)

    def test_correlation_stays_in_range(self):
        for seed in range(1, 8):
            with self.subTest(seed=seed):
                left = [random.Random(seed).gauss(0, 1) for _ in range(60)]
                right = [
                    random.Random(seed + 50).gauss(0, 1) for _ in range(60)
                ]

                value = correlation(left, right)

                self.assertGreaterEqual(value, -1.0)
                self.assertLessEqual(value, 1.0)

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_read_the_market_alike(self):
        reference = walk(1, drift=0.004, noise=0.004)

        for name, coin in (
            ("takip", walk(2, follow=reference, beta=1.5)),
            ("ters", walk(3, follow=reference, beta=-1.0)),
            ("bağımsız", walk(99, drift=0.0, noise=0.01)),
        ):
            with self.subTest(coin=name):
                mine = market_alignment(coin, reference)

                theirs = run({
                    "mode": "market_alignment",
                    "candles": coin,
                    "reference": reference,
                })

                for field in (
                    "correlation",
                    "beta",
                    "reference_change",
                    "direction",
                    "strength",
                ):
                    self.assertAlmostEqual(
                        mine[field],
                        theirs[field],
                        places=6,
                        msg=field,
                    )

                self.assertEqual(mine["text"], theirs["text"])


if __name__ == "__main__":
    unittest.main()
