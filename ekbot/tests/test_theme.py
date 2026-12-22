"""Arayüz teması ve grafik zaman dilimleri.

Renkler tek yerden (CSS değişkenleri) gelmeli; grafik tuvaline
sabit renk yazılırsa tema değiştiğinde grafik uyumsuz kalır.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"

CSS = (WEB / "app.css").read_text(encoding="utf-8")
APP = (WEB / "app.js").read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")

# Onaylanan tasarımın paleti.
#
# Önceki palet Binance Global'inkiydi. Kullanıcının onayladığı
# yeni tasarım kendi paletini getiriyor: zemin beyaz değil açık
# gri, yeşil daha mint, kırmızı daha mercan. Sayılar burada
# kilitli çünkü palet tek yerden gelmeli — bir kartın kendi
# rengini yazması, temayı sessizce ikiye bölerdi.
APPROVED_COLORS = {
    "--bg": "#f2f4f5",
    "--surface": "#ffffff",
    "--green": "#12b76a",
    "--red": "#f04438",
    "--amber": "#f79009",
    "--text": "#101828",
    "--line": "#eaecef",
}


class ThemeTest(unittest.TestCase):
    def test_light_theme_is_default(self) -> None:
        root = CSS[CSS.index(":root {") : CSS.index("[data-theme=\"dark\"]")]

        self.assertIn("color-scheme: light", root)

        # Zemin **beyaz değil**: kartlar zeminden gölgeyle
        # ayrılıyor, bu yüzden sayfanın kendisi bir ton gri.
        self.assertIn("--bg: #f2f4f5", root)
        self.assertIn("--surface: #ffffff", root)

    def test_approved_palette(self) -> None:
        root = CSS[CSS.index(":root {") : CSS.index("[data-theme=\"dark\"]")]

        for name, value in APPROVED_COLORS.items():
            self.assertIn(
                f"{name}: {value}",
                root,
                f"{name} onaylanan tasarımın rengiyle eşleşmiyor",
            )

    def test_dark_theme_exists_and_overrides(self) -> None:
        self.assertIn('[data-theme="dark"]', CSS)

        dark = CSS[CSS.index('[data-theme="dark"]') :]
        dark = dark[: dark.index("\n}")]

        for name in ("--bg", "--surface", "--text", "--line"):
            self.assertIn(name, dark, f"koyu temada {name} tanımsız")

    def test_theme_applied_before_first_paint(self) -> None:
        head = HTML[: HTML.index("</head>")]

        self.assertIn("signalbot.theme", head)
        self.assertIn("data-theme", head)

    def test_chart_reads_theme_colors(self) -> None:
        chart = APP[APP.index("function drawChart(") :]
        chart = chart[: chart.index("\n    // ----")] if "\n    // ----" in chart else chart

        self.assertIn("themeColors.get", chart)

        # themeColors.get(...) çağrılarındaki son çare renkleri
        # sayılmaz; asıl renk her zaman temadan gelir.
        without_fallbacks = re.sub(
            r'themeColors\.get\(\s*"[^"]+",\s*"[^"]+"\s*\)',
            "THEME",
            chart,
            flags=re.S,
        )

        hardcoded = re.findall(
            r'"#[0-9a-fA-F]{3,8}"|rgba?\([^)]*\)',
            without_fallbacks,
        )

        self.assertEqual(
            hardcoded,
            [],
            f"grafikte temadan bağımsız renk kaldı: {hardcoded[:5]}",
        )

    def test_one_minute_candles_available(self) -> None:
        """Grafik dilimleri tek yerde: `market-ui.js` (EkChart).

        2026-12-23 (sahibin mobil tasarımı): 2 dk ve 10 dk, 1 dk ve
        5 dk mumlarından UTC sınırıyla toplanır; 1 gün eklendi.
        `app.js` listeyi oradan okur, ikinci bir kopya tutmaz."""

        self.assertIn("const INTERVALS = Object.keys(periods.intervals);", APP)

        ui = (WEB / "market-ui.js").read_text(encoding="utf-8")
        block = re.search(r"const intervals = \{(.*?)\};", ui, re.S)

        self.assertIsNotNone(block)

        listed = re.findall(r'"([^"]+)":', block.group(1))

        self.assertEqual(
            listed,
            ["1m", "2m", "5m", "10m", "15m", "30m", "1h", "2h", "4h", "1d"],
        )

    def test_engine_allows_one_minute(self) -> None:
        config = (WEB / "engine" / "config.js").read_text(encoding="utf-8")

        self.assertIn('"1m"', config)
        self.assertIn('"1m": 1', config)


if __name__ == "__main__":
    unittest.main()
