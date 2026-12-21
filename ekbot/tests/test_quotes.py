"""Çoklu borsa fiyat karşılaştırması.

Binance referanstır; diğer borsalar yalnızca sağlama yapar.
İki motor aynı girdiyle aynı okumayı üretmelidir.
"""

from __future__ import annotations

import unittest

from signals.quotes import build, clean_rows
from tests.test_parity import NODE, differences, run_engine as run


def row(key: str, price: float, name: str | None = None) -> dict:
    return {"exchange": key, "name": name or key, "price": price}


class QuotesTest(unittest.TestCase):
    def test_binance_is_reference_and_first(self) -> None:
        result = build([
            row("okx", 101.0),
            row("binance", 100.0),
            row("bybit", 100.5),
        ])

        self.assertTrue(result["available"])
        self.assertEqual(result["reference"], "binance")
        self.assertEqual(result["reference_price"], 100.0)

        # Binance her zaman listenin başında durur.
        self.assertEqual(result["quotes"][0]["exchange"], "binance")
        self.assertTrue(result["quotes"][0]["is_reference"])

    def test_diff_is_measured_against_binance(self) -> None:
        result = build([
            row("binance", 100.0),
            row("okx", 101.0),
        ])

        okx = next(
            item
            for item in result["quotes"]
            if item["exchange"] == "okx"
        )

        self.assertAlmostEqual(okx["diff_percent"], 1.0, places=6)

    def test_tight_market_is_aligned(self) -> None:
        result = build([
            row("binance", 100.0),
            row("okx", 100.1),
            row("bybit", 100.05),
        ])

        self.assertEqual(result["label"], "BORSALAR UYUMLU")
        self.assertEqual(result["tone"], "positive")

    def test_wide_gap_is_flagged(self) -> None:
        result = build([
            row("binance", 100.0),
            row("okx", 102.0),
            row("bybit", 101.0),
        ])

        self.assertEqual(result["label"], "AYRIŞMA VAR")
        self.assertEqual(result["tone"], "danger")
        self.assertGreater(result["spread_percent"], 0.9)

    def test_binance_premium_is_reported(self) -> None:
        """Binance diğerlerinin üstündeyse bu ayrıca yazılır."""

        result = build([
            row("binance", 101.0),
            row("okx", 100.0),
            row("bybit", 100.0),
        ])

        self.assertGreater(result["premium_percent"], 0.9)
        self.assertTrue(
            any("üstünde" in note for note in result["notes"])
        )

    def test_without_binance_there_is_no_reading(self) -> None:
        result = build([row("okx", 100.0), row("bybit", 100.5)])

        self.assertFalse(result["available"])
        self.assertIn("Binance", result["reason"])

    def test_single_source_is_not_a_comparison(self) -> None:
        result = build([row("binance", 100.0)])

        self.assertFalse(result["available"])
        self.assertEqual(result["label"], "TEK KAYNAK")

    def test_broken_rows_are_dropped(self) -> None:
        cleaned = clean_rows([
            row("binance", 100.0),
            row("okx", 0.0),
            row("bybit", -5.0),
            {"exchange": "", "price": 10.0},
            {"exchange": "gate", "price": "abc"},
            row("binance", 999.0),
        ])

        self.assertEqual(
            [item["exchange"] for item in cleaned],
            ["binance"],
        )


@unittest.skipUnless(NODE, "node bulunamadı")
class QuotesParityTest(unittest.TestCase):
    def check(self, rows) -> None:
        expected = build(rows)

        actual = run({
            "mode": "tape",
            "operation": "quotes",
            "rows": rows,
        })

        problems = differences(expected, actual)

        self.assertEqual(problems, [], "\n".join(problems[:8]))

    def test_aligned_market_matches(self) -> None:
        self.check([
            row("binance", 68000.0, "Binance Global"),
            row("okx", 68010.0, "OKX"),
            row("bybit", 67995.0, "Bybit"),
            row("kucoin", 68005.0, "KuCoin"),
        ])

    def test_divergent_market_matches(self) -> None:
        self.check([
            row("binance", 100.0, "Binance Global"),
            row("okx", 102.5, "OKX"),
            row("mexc", 99.4, "MEXC"),
        ])

    def test_missing_binance_matches(self) -> None:
        self.check([
            row("okx", 100.0, "OKX"),
            row("bybit", 100.5, "Bybit"),
        ])

    def test_symbol_formats_match(self) -> None:
        from market.exchanges import format_symbol

        styles = ["JOINED", "DASH", "UNDERSCORE"]

        for symbol in ("BTCUSDT", "PEPEUSDT", "ETHBTC", "SOLUSDC"):
            expected = {
                "formatted": [
                    format_symbol(symbol, style) for style in styles
                ]
            }

            actual = run({
                "mode": "tape",
                "operation": "quote_symbol",
                "symbol": symbol,
                "styles": styles,
            })

            self.assertEqual(differences(expected, actual), [], symbol)


if __name__ == "__main__":
    unittest.main()
