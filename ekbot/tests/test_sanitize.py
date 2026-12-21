"""Bozuk veri temizliği.

Bot kendi verisinden daha emin olamaz. Bu testler o kuralın giriş
kapısını sabitler: bozuk bir satır göstergelere ulaşmamalı, ve
ulaşamadığı sessizce geçilmemeli — atılan satır veri güvenine
yazılır.

Buradaki hataların ortak deseni şuydu: **bozuk veri, kendinden
emin bir uç sinyale dönüşüyordu.** Çapraz emir defteri "kusursuz
likidite" gibi, negatif miktar imkânsız bir dengesizlik gibi,
NaN ise hiç fark edilmeden okunuyordu.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis.quality import data_confidence
from market.binance import sanitize_klines, summarize_order_book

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


def row(
    at: int,
    open_price="100",
    high="101",
    low="99",
    close="100.5",
    volume="10",
    taker="50",
):
    """Ham Binance mum satırı."""

    return [
        at,
        open_price,
        high,
        low,
        close,
        volume,
        at + 899_999,
        "100",
        10,
        "5",
        taker,
        "0",
    ]


def level(price: float, quantity: float) -> dict:
    return {
        "price": price,
        "quantity": quantity,
        "value": price * quantity,
    }


class CandleSanitationTest(unittest.TestCase):
    def kept(self, rows):
        candles = sanitize_klines(rows, "15m")

        return [candle["open_time"] for candle in candles]

    def test_nan_never_reaches_the_indicators(self):
        """NaN sıradan eşik denetiminden kaçar.

        `nan <= 0` da `nan < 0` da False'tur; bu yüzden pozitiflik
        denetimi NaN'ı yakalamaz ve bozuk mum göstergelere kadar
        gider, oradan da sessizce her sonuca yayılır.
        """

        self.assertEqual(self.kept([row(1, close="nan"), row(2)]), [2])

    def test_infinite_price_is_dropped(self):
        self.assertEqual(self.kept([row(1, high="inf"), row(2)]), [2])

    def test_negative_volume_is_dropped(self):
        self.assertEqual(self.kept([row(1, volume="-500"), row(2)]), [2])

    def test_body_outside_the_wick_is_dropped(self):
        """`close > high` imkânsızdır ama bozuk satırda görülür.

        Geçerse `shape()` negatif fitil üretir ve gövde/aralık
        oranı 1'i aşar — formasyon okuması anlamsızlaşır.
        """

        self.assertEqual(
            self.kept([row(1, high="100.5", close="102"), row(2)]),
            [2],
        )

        self.assertEqual(
            self.kept([row(1, low="99", close="98"), row(2)]),
            [2],
        )

    def test_taker_buy_cannot_exceed_total_volume(self):
        """Agresif alım toplam hacmi aşamaz."""

        self.assertEqual(self.kept([row(1, taker="180"), row(2)]), [2])

    def test_healthy_candles_survive(self):
        self.assertEqual(self.kept([row(1), row(2), row(3)]), [1, 2, 3])

    def test_dropped_rows_are_counted(self):
        """Atılan satır sessiz kalmamalı."""

        candles = sanitize_klines(
            [row(1, close="nan"), row(2, volume="-1"), row(3)],
            "15m",
        )

        self.assertEqual(len(candles), 1)
        self.assertEqual(candles.dropped, 2)

    def test_duplicate_timestamps_are_not_counted_as_corrupt(self):
        """Aynı mumun iki kez gelmesi bozukluk değildir."""

        candles = sanitize_klines([row(1), row(1), row(2)], "15m")

        self.assertEqual(len(candles), 2)
        self.assertEqual(candles.dropped, 0)

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_drop_the_same_rows(self):
        rows = [
            row(1, close="nan"),
            row(2, high="inf"),
            row(3, volume="-500"),
            row(4, high="100.5", close="102"),
            row(5, taker="180"),
            row(6),
            row(6),
            row(7),
        ]

        mine = sanitize_klines(rows, "15m")

        theirs = run({
            "mode": "sanitize",
            "operation": "klines",
            "rows": rows,
        })

        self.assertEqual(len(mine), theirs["kept"])
        self.assertEqual(mine.dropped, theirs["dropped"])
        self.assertEqual(
            [candle["open_time"] for candle in mine],
            theirs["open_times"],
        )


class OrderBookSanitationTest(unittest.TestCase):
    def test_crossed_book_does_not_look_like_perfect_liquidity(self):
        """Bozuk verinin en tehlikeli hâli.

        Eskiden makas sıfıra kırpılıyordu: bayat ya da bozuk bir
        anlık görüntü ekranda kusursuz likidite gibi görünüyordu.
        Artık çaprazlık işaretlenir ve makas kötü yöne yazılır.
        """

        book = summarize_order_book([level(101, 10)], [level(99, 10)])

        self.assertTrue(book["crossed"])
        self.assertGreater(book["spread_percent"], 0)

    def test_healthy_book_is_not_marked_crossed(self):
        book = summarize_order_book([level(99, 10)], [level(101, 10)])

        self.assertFalse(book["crossed"])

    def test_levels_are_sorted_before_the_best_price_is_read(self):
        """Sıra borsadan gelir ama garanti edilmez."""

        book = summarize_order_book(
            [level(98, 10), level(100, 10), level(99, 10)],
            [level(103, 10), level(101, 10)],
        )

        self.assertEqual(book["best_bid"], 100)
        self.assertEqual(book["best_ask"], 101)

    def test_impossible_quantities_are_dropped(self):
        """Dengesizlik matematiksel olarak [-1, 1] dışına çıkamaz."""

        book = summarize_order_book(
            [level(100, 0), level(99, -5)],
            [level(101, 10)],
        )

        self.assertEqual(book["dropped_levels"], 2)
        self.assertGreaterEqual(book["imbalance"], -1.0)
        self.assertLessEqual(book["imbalance"], 1.0)

    def test_nan_levels_are_dropped(self):
        book = summarize_order_book(
            [level(float("nan"), 10), level(100, 10)],
            [level(101, 10)],
        )

        self.assertEqual(book["dropped_levels"], 1)
        self.assertTrue(math.isfinite(book["spread_percent"]))
        self.assertTrue(math.isfinite(book["imbalance"]))

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_read_the_same_book(self):
        cases = [
            ([level(101, 10)], [level(99, 10)]),
            ([level(98, 10), level(100, 10)], [level(103, 5), level(101, 5)]),
            ([level(100, 0), level(99, -5)], [level(101, 10)]),
            ([level(99, 10)], [level(101, 10)]),
        ]

        for index, (bids, asks) in enumerate(cases):
            with self.subTest(case=index):
                mine = summarize_order_book(bids, asks)

                theirs = run({
                    "mode": "sanitize",
                    "operation": "book",
                    "bids": bids,
                    "asks": asks,
                })

                for field in (
                    "best_bid",
                    "best_ask",
                    "crossed",
                    "dropped_levels",
                ):
                    self.assertEqual(mine[field], theirs[field], field)

                self.assertAlmostEqual(
                    mine["imbalance"],
                    theirs["imbalance"],
                    places=9,
                )


class TrustReportsCorruptionTest(unittest.TestCase):
    def report(self, **overrides):
        base = {
            "interval": "15m",
            "closed_count": 300,
            "gaps": 0,
            "stale": False,
            "outliers": {"count": 0, "max_ratio": 1.0, "share": 0.0},
            "dropped": 0,
        }

        base.update(overrides)

        return base

    def test_clean_data_loses_no_points(self):
        trust = data_confidence(
            [self.report()],
            order_book={"crossed": False, "dropped_levels": 0},
        )

        self.assertEqual(trust["score"], 100)
        self.assertEqual(trust["reasons"], [])

    def test_dropped_candles_cost_points_with_a_reason(self):
        """Temizlemek zorunda kalmak kaynağın sağlıksız olduğunun
        kanıtıdır; puan bunu göstermeli."""

        trust = data_confidence([self.report(dropped=3)])

        self.assertLess(trust["score"], 100)
        self.assertIn(
            "bozuk_mum",
            [reason["code"] for reason in trust["reasons"]],
        )

    def test_crossed_book_costs_points(self):
        trust = data_confidence(
            [self.report()],
            order_book={"crossed": True, "dropped_levels": 0},
        )

        self.assertLess(trust["score"], 100)
        self.assertIn(
            "capraz_defter",
            [reason["code"] for reason in trust["reasons"]],
        )

    def test_dropped_levels_cost_points(self):
        trust = data_confidence(
            [self.report()],
            order_book={"crossed": False, "dropped_levels": 4},
        )

        self.assertLess(trust["score"], 100)
        self.assertIn(
            "bozuk_kademe",
            [reason["code"] for reason in trust["reasons"]],
        )

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_score_corruption_alike(self):
        cases = [
            ({}, {"crossed": False, "dropped_levels": 0}),
            ({"dropped": 3}, {"crossed": False, "dropped_levels": 0}),
            ({}, {"crossed": True, "dropped_levels": 0}),
            ({"dropped": 1}, {"crossed": True, "dropped_levels": 4}),
        ]

        for index, (overrides, book) in enumerate(cases):
            with self.subTest(case=index):
                reports = [self.report(**overrides)]

                mine = data_confidence(reports, order_book=book)

                theirs = run({
                    "mode": "quality",
                    "operation": "confidence",
                    "reports": reports,
                    "order_book": book,
                })

                self.assertEqual(mine["score"], theirs["score"])
                self.assertEqual(
                    [reason["code"] for reason in mine["reasons"]],
                    [reason["code"] for reason in theirs["reasons"]],
                )


if __name__ == "__main__":
    unittest.main()
