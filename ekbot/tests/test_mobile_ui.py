"""Mobil arayüz (2026-12-23, sahibin onayladığı tasarım).

Grafik dilimleri `market-ui.js` (EkChart) içindedir: 2 dk ve 10 dk,
1 dk ve 5 dk mumlarından UTC sınırıyla toplanır; eksik ilk yarıdan
sahte kapanış üretilmez. Trader sekmesi, karga, Orion kataloğu ve
`/__controls` yalnız Orion içinde görünür; tek başına EK BOT ve
tarayıcı modu eskisi gibi kalır.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
APP = (WEB / "app.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
CSS = (WEB / "mobile.css").read_text(encoding="utf-8")


class MarketUiNodeTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node yok")
    def test_chart_aggregation_and_catalog(self) -> None:
        run = subprocess.run(
            ["node", "--test", str(ROOT / "tests" / "ekbot_ui.test.cjs")],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class OrionOnlyTest(unittest.TestCase):
    def test_orion_detection_excludes_standalone_app(self) -> None:
        # Tek başına EK BOT aynı adresi kullanır ama kendi köprüsü vardır.
        self.assertIn(
            'const IN_ORION = location.hostname === "signalbot.local" '
            "&& !window.SignalBotNative;",
            APP,
        )

    def test_orion_parts_are_hidden_outside_orion(self) -> None:
        self.assertIn(
            "html:not(.in-orion) .orion-only { display: none !important; }",
            CSS,
        )

        for marker in (
            'class="crow orion-only" id="orion-home"',
            '<button class="orion-only" data-view="trader">',
            '<a class="tab-link orion-only" href="/__video">',
            'class="m-route orion-only" href="/__controls"',
            'id="catalog-retry" class="m-route orion-only"',
        ):
            self.assertIn(marker, HTML)

    def test_native_views_only_inside_orion(self) -> None:
        self.assertIn("if (loadingCatalog || !IN_ORION) return;", APP)
        self.assertIn("if (IN_ORION) setInterval(refreshTrades,15000);", APP)

    def test_market_ui_loads_before_app(self) -> None:
        self.assertLess(
            HTML.index('/static/market-ui.js"'),
            HTML.index('/static/app.js"'),
        )


if __name__ == "__main__":
    unittest.main()
