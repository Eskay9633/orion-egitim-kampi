"""Piyasa yapısı ve likidite süpürmesi.

Göstergeler fiyatın **değerini** okur: RSI 62'dir, MACD
pozitiftir. Yapı fiyatın **davranışını** okur: tepeler yukarı mı
taşınıyor, dipler yukarı mı taşınıyor. Aynı RSI değerinde
yükselen yapı ile düşen yapı farklı şey anlatır ve hiçbir
salınım göstergesi bunu söylemez.

İki ayrı bilgi ölçülür ve ikisi birbirinin tersidir:

**Yapı kırılımı** kapanışla olur. Düşen yapıda fiyat son tepeyi
kapanışla aşarsa satıcının kontrolü elden gitmiştir.

**Likidite süpürmesi** kapanışsız kırılımdır. Fitil son dibi
deler ama kapanış geri alır: aşağıda duran zararı-durdur emirleri
toplanmıştır, hareket satış değil satıcının tasfiyesidir. Bu
ayrım olmazsa aynı mum iki motorda iki farklı şey okunur.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.indicators import atr, liquidity_sweep, market_structure
from config import LIQUIDITY_DEPTH_MIN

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
    """Açılış ve kapanış aynı, fitil simetrik.

    Düz bir mum kullanmanın nedeni fraktal tespitidir: açılışı
    öncekinin kapanışı yapan bir mum serisi, tepe fiyatını iki
    ardışık muma birden yazar ve tepe "aynı fiyatta iki salınım"
    gibi okunur.
    """

    return {
        "open": price,
        "high": price * (1 + wick),
        "low": price * (1 - wick),
        "close": price,
        "volume": 10.0,
        "quote_volume": 10.0 * price,
        "taker_buy_volume": 5.0,
        "trades": 10,
        "open_time": index * 900_000,
    }


def zigzag(pivots: list[float], leg: int = 18) -> list[float]:
    """Dönüş noktaları arasını doğrusal olarak doldurur."""

    prices = [pivots[0]]

    for target in pivots[1:]:
        start = prices[-1]

        for step in range(1, leg + 1):
            prices.append(start + (target - start) * step / leg)

    return prices


def shaped(prices: list[float]) -> list[dict]:
    return [candle(price, index) for index, price in enumerate(prices)]


# Yükselen yapı: tepeler de dipler de yukarı taşınıyor, son
# kapanış henüz son tepeyi aşmamış.
RISING = [100.0, 96.0, 110.0, 103.0, 118.0, 114.0]

# Düşen yapı: tepeler de dipler de aşağı taşınıyor.
FALLING = [100.0, 118.0, 103.0, 110.0, 96.0, 99.0]

# Düşen yapı + son tepenin kapanışla aşılması (yapı kırılımı).
BREAKOUT = [100.0, 118.0, 103.0, 110.0, 96.0, 113.0]

# Yükselen yapı + yeni tepenin aşılması (sürüş).
CONTINUE = [96.0, 110.0, 103.0, 118.0, 113.0, 124.0]

# Karışık: yükselen tepe ama düşen dip — yapı bir yön kurmuyor.
MIXED = [100.0, 110.0, 103.0, 118.0, 99.0, 108.0]


class MarketStructureTest(unittest.TestCase):
    def test_rising_structure_is_read_as_up(self):
        result = market_structure(shaped(zigzag(RISING)))

        self.assertEqual(result["direction"], 1)
        self.assertEqual(result["kind"], "yapi")

    def test_falling_structure_is_read_as_down(self):
        result = market_structure(shaped(zigzag(FALLING)))

        self.assertEqual(result["direction"], -1)
        self.assertEqual(result["kind"], "yapi")

    def test_break_of_structure_is_the_strongest_reading(self):
        """Düşen yapının kırılması dönüşün en erken işaretidir."""

        broken = market_structure(shaped(zigzag(BREAKOUT)))
        plain = market_structure(shaped(zigzag(RISING)))

        self.assertEqual(broken["direction"], 1)
        self.assertEqual(broken["kind"], "kirilim")
        self.assertGreater(broken["strength"], plain["strength"])

    def test_continuation_is_weaker_than_a_reversal(self):
        """Kendi yönünde kırılım sürüştür, dönüş değildir."""

        going = market_structure(shaped(zigzag(CONTINUE)))
        broken = market_structure(shaped(zigzag(BREAKOUT)))

        self.assertEqual(going["kind"], "surus")
        self.assertEqual(going["direction"], 1)
        self.assertLess(going["strength"], broken["strength"])

    def test_mixed_structure_states_no_direction(self):
        result = market_structure(shaped(zigzag(MIXED)))

        self.assertEqual(result["direction"], 0)
        self.assertEqual(result["kind"], "belirsiz")

    def test_a_wick_is_not_a_break(self):
        """Kırılım kapanışla olur; fitille aşmak kırılım değildir.

        Bu şart kalkarsa her sivri fitil "yapı kırıldı" diye
        okunur ve süpürme ile kırılım aynı şey olur.
        """

        result = market_structure(wick_break_series())

        self.assertNotEqual(result["kind"], "kirilim")
        self.assertEqual(result["direction"], -1)

    def test_short_series_says_nothing(self):
        result = market_structure(shaped(zigzag(RISING, leg=4)))

        self.assertEqual(result["direction"], 0)
        self.assertEqual(result["strength"], 0.0)

    def test_parity_with_javascript(self):
        cases = [
            ("yukselen", shaped(zigzag(RISING))),
            ("dusen", shaped(zigzag(FALLING))),
            ("kirilim", shaped(zigzag(BREAKOUT))),
            ("surus", shaped(zigzag(CONTINUE))),
            ("karisik", shaped(zigzag(MIXED))),
            # Fitille aşılan tepe: kırılım ile süpürmeyi ayıran
            # mum iki motorda da aynı okunmalıdır.
            ("fitil", wick_break_series()),
        ]

        for name, candles in cases:
            with self.subTest(name):
                mirror = run({
                    "mode": "market_structure",
                    "candles": candles,
                })

                self.assertEqual(
                    market_structure(candles),
                    mirror,
                )


# Süpürme serisi: son salınım dibi 96, fiyat oradan 104'e çıkıp
# 97'ye geri geliyor.
SWEEP = [100.0, 105.0, 96.0, 104.0, 97.0]

# Süpürülen seviye salınımın **dibidir**, kapanışı değil: fitil
# 96'nın binde biri altına iniyor.
SWEPT_LEVEL = 96.0 * 0.999


def sweep_series(
    low: float,
    close: float,
    padding: int = 0,
) -> list[dict]:
    """Süpürme mumunu serinin sonuna ekler.

    `padding` kadar nötr mum eklenirse süpürme yaşlanır; tazelik
    ölçüsü bununla sınanır.
    """

    prices = zigzag(SWEEP)
    candles = shaped(prices)

    index = len(candles)

    spike = candle(close, index)
    spike["open"] = prices[-1]
    spike["low"] = low
    spike["high"] = max(prices[-1], close) * 1.001

    candles.append(spike)

    for step in range(padding):
        candles.append(candle(close, index + 1 + step))

    return candles


def brush_series() -> list[dict]:
    """Fitil seviyeye yalnızca sürtünüyor: süpürme değildir."""

    span = atr(shaped(zigzag(SWEEP))[-60:])

    return sweep_series(
        low=SWEPT_LEVEL - span * LIQUIDITY_DEPTH_MIN * 0.5,
        close=97.5,
    )


def wick_break_series() -> list[dict]:
    """Son mum tepeyi fitille aşıyor, kapanış altında kalıyor."""

    candles = shaped(zigzag(FALLING))

    top = market_structure(candles)["high"]

    candles[-1]["high"] = top * 1.02
    candles[-1]["close"] = top * 0.98

    return candles


class LiquiditySweepTest(unittest.TestCase):
    def test_wick_through_the_low_with_a_close_back_inside(self):
        candles = sweep_series(low=95.0, close=97.5)

        result = liquidity_sweep(candles)

        self.assertEqual(result["direction"], 1)
        self.assertEqual(result["kind"], "boga")
        self.assertGreater(result["strength"], 0.0)
        self.assertAlmostEqual(result["level"], SWEPT_LEVEL, places=6)

    def test_a_close_below_the_level_is_a_break_not_a_sweep(self):
        """Kapanış seviyenin altındaysa süpürme yoktur.

        Bu ayrım kalkarsa gerçek kırılım "dip toplandı" diye
        okunur ve bot düşen bıçağı yakalar.
        """

        candles = sweep_series(low=95.0, close=95.4)

        self.assertEqual(liquidity_sweep(candles)["direction"], 0)

    def test_brushing_the_level_is_not_a_sweep(self):
        """Fitil seviyeye sürtündüyse likidite toplanmamıştır."""

        self.assertEqual(
            liquidity_sweep(brush_series())["direction"],
            0,
        )

    def test_a_stale_sweep_is_weaker(self):
        fresh = liquidity_sweep(sweep_series(low=95.0, close=97.5))
        stale = liquidity_sweep(
            sweep_series(low=95.0, close=97.5, padding=2)
        )

        self.assertEqual(stale["direction"], 1)
        self.assertEqual(stale["age"], 2)
        self.assertLess(stale["strength"], fresh["strength"])

    def test_a_quiet_series_reports_nothing(self):
        self.assertEqual(
            liquidity_sweep(shaped(zigzag(SWEEP)))["direction"],
            0,
        )

    def test_parity_with_javascript(self):
        for name, candles in (
            ("supurme", sweep_series(low=95.0, close=97.5)),
            ("kirilim", sweep_series(low=95.0, close=95.4)),
            ("yasli", sweep_series(low=95.0, close=97.5, padding=2)),
            ("surtunme", brush_series()),
            ("sakin", shaped(zigzag(SWEEP))),
        ):
            with self.subTest(name):
                mirror = run({
                    "mode": "liquidity_sweep",
                    "candles": candles,
                })

                self.assertEqual(liquidity_sweep(candles), mirror)


if __name__ == "__main__":
    unittest.main()
