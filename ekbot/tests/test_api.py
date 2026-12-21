"""HTTP uçlarının uçtan uca testi (ağa çıkmadan)."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market.binance as binance
import market.exchanges as exchanges
import news.feed as feed
from tests.synthetic import (
    fake_exchange_price,
    fake_futures_request_json,
    fake_request_json,
)


class ApiTest(unittest.TestCase):
    server: ThreadingHTTPServer
    thread: threading.Thread
    base: str

    @classmethod
    def setUpClass(cls) -> None:
        binance.request_json = fake_request_json
        binance.futures_request_json = fake_futures_request_json
        exchanges.fetch_price = fake_exchange_price
        binance._exchange_cache["expires_at"] = 0.0

        # Haber akışı ağ ister; testte sabit içerik kullanılır.
        feed._cache["created_at"] = 9_999_999_999.0
        feed._cache["items"] = [
            {
                "source": "Test",
                "title": "Bitcoin rally continues",
                "link": "https://example.test/1",
                "summary": "Institutional inflows",
                "published_at": 1_700_000_000_000,
                "tone": "positive",
            },
        ]
        feed._cache["errors"] = []

        import app

        from signals import journal as journal_module

        # Defter testte geçici klasöre yazsın; depo kirlenmesin.
        cls.folder = tempfile.TemporaryDirectory()

        app.service.journal = journal_module.Journal(
            Path(cls.folder.name) / "journal.json"
        )

        app.scanner.journal = app.service.journal

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.SignalBotHandler)
        cls.server.daemon_threads = True

        cls.thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True,
        )

        cls.thread.start()

        host, port = cls.server.server_address[:2]
        cls.base = f"http://{host}:{port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.folder.cleanup()

    def get(self, path: str) -> dict:
        with urllib.request.urlopen(f"{self.base}{path}", timeout=20) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read().decode("utf-8"))

    def post(self, path: str, payload: dict) -> dict:
        request = urllib.request.Request(
            f"{self.base}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))

    # ----------------------------------------------------------

    def test_index_is_served(self) -> None:
        with urllib.request.urlopen(f"{self.base}/", timeout=20) as response:
            body = response.read().decode("utf-8")

        self.assertEqual(response.status, 200)
        self.assertIn("<title>", body)

    def test_static_assets_are_served(self) -> None:
        for path in ("/static/app.js", "/static/app.css", "/sw.js", "/manifest.webmanifest"):
            with urllib.request.urlopen(f"{self.base}{path}", timeout=20) as response:
                self.assertEqual(response.status, 200, path)
                self.assertTrue(response.read())

    def test_path_traversal_is_blocked(self) -> None:
        try:
            urllib.request.urlopen(f"{self.base}/static/../config.py", timeout=20)
            status = 200
        except urllib.error.HTTPError as error:
            status = error.code

        self.assertIn(status, (403, 404))

    def test_health(self) -> None:
        data = self.get("/api/health")

        self.assertEqual(data["status"], "ok")
        self.assertIn("short", data["horizons"])
        self.assertIn("scanner", data)

    def test_market_returns_gainers_and_losers(self) -> None:
        data = self.get("/api/market")

        self.assertTrue(data["gainers"])
        self.assertTrue(data["losers"])
        self.assertIn("market", data)
        self.assertNotIn("tickers", data)

        self.assertGreaterEqual(
            data["gainers"][0]["change_percent"],
            data["gainers"][-1]["change_percent"],
        )

        self.assertLessEqual(
            data["losers"][0]["change_percent"],
            data["losers"][-1]["change_percent"],
        )

    def test_coin_detail_has_all_blocks(self) -> None:
        data = self.get("/api/coin/BTCUSDT?interval=15m")

        for key in (
            "ticker",
            "analysis",
            "forecast",
            "candles",
            "order_book",
            "trades",
            "links",
            "news",
        ):
            self.assertIn(key, data)

        horizons = data["forecast"]["horizons"]

        self.assertEqual(set(horizons), {"short", "medium", "long"})

        for horizon in horizons.values():
            self.assertNotIn("error", horizon)
            self.assertTrue(horizon["up_targets"])
            self.assertTrue(horizon["down_targets"])
            self.assertIn("invalidation", horizon)

        self.assertIn(
            "tradingview",
            data["links"],
        )

        self.assertIn("coinmarketcap", data["links"])

    def test_detail_reports_rules_quality_and_timing(self) -> None:
        data = self.get("/api/coin/BTCUSDT?interval=15m")

        report = data["rules"]

        self.assertEqual(
            [item["code"] for item in report["rules"]][:3],
            ["K1", "K2", "K3"],
        )

        self.assertIn(
            report["verdict"]["action"],
            ("ALIM İZLENEBİLİR", "SATIŞ BASKISI", "BEKLE", "UZAK DUR"),
        )

        quality = data["data_quality"]

        self.assertTrue(quality["analysis_uses_closed_candles"])
        self.assertGreater(quality["closed_candles"], 100)
        self.assertEqual(len(quality["reports"]), 3)

        timing = data["timing"]

        self.assertIn("total_ms", timing)
        self.assertIn("veri", timing["stages_ms"])
        self.assertIn("analiz", timing["stages_ms"])

    def test_chart_candles_use_compact_fields(self) -> None:
        data = self.get("/api/coin/BTCUSDT?interval=15m")

        candle = data["candles"][-1]

        self.assertEqual(
            sorted(candle),
            sorted(["t", "o", "h", "l", "c", "v", "e"]),
        )

        self.assertLessEqual(len(data["candles"]), 180)

    def test_fast_mode_skips_trades(self) -> None:
        data = self.get("/api/coin/ETHUSDT?fast=1&news=0")

        self.assertEqual(data["trades"], [])
        self.assertIn("forecast", data)

    def test_detail_is_cached_on_second_call(self) -> None:
        self.get("/api/coin/SOLUSDT?interval=15m")
        second = self.get("/api/coin/SOLUSDT?interval=15m")

        self.assertTrue(second["cached"])

    def test_detail_includes_futures_context(self) -> None:
        data = self.get("/api/coin/BTCUSDT?interval=15m")

        context = data["futures"]

        self.assertTrue(context["available"])
        self.assertGreater(context["funding_percent"], 0)
        self.assertTrue(context["notes"])

        codes = [item["code"] for item in data["rules"]["rules"]]

        self.assertIn("K11", codes)

    def test_forecast_endpoint(self) -> None:
        data = self.get("/api/forecast/ETHUSDT")

        self.assertEqual(data["symbol"], "ETHUSDT")
        self.assertIn("consensus", data)

    def test_live_endpoint(self) -> None:
        data = self.get("/api/live/SOLUSDT?interval=5m")

        self.assertEqual(data["symbol"], "SOLUSDT")
        self.assertIn("ticker", data)
        self.assertIn("trade_summary", data)

    def test_coin_carries_exchange_comparison(self) -> None:
        """Tek kaynak değil: yanıt birkaç borsanın fiyatını taşımalı."""

        data = self.get("/api/coin/BTCUSDT")
        quotes = data["quotes"]

        self.assertTrue(quotes["available"])
        self.assertGreaterEqual(quotes["sources"], 2)

        # Binance referanstır ve listenin başında durur.
        self.assertEqual(quotes["reference"], "binance")
        self.assertEqual(quotes["quotes"][0]["exchange"], "binance")
        self.assertTrue(quotes["quotes"][0]["is_reference"])

        # Her satır arayüzde rozet çizilebilsin diye ad taşır.
        for row in quotes["quotes"]:
            self.assertTrue(row["name"])
            self.assertGreater(row["price"], 0)

    def test_coin_carries_timeframe_agreement(self) -> None:
        data = self.get("/api/coin/BTCUSDT")
        frames = data["timeframes"]

        self.assertIn("available", frames)

        if frames["available"]:
            self.assertGreaterEqual(len(frames["frames"]), 2)
            self.assertIn(
                frames["dominant"],
                ("up", "down", "neutral"),
            )

    def test_new_rules_are_reported(self) -> None:
        data = self.get("/api/coin/BTCUSDT")
        codes = [check["code"] for check in data["rules"]["rules"]]

        self.assertIn("K13", codes)
        self.assertIn("K14", codes)

    def test_book_endpoint_is_light(self) -> None:
        """Defter uç noktası saniyede bir çağrılır: hafif kalmalı."""

        data = self.get("/api/book/SOLUSDT")

        self.assertEqual(data["symbol"], "SOLUSDT")
        self.assertIn("order_book", data)
        self.assertIn("trade_summary", data)

        # Ağır alanlar burada olmamalı; yoksa saniyelik yenileme
        # tam analiz kadar pahalıya gelir.
        for heavy in ("analysis", "horizons", "candles", "news"):
            self.assertNotIn(heavy, data)

    def test_candles_endpoint(self) -> None:
        data = self.get("/api/candles/BTCUSDT?interval=1h&limit=50")

        self.assertEqual(len(data["candles"]), 50)

    def test_unknown_symbol_returns_404(self) -> None:
        try:
            self.get("/api/coin/FAKEUSDT")
            status = 200
        except urllib.error.HTTPError as error:
            status = error.code

        self.assertEqual(status, 404)

    def test_search(self) -> None:
        data = self.get("/api/search?q=ET")

        self.assertTrue(
            any(item["symbol"] == "ETHUSDT" for item in data["results"])
        )

    def test_news_endpoint(self) -> None:
        data = self.get("/api/news?symbol=BTCUSDT")

        self.assertTrue(data["items"])
        self.assertIn("sentiment", data)

    def test_watchlist_roundtrip(self) -> None:
        saved = self.post("/api/watchlist", {"symbols": ["btcusdt", "ethusdt"]})

        self.assertEqual(saved["watchlist"], ["BTCUSDT", "ETHUSDT"])

        alerts = self.get("/api/alerts")

        self.assertEqual(alerts["watchlist"], ["BTCUSDT", "ETHUSDT"])

    def analyze_fresh(self, symbol: str) -> dict:
        """Önbelleğe takılmadan tam analiz çalıştırır.

        Önbellekten dönen yanıt yeni bir tahmin değildir ve
        deftere yazılmaz; testin ölçtüğü şey bu değil.
        """

        import app

        app.service._detail_cache._data.clear()

        return self.get(f"/api/coin/{symbol}")

    def test_journal_records_produced_signals(self) -> None:
        """Üretilen her tahmin deftere yazılmalı."""

        self.post("/api/journal/clear", {})

        self.analyze_fresh("BTCUSDT")

        summary = self.get("/api/journal")

        self.assertGreater(summary["total"], 0)
        self.assertEqual(summary["open"], summary["total"])
        self.assertEqual(summary["closed"], 0)

        # Karne henüz kapanmış kayıt görmediği için oransız.
        self.assertIsNone(summary["hit_rate"])

        for record in summary["recent"]:
            self.assertEqual(record["symbol"], "BTCUSDT")
            self.assertEqual(record["status"], "open")
            self.assertGreater(record["target"], 0)
            self.assertGreater(record["deadline"], record["created_at"])
            self.assertIn(
                record["horizon"],
                ("short", "medium", "long"),
            )

    def test_journal_does_not_duplicate_open_signals(self) -> None:
        """Ekran her açıldığında defter şişmemeli."""

        self.post("/api/journal/clear", {})

        self.analyze_fresh("ETHUSDT")

        before = self.get("/api/journal")["total"]

        self.assertGreater(before, 0)

        self.analyze_fresh("ETHUSDT")

        self.assertEqual(self.get("/api/journal")["total"], before)

    def test_journal_can_be_cleared(self) -> None:
        self.analyze_fresh("SOLUSDT")

        self.assertGreater(self.get("/api/journal")["total"], 0)
        self.assertEqual(
            self.post("/api/journal/clear", {}),
            {"cleared": True},
        )
        self.assertEqual(self.get("/api/journal")["total"], 0)

    def test_timestamps_follow_the_exchange_clock(self) -> None:
        """Saat kaymışsa üretilen zaman damgaları borsaya uymalı.

        Defterdeki kayıt zamanı mum zamanlarıyla karşılaştırılır;
        cihaz saatiyle yazılırsa sonuç yanlış ölçülür.
        """

        from market import clock

        self.addCleanup(clock.reset)

        # Cihaz saati borsadan iki dakika geride.
        gecikme = 120_000

        clock.reset()
        clock.apply(
            clock.device_now_ms() + gecikme + 50,
            clock.device_now_ms(),
            clock.device_now_ms() + 100,
        )

        self.assertGreater(clock.status()["skew_ms"], gecikme - 500)

        self.post("/api/journal/clear", {})

        detail = self.analyze_fresh("BTCUSDT")

        cihaz = clock.device_now_ms()

        # Yanıt zamanı borsa saatinde olmalı.
        self.assertGreater(detail["server_time"], cihaz + gecikme - 5_000)

        # Deftere yazılan zaman da aynı saatten gelmeli.
        recent = self.get("/api/journal")["recent"]

        self.assertTrue(recent)

        for record in recent:
            self.assertGreater(
                record["created_at"],
                cihaz + gecikme - 5_000,
            )

    def test_health_reports_the_clock(self) -> None:
        """Arayüz yaşları bu sapmayla hesaplar."""

        payload = self.get("/api/health")

        self.assertIn("clock", payload)
        self.assertIn("skew_ms", payload["clock"])
        self.assertIn("measured", payload["clock"])

    def test_invalid_json_body(self) -> None:
        request = urllib.request.Request(
            f"{self.base}/api/watchlist",
            data=b"not-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            urllib.request.urlopen(request, timeout=20)
            status = 200
        except urllib.error.HTTPError as error:
            status = error.code

        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
