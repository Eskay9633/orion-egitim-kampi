"""Uygulama içi motorun bütünlüğü.

Motor dosyaları tarayıcıda ve WebView'de script etiketiyle
yüklenir; biri eksik ya da bozuk olursa uygulama sessizce çalışmaz.
Bu testler bunu erken yakalar.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
ENGINE = WEB / "engine"

NODE = shutil.which("node") or shutil.which("nodejs")

MODULES = (
    # Yapı damgası en önce: İsabet ekranı hangi yapının
    # çalıştığını okuyabilsin.
    "build.js",
    # Coin simgeleri. Dizin üretilmiş dosyadır ve logos.js'ten
    # önce yüklenmelidir; sıra bozulursa liste hep baş harf
    # rozeti gösterir.
    "logo-index.js",
    "logos.js",
    "format.js",
    "config.js",
    "clock.js",
    "indicators.js",
    "quality.js",
    "patterns.js",
    "forecast.js",
    "links.js",
    "rules.js",
    "binance.js",
    "stream.js",
    "futures.js",
    "tape.js",
    "picks.js",
    "quotes.js",
    "timeframes.js",
    "journal.js",
    "paper.js",
    "scorecard.js",
    "notify.js",
    "lexicon.js",
    "translate.js",
    "news.js",
    "api.js",
)


class EngineAssetTest(unittest.TestCase):
    def test_all_modules_exist(self) -> None:
        for name in MODULES:
            self.assertTrue(
                (ENGINE / name).is_file(),
                f"eksik motor dosyası: {name}",
            )

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_modules_parse(self) -> None:
        for name in MODULES + ("../app.js",):
            result = subprocess.run(
                [NODE, "--check", str(ENGINE / name)],
                capture_output=True,
                text=True,
            )

            self.assertEqual(
                result.returncode,
                0,
                f"{name} sözdizimi hatası:\n{result.stderr}",
            )

    def test_index_loads_engine_in_order(self) -> None:
        html = (WEB / "index.html").read_text(encoding="utf-8")

        # Tire de eşleşmeli: üretilmiş `logo-index.js` dosyası
        # eski desene takılmıyor ve sıradan sessizce düşüyordu.
        found = re.findall(r'engine/([a-z-]+\.js)', html)

        self.assertEqual(list(found), list(MODULES))

        # Motor arayüzden önce yüklenmeli.
        self.assertLess(
            html.index("engine/api.js"),
            html.index("/static/app.js"),
        )

    def test_engine_exposes_expected_globals(self) -> None:
        expectations = {
            "build.js": "root.SBBuild",
            "format.js": "root.SBFormat",
            "config.js": "root.SBConfig",
            "clock.js": "root.SBClock",
            "patterns.js": "root.SBPatterns",
            "indicators.js": "root.SBIndicators",
            "lexicon.js": "root.SBLexicon",
            "translate.js": "root.SBTranslate",
            "quality.js": "root.SBQuality",
            "forecast.js": "root.SBForecast",
            "rules.js": "root.SBRules",
            "binance.js": "root.SBBinance",
            "stream.js": "root.SBStream",
            "futures.js": "root.SBFutures",
            "tape.js": "root.SBTape",
            "journal.js": "root.SBJournal",
            "paper.js": "root.SBPaper",
            "scorecard.js": "root.SBScorecard",
            "notify.js": "root.SBNotify",
            "news.js": "root.SBNews",
            "links.js": "root.SBLinks",
            "picks.js": "root.SBPicks",
            "quotes.js": "root.SBQuotes",
            "timeframes.js": "root.SBTimeframes",
            "api.js": "root.SBApi",
        }

        for name, symbol in expectations.items():
            source = (ENGINE / name).read_text(encoding="utf-8")
            self.assertIn(symbol, source, f"{name}: {symbol} yok")

    def test_local_api_covers_server_routes(self) -> None:
        """Uygulama sunucusuz çalışır: her adresin yerel karşılığı olmalı."""

        app = (WEB / "app.js").read_text(encoding="utf-8")
        api = (ENGINE / "api.js").read_text(encoding="utf-8")

        routes = {
            "/api/market": "market:",
            "/api/coin/": "coin:",
            "/api/live/": "live:",
            "/api/book/": "book:",
            "/api/candles/": "candles:",
            "/api/search": "search:",
            "/api/alerts": "alerts:",
        }

        for route, export in routes.items():
            self.assertIn(route, app, f"{route} yerel yönlendirmede yok")
            self.assertIn(export, api, f"{export} motorda yok")

    def test_app_falls_back_to_local_engine(self) -> None:
        source = (WEB / "app.js").read_text(encoding="utf-8")

        self.assertIn("detectMode", source)
        self.assertIn("signalbot.local", source)
        self.assertIn("localApi", source)


if __name__ == "__main__":
    unittest.main()
