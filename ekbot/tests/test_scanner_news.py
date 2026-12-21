"""Tarayıcı, haber ve servis yardımcılarının testleri."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from news.feed import (
    classify_tone,
    matches_coin,
    parse_feed,
    parse_timestamp,
    sentiment_summary,
)
from news.links import coin_keywords, external_links
from signals.scanner import MarketScanner, detect_alerts, keep_fresh
from signals.service import movement_label, normalize_interval

RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
<item>
    <title>Bitcoin ETF sees record inflows</title>
    <link>https://example.test/1</link>
    <description>&lt;p&gt;Institutional demand surges&lt;/p&gt;</description>
    <pubDate>Sat, 23 Aug 2026 10:00:00 GMT</pubDate>
</item>
<item>
    <title>Solana network halt triggers selloff</title>
    <link>https://example.test/2</link>
    <description>Traders liquidated positions</description>
    <pubDate>Sat, 23 Aug 2026 09:00:00 GMT</pubDate>
</item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry>
    <title>Ethereum upgrade approved</title>
    <link href="https://example.test/3"/>
    <summary>Network boost</summary>
    <published>2026-08-23T11:00:00Z</published>
</entry>
</feed>"""


class NewsTest(unittest.TestCase):
    def test_rss_parsing(self) -> None:
        items = parse_feed("Test", RSS)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["source"], "Test")
        self.assertNotIn("<p>", items[0]["summary"])
        self.assertGreater(items[0]["published_at"], 0)

    def test_atom_parsing(self) -> None:
        items = parse_feed("Test", ATOM)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["link"], "https://example.test/3")

    def test_tone_classification(self) -> None:
        self.assertEqual(
            classify_tone("ETF approval drives rally", ""),
            "positive",
        )

        self.assertEqual(
            classify_tone("Exchange hack causes crash", ""),
            "danger",
        )

        self.assertEqual(classify_tone("Market update", ""), "neutral")

    def test_coin_matching_uses_word_boundaries(self) -> None:
        item = {"title": "SOL breaks out", "summary": ""}
        noise = {"title": "Solidity developers meet", "summary": ""}

        self.assertTrue(matches_coin(item, coin_keywords("SOL")))
        self.assertFalse(matches_coin(noise, coin_keywords("SOL")))

    def test_sentiment_summary(self) -> None:
        items = [{"tone": "positive"}] * 4 + [{"tone": "danger"}]

        self.assertEqual(sentiment_summary(items)["tone"], "positive")
        self.assertEqual(sentiment_summary([])["tone"], "neutral")

    def test_bad_timestamp_is_zero(self) -> None:
        self.assertEqual(parse_timestamp("bilinmeyen"), 0)

    def test_external_links(self) -> None:
        links = external_links("BTCUSDT", "BTC")

        self.assertIn("BINANCE%3ABTCUSDT", links["tradingview"])
        self.assertIn("bitcoin", links["coinmarketcap"])
        self.assertIn("BTC_USDT", links["binance"])

    def test_unknown_coin_falls_back_to_search(self) -> None:
        links = external_links("ZZZUSDT", "ZZZ")

        self.assertIn("search", links["coinmarketcap"])


class ScannerTest(unittest.TestCase):
    def setUp(self) -> None:
        self._store_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._store_dir.cleanup)

    def store(self) -> str:
        return str(Path(self._store_dir.name) / "alerts.json")

    def previous(self) -> dict:
        return {
            "AAAUSDT": {
                "symbol": "AAAUSDT",
                "price": 100.0,
                "quote_volume": 1_000_000,
            },
            "BBBUSDT": {
                "symbol": "BBBUSDT",
                "price": 10.0,
                "quote_volume": 2_000_000,
            },
        }

    def current(self, price_a: float, price_b: float) -> list[dict]:
        return [
            {
                "symbol": "AAAUSDT",
                "base_asset": "AAA",
                "price": price_a,
                "quote_volume": 1_010_000,
                "change_percent": 12.0,
            },
            {
                "symbol": "BBBUSDT",
                "base_asset": "BBB",
                "price": price_b,
                "quote_volume": 2_010_000,
                "change_percent": -9.0,
            },
        ]

    def test_pump_and_dump_detected(self) -> None:
        alerts = detect_alerts(
            self.previous(),
            self.current(106.0, 9.4),
            600,
            set(),
            set(),
            set(),
            set(),
            set(),
        )

        types = {alert["type"] for alert in alerts}

        self.assertIn("pump", types)
        self.assertIn("dump", types)

    def test_quiet_market_produces_nothing(self) -> None:
        alerts = detect_alerts(
            self.previous(),
            self.current(100.2, 10.01),
            600,
            set(),
            set(),
            set(),
            set(),
            set(),
        )

        self.assertEqual(alerts, [])

    def test_top_list_entry_alerts(self) -> None:
        alerts = detect_alerts(
            self.previous(),
            self.current(100.1, 10.0),
            600,
            {"AAAUSDT"},
            {"BBBUSDT"},
            set(),
            set(),
            set(),
        )

        types = {alert["type"] for alert in alerts}

        self.assertEqual(types, {"top_gainer", "top_loser"})

    def test_watched_symbols_come_first(self) -> None:
        alerts = detect_alerts(
            self.previous(),
            self.current(106.0, 9.4),
            600,
            set(),
            set(),
            set(),
            set(),
            {"BBBUSDT"},
        )

        self.assertTrue(alerts[0]["watched"])

    def test_scanner_needs_two_runs(self) -> None:
        prices = {"value": 100.0}

        def provider() -> dict:
            tickers = [
                {
                    "symbol": "AAAUSDT",
                    "base_asset": "AAA",
                    "price": prices["value"],
                    "quote_volume": 1_000_000,
                    "change_percent": 5.0,
                },
            ]

            return {
                "tickers": tickers,
                "gainers": tickers,
                "losers": [],
            }

        scanner = MarketScanner(
            provider,
            interval_seconds=1,
            store_path=self.store(),
        )

        self.assertEqual(scanner.run_once(), 0)

        prices["value"] = 110.0

        self.assertGreaterEqual(scanner.run_once(), 1)

        payload = scanner.get_alerts()

        self.assertTrue(payload["alerts"])
        self.assertEqual(payload["latest_id"], len(payload["alerts"]))

        # Aynı kimlikten sonrası boş dönmeli.
        self.assertEqual(
            scanner.get_alerts(since=payload["latest_id"])["alerts"],
            [],
        )

    def test_alerts_survive_a_restart(self) -> None:
        """Uyarı listesi yeniden başlatmada sıfırlanmamalı.

        Liste yalnızca bellekteydi: sunucu ya da uygulama kapanınca
        gün içindeki uyarılar kayboluyordu. Artık diskte tutulur.
        """

        prices = {"value": 100.0}

        def provider():
            tickers = [
                {
                    "symbol": "AAAUSDT",
                    "base_asset": "AAA",
                    "price": prices["value"],
                    "change_percent": 5.0,
                    "quote_volume": 90_000_000.0,
                }
            ]

            return {
                "tickers": tickers,
                "gainers": tickers,
                "losers": [],
            }

        path = self.store()

        first = MarketScanner(provider, interval_seconds=1, store_path=path)
        first.run_once()

        prices["value"] = 110.0

        self.assertGreaterEqual(first.run_once(), 1)

        before = first.get_alerts()["alerts"]

        self.assertTrue(before)

        # Yeni bir örnek = uygulamanın yeniden açılması.
        second = MarketScanner(provider, interval_seconds=1, store_path=path)

        after = second.get_alerts()["alerts"]

        self.assertEqual(
            [alert["id"] for alert in after],
            [alert["id"] for alert in before],
        )

        # Sıra numarası da geri gelmeli, yoksa yeni uyarılar eski
        # kimlikleri tekrar kullanıp "görüldü" sayılırdı.
        self.assertEqual(
            second.get_alerts()["latest_id"],
            first.get_alerts()["latest_id"],
        )

    def test_old_alerts_expire(self) -> None:
        """Süresi dolan uyarı düşer, tazesi kalır."""

        hour = 3_600_000
        now_ms = 1_700_000_000_000

        kept = keep_fresh(
            [
                {"id": 1, "created_at": now_ms - 30 * hour},
                {"id": 2, "created_at": now_ms - 2 * hour},
                {"id": 3, "created_at": now_ms - hour},
            ],
            now_ms,
        )

        self.assertEqual([item["id"] for item in kept], [2, 3])

    def test_broken_store_is_ignored(self) -> None:
        """Bozuk dosya taramayı durdurmamalı."""

        path = self.store()

        Path(path).write_text("{ yarım", encoding="utf-8")

        scanner = MarketScanner(
            lambda: {"tickers": [], "gainers": [], "losers": []},
            store_path=path,
        )

        self.assertEqual(scanner.get_alerts()["alerts"], [])

    def test_clearing_also_clears_the_store(self) -> None:
        path = self.store()

        scanner = MarketScanner(
            lambda: {"tickers": [], "gainers": [], "losers": []},
            store_path=path,
        )

        scanner.alerts.append({"id": 1, "created_at": 1})
        scanner.clear()

        stored = json.loads(Path(path).read_text(encoding="utf-8"))

        self.assertEqual(stored["alerts"], [])

    def test_watchlist_is_normalised(self) -> None:
        scanner = MarketScanner(
            lambda: {"tickers": [], "gainers": [], "losers": []},
            store_path=self.store(),
        )

        self.assertEqual(
            scanner.set_watchlist(["btcusdt", "ethusdt", ""]),
            ["BTCUSDT", "ETHUSDT"],
        )


class ServiceHelperTest(unittest.TestCase):
    def test_interval_is_validated(self) -> None:
        self.assertEqual(normalize_interval("4h"), "4h")
        self.assertEqual(normalize_interval("7x"), "15m")
        self.assertEqual(normalize_interval(None), "15m")

    def test_movement_labels(self) -> None:
        self.assertEqual(movement_label(20)["tone"], "danger")
        self.assertEqual(movement_label(6)["tone"], "positive")
        self.assertEqual(movement_label(0.2)["tone"], "neutral")
        self.assertEqual(movement_label(-10)["tone"], "danger")


if __name__ == "__main__":
    unittest.main()
