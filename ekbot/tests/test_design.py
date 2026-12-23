"""Onaylanan tasarım dili ve coin simgeleri.

Kullanıcının onayladığı tasarım üç ekranı birden değiştirdi:
açık gri zemin, beyaz gölgeli kartlar, hap biçimli segment
sekmeler, yeşil hap ile işaretlenen alt gezinme ve coin
simgeleri.

Bu dosya tarayıcı açmaz; kaynak denetlenir. Gerçek ölçüm
(360 / 390 / 430 px genişlikte taşma ve dokunma hedefi)
geliştirme sırasında Chromium ile yapıldı — burada korunanlar
o ölçümün dayandığı kurallar.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CSS = (ROOT / "web" / "app.css").read_text(encoding="utf-8")
APP = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
LOGOS = (ROOT / "web" / "engine" / "logos.js").read_text(encoding="utf-8")

NODE = shutil.which("node") or shutil.which("nodejs")


def rule(selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)

    assert match, f"kural bulunamadı: {selector}"

    return match.group(1)


class SurfaceTest(unittest.TestCase):
    """Zemin gri, kartlar beyaz ve gölgeli."""

    def test_the_page_is_not_white(self) -> None:
        """Kart kenarı çizgiyle değil zeminle ayrılıyor."""

        root = CSS[CSS.index(":root {") : CSS.index('[data-theme="dark"]')]

        self.assertIn("--bg: #f2f4f5", root)
        self.assertIn("--surface: #ffffff", root)

    def test_the_tab_track_differs_from_the_page(self) -> None:
        """Segment yatağı zeminle aynı renkse hiç görünmez."""

        root = CSS[CSS.index(":root {") : CSS.index('[data-theme="dark"]')]

        bg = re.search(r"--bg:\s*(#[0-9a-f]{6})", root).group(1)
        two = re.search(r"--surface-2:\s*(#[0-9a-f]{6})", root).group(1)

        self.assertNotEqual(bg, two)

    def test_cards_use_shadow_not_border(self) -> None:
        body = rule(".card")

        self.assertIn("border: 0", body)
        self.assertIn("box-shadow: var(--shadow-soft)", body)

    def test_hidden_always_wins(self) -> None:
        """Bileşen kuralları [hidden]'ı eziyordu."""

        self.assertIn("display: none !important", rule("[hidden]"))


class SegmentTest(unittest.TestCase):
    """Sekmeler hap biçiminde, seçili olan yeşil."""

    def test_the_segment_is_a_pill_track(self) -> None:
        body = rule(".segment")

        self.assertIn("background: var(--surface-2)", body)
        self.assertIn("border-bottom: 0", body)

    def test_the_active_tab_is_green(self) -> None:
        for selector in (".segment button.active", ".seg-item.on"):
            body = rule(selector)

            self.assertIn("var(--green-soft)", body, selector)
            self.assertIn("var(--green)", body, selector)

    def test_only_one_active_rule_exists(self) -> None:
        """İkinci bir kural yenisini sessizce eziyordu."""

        self.assertEqual(CSS.count(".segment button.active {"), 1)

    def test_tabs_are_large_enough_to_tap(self) -> None:
        for selector in (".segment button", ".seg-item"):
            found = re.search(r"min-height:\s*(\d+)px", rule(selector))

            self.assertIsNotNone(found, selector)
            self.assertGreaterEqual(int(found.group(1)), 48, selector)


class BottomNavTest(unittest.TestCase):
    """Alt gezinme: sade çizgi ikon, aktif öğe yeşil hap."""

    def test_the_active_item_is_a_green_pill(self) -> None:
        body = rule(".tabbar button.active")

        self.assertIn("var(--green-soft)", body)

    def test_the_glyphs_are_line_icons(self) -> None:
        """Emoji yerine strok SVG: tasarımın ikon dili."""

        nav = HTML[HTML.index('<nav class="tabbar"') :]
        nav = nav[: nav.index("</nav>")]

        self.assertEqual(nav.count("<svg"), 5)
        self.assertEqual(nav.count("stroke-linecap"), 5)
        self.assertNotIn("📈", nav)

    def test_every_tab_is_large_enough(self) -> None:
        found = re.search(r"min-height:\s*(\d+)px", rule(".tabbar button"))

        self.assertIsNotNone(found)
        self.assertGreaterEqual(int(found.group(1)), 48)


class ScreenTitleTest(unittest.TestCase):
    """Her ekranın başında iri bir ad var."""

    def test_both_screens_have_a_title(self) -> None:
        self.assertIn("<h1>Piyasa</h1>", HTML)
        self.assertIn("<h1>Defter</h1>", HTML)

    def test_the_title_is_large(self) -> None:
        found = re.search(r"font-size:\s*(\d+)px", rule(".screen-title h1"))

        self.assertIsNotNone(found)
        self.assertGreaterEqual(int(found.group(1)), 26)


class MarketRowTest(unittest.TestCase):
    """Liste satırı: sıra · simge · kod+ad · grafik · fiyat."""

    def test_the_row_has_a_logo_column(self) -> None:
        self.assertIn("grid-template-columns: 18px 34px 1fr auto auto",
                      rule(".row"))

        self.assertIn('<span class="row-logo">${coinLogo(', APP)

    def test_the_name_sits_under_the_code(self) -> None:
        self.assertIn('<span class="row-name">${escapeHtml(', APP)
        self.assertIn("coinName(item.base_asset)", APP)

    def test_the_change_is_plain_text(self) -> None:
        """Onaylanan tasarımda yüzde dolgulu rozet değil."""

        body = rule(".row-change")

        self.assertNotIn("background:", body)
        self.assertIn("color: var(--muted)", body)

    def test_the_header_row_names_the_columns(self) -> None:
        for label in ("#", "Varlık", "Grafik", "Fiyat / 24 sa"):
            self.assertIn(label, HTML)

    def test_the_sparkline_uses_real_history(self) -> None:
        """Veri yoksa çizgi uydurulmaz."""

        self.assertIn('data-spark="${item.symbol}"', APP)

        # Satır veri gelmeden de eksiksiz görünür.
        self.assertIn("width: 58px", rule(".row-spark"))


# Açık kopyada (orion-egitim-kampi/ekbot) üçüncü kişi logoları yoktur (tools/acik-esitle.sh);
# uygulama orada baş harf rozetine düşer. Bu depoda klasör vardır ve testler koşar.
@unittest.skipUnless((ROOT / "web" / "icons" / "coins").is_dir(), "açık kopya: üçüncü kişi logoları yok")
class CoinLogoTest(unittest.TestCase):
    """Gerçek logo dosyaları; yedek baş harf rozeti."""

    COINS = ROOT / "web" / "icons" / "coins"

    def index(self) -> dict:
        import json

        return json.loads(
            (self.COINS / "index.json").read_text(encoding="utf-8")
        )

    def test_real_logo_files_are_bundled(self) -> None:
        """Marka rengindeki harf rozeti logo sayılmaz."""

        files = self.index()

        self.assertGreater(len(files), 60)

        for symbol, name in files.items():
            path = self.COINS / name

            self.assertTrue(path.exists(), f"{symbol}: dosya yok")
            self.assertGreater(path.stat().st_size, 200, symbol)

    def test_the_named_coins_have_real_logos(self) -> None:
        """Kullanıcının adını verdiği dört coin."""

        files = self.index()

        for symbol in ("ONE", "ASTR", "UNI", "SOL"):
            self.assertIn(symbol, files, f"{symbol} logosu eksik")

            path = self.COINS / files[symbol]
            head = path.read_bytes()[:8]

            # Gerçek bir SVG ya da PNG olmalı.
            self.assertTrue(
                head.startswith(b"<svg")
                or head.startswith(b"<?xml")
                or head.startswith(b"\x89PNG"),
                f"{symbol}: tanınmayan biçim",
            )

    def test_the_sources_and_terms_are_recorded(self) -> None:
        """Kaynak ve kullanım koşulları yazılı olmalı."""

        notes = (self.COINS / "KAYNAKLAR.md").read_text(encoding="utf-8")

        for needle in ("CC0", "MIT", "spothq", "trustwallet", "web3icons"):
            self.assertIn(needle, notes)

        # Her dosyanın bir satırı olmalı.
        for symbol in self.index():
            self.assertIn(f"| {symbol} |", notes, symbol)

    def test_the_embedded_index_matches_the_files(self) -> None:
        """Üretilmiş dizin ile dosyalar ayrışmamalı."""

        module = (
            ROOT / "web" / "engine" / "logo-index.js"
        ).read_text(encoding="utf-8")

        for symbol, name in self.index().items():
            self.assertIn(f'"{symbol}": "{name}"', module, symbol)

    def test_nothing_is_fetched_at_runtime(self) -> None:
        """Logolar yerel; çalışma anında indirme yok, CDN yok."""

        for forbidden in ("http://", "https://", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(forbidden, LOGOS, forbidden)

    def test_it_needs_no_api_key(self) -> None:
        for forbidden in ("apiKey", "api_key", "token", "Authorization"):
            self.assertNotIn(forbidden, LOGOS)

    def test_no_logo_is_hand_drawn(self) -> None:
        """Yaklaşık çizilmiş marka, yanlış logodur."""

        self.assertNotIn("MARKS", LOGOS)
        self.assertIn("Elle çizilmiş işaret **yoktur**", LOGOS)

    def test_the_fallback_badge_sits_behind_the_image(self) -> None:
        """Dosya gelmezse rozet kalır; kırık görsel oluşmaz.

        İlk hata yedek kaynağı dener, son hata yalnız resmi kaldırır."""

        self.assertIn("this.src=this.dataset.next", LOGOS)
        self.assertIn("delete this.dataset.next", LOGOS)
        self.assertIn("this.remove()", LOGOS)
        self.assertIn("function initials(code)", LOGOS)

        image = rule(".coin-logo img")

        self.assertIn("position: absolute", image)
        self.assertIn("object-fit: contain", image)

    def test_the_fallback_colour_is_stable(self) -> None:
        """Renk rastgele olsaydı liste kayarken oynardı."""

        body = LOGOS[
            LOGOS.index("function fallbackColor(code)") :
            LOGOS.index("function initials(code)")
        ]

        self.assertNotIn("Math.random", body)
        self.assertIn("charCodeAt", body)

    def test_the_size_keeps_its_ratio(self) -> None:
        """Bütün ekranlarda aynı boy, bozulmadan."""

        wrap = rule(".coin-logo")

        self.assertIn("border-radius: 50%", wrap)
        self.assertIn("overflow: hidden", wrap)

        # Oran: kırpma değil sığdırma.
        self.assertIn("object-fit: contain", rule(".coin-logo img"))

    def test_the_svg_files_scale(self) -> None:
        """Kök <svg> ölçüsü kalırsa CSS ile ölçeklenemez."""

        import re as _re

        for name in self.index().values():
            if not name.endswith(".svg"):
                continue

            head = (self.COINS / name).read_text(
                encoding="utf-8", errors="replace"
            )

            root_tag = _re.search(r"<svg\b[^>]*>", head)

            self.assertIsNotNone(root_tag, name)
            self.assertNotIn(" width=", root_tag.group(0), name)
            self.assertIn("viewBox", root_tag.group(0), name)

    @unittest.skipUnless(NODE, "node yok")
    def test_known_coins_get_their_brand_colour(self) -> None:
        script = (
            f"require({str(ROOT / 'web' / 'engine' / 'logos.js')!r});"
            "const L=globalThis.SBLogos;"
            "console.log(JSON.stringify({"
            "  btc: L.brandColor('BTC'),"
            "  sol: L.brandColor('SOL'),"
            "  unknown: L.brandColor('ZZZZ'),"
            "  name: L.coinName('SOL'),"
            "  bare: L.coinName('ZZZZ'),"
            "}));"
        )

        out = subprocess.run(
            [NODE, "-e", script], capture_output=True, text=True, check=True
        )

        import json

        data = json.loads(out.stdout)

        self.assertEqual(data["btc"], "#f7931a")
        self.assertEqual(data["sol"], "#9945ff")
        self.assertEqual(data["name"], "Solana")

        # Tanınmayan coin: uydurma ad yok, kodun kendisi.
        self.assertEqual(data["bare"], "ZZZZ")
        self.assertTrue(data["unknown"].startswith("hsl("))

    @unittest.skipUnless(NODE, "node yok")
    def test_unknown_coins_fall_back_cleanly(self) -> None:
        """Dosyası olmayan coinde rozet çıkar, kırık resim değil."""

        script = (
            f"require({str(ROOT / 'web' / 'engine' / 'logo-index.js')!r});"
            f"require({str(ROOT / 'web' / 'engine' / 'logos.js')!r});"
            "const L=globalThis.SBLogos;"
            "console.log(JSON.stringify({"
            "  known: L.coinLogo('SOL', 34),"
            "  unknown: L.coinLogo('ZZZZ', 34),"
            "}));"
        )

        out = subprocess.run(
            [NODE, "-e", script], capture_output=True, text=True, check=True
        )

        import json

        data = json.loads(out.stdout)

        # Tanınan coin gerçek dosyayı gösterir.
        self.assertIn("<img", data["known"])
        filename = self.index()["SOL"]
        self.assertEqual(filename, "SOL.png")
        self.assertIn(f'src="{filename}"', data["known"])
        self.assertLess(data["known"].index("<b "), data["known"].index("<img"))

        # Tanınmayan coinde resim etiketi hiç üretilmez.
        self.assertNotIn("<img", data["unknown"])
        self.assertIn(">ZZ<", data["unknown"])

        # İkisinde de rozet altta duruyor.
        for markup in data.values():
            self.assertIn('class="coin-logo"', markup)


class DeepScreenTest(unittest.TestCase):
    """Derin analiz başlığı ve grafik künyesi."""

    def test_the_title_is_centred_with_the_coin_name(self) -> None:
        self.assertIn("text-align: center", rule(".focus-title"))
        self.assertIn('$("focus-name").textContent = coinName(', APP)

    def test_the_price_change_is_plain_text(self) -> None:
        body = rule(".price-hero .pill")

        self.assertIn("background: none", body)

    def test_the_caption_names_candle_and_horizon(self) -> None:
        """Mum aralığı ile analiz vadesi ayrı şeylerdir."""

        start = APP.index("function renderChartCaption()")
        body = APP[start : APP.index("function renderChartLevels(")]

        self.assertIn("periods.intervals[data.interval]", body)
        self.assertIn("spanName[state.focus.horizon]", body)
        self.assertIn("tradeLabels[tradeBook]", body)
        self.assertRegex(body, r"mum\s+·\s+\$\{label\}")

    def test_the_order_book_keeps_its_depth(self) -> None:
        """Tasarımda üç satır görünüyor diye derinlik kalkmaz."""

        self.assertIn('id="book-panel"', APP)
        self.assertNotIn("slice(0, 3)", APP[APP.index("Emir defteri") :][:400])


if __name__ == "__main__":
    unittest.main()
