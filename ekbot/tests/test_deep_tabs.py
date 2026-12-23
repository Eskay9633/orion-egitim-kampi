"""Derin analiz sekmeleri ve grafiğin senaryo tutarlılığı.

Bu dosya tarayıcı açmaz: kaynak denetlenir. Her sınama bir kez
gerçekten yanlış cevap vermiş bir soruyu koruyor.

En önemlisi grafiğin senaryo karışımıydı: tuval hem yukarı hem
aşağı hedefleri topluyor, sonra yalnızca eksene sığanları
çiziyordu. Yukarı senaryoda uzaktaki yukarı hedef eleniyor,
yakındaki aşağı hedef kalıyordu — ekranda yukarı senaryonun
girişi ve geçersizlemesi ile aşağı senaryonun hedefi yan yana
duruyor ve tek senaryo gibi okunuyordu.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
APP_CSS = (ROOT / "web" / "app.css").read_text(encoding="utf-8")

ENGINE_JS = (
    ROOT / "web" / "engine" / "forecast.js"
).read_text(encoding="utf-8")

ENGINE_PY = (
    ROOT / "signals" / "forecast.py"
).read_text(encoding="utf-8")


def css_rule(selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", APP_CSS)

    assert match, f"kural bulunamadı: {selector}"

    return match.group(1)


def paint_chart() -> str:
    start = APP_JS.index("    function paintChart() {")

    return APP_JS[start : APP_JS.index("    function renderChartLevels(")]


class ScenarioConsistencyTest(unittest.TestCase):
    """Grafik tek senaryonun seviyelerini çizmeli."""

    def test_only_the_primary_direction_is_collected(self) -> None:
        body = paint_chart()

        self.assertIn(
            'const up = horizon.primary_direction === "up";', body
        )
        self.assertIn(
            """            const primaryTargets = up
                ? horizon.up_targets
                : horizon.down_targets;""",
            body,
        )

    def test_both_directions_are_no_longer_collected(self) -> None:
        """Eski hata: iki yön de toplanıyordu."""

        body = paint_chart()

        # Karşı yön yalnızca açık denetimin arkasında toplanır.
        counter = body.index("if (state.focus.counter) {")
        collects = [
            match.start() for match in re.finditer(r"collect\(", body)
        ]

        # Tam iki çağrı: biri birincil yön, biri karşı yön.
        # İkincisi karşı yön denetiminin **içinde** olmalı.
        self.assertEqual(len(collects), 2)
        self.assertLess(collects[0], counter)
        self.assertGreater(collects[1], counter)

    def test_the_counter_scenario_is_off_by_default(self) -> None:
        self.assertIn("counter: false,", APP_JS)

    def test_the_counter_scenario_has_its_own_control(self) -> None:
        self.assertIn('id="chart-counter"', APP_JS)
        self.assertIn("function bindCounter()", APP_JS)

    def test_the_counter_stop_is_never_invented(self) -> None:
        """Motor karşı yön sınırı vermezse fiyat uydurulmaz."""

        start = APP_JS.index("function counterInvalidation(horizon) {")
        body = APP_JS[start : APP_JS.index("let chartFrame = 0;")]

        self.assertIn("return stop && stop.price > 0 ? stop : null;", body)

        # Ekran eksikliği söylemeli.
        self.assertIn("karşı yönün\n                                   geçersizlemesini üretmedi", APP_JS)

    def test_both_engines_export_the_counter_scenario(self) -> None:
        """Sınır zaten hesaplanıyordu, dışarı verilmiyordu."""

        for source in (ENGINE_JS, ENGINE_PY):
            self.assertIn("counter_invalidation", source)
            self.assertIn("counter_targets", source)
            self.assertIn("counter_direction", source)


class ChartReadabilityTest(unittest.TestCase):
    """Mumlar uzak bir hedef yüzünden ezilmemeli."""

    def test_candles_keep_half_the_axis(self) -> None:
        self.assertIn("const CANDLE_MIN_SHARE = 0.5;", APP_JS)

        body = paint_chart()

        self.assertIn("const allowed = candleSpan / CANDLE_MIN_SHARE;", body)

        # Mumlar her hâlükârda tam görünür kalmalı.
        self.assertIn("maximum = Math.max(maximum, candleHigh);", body)
        self.assertIn("minimum = Math.min(minimum, candleLow);", body)

    def test_all_levels_is_a_separate_control(self) -> None:
        self.assertIn("if (!state.focus.allLevels) {", APP_JS)
        self.assertIn('id="chart-all"', APP_JS)
        self.assertIn("allLevels: false,", APP_JS)

    def test_the_legend_left_the_canvas(self) -> None:
        """Künye mumların dörtte birini örtüyordu."""

        self.assertIn("function renderChartLevels(rows, data)", APP_JS)
        self.assertIn('id="chart-levels"', APP_JS)

        # Tuvale künye kutusu çizilmemeli.
        self.assertNotIn("--chart-legend-bg", paint_chart())

    def test_the_tools_left_the_canvas(self) -> None:
        """Düğmeler mumların köşelerini örtüyordu."""

        self.assertIn('class="chart-tools"', APP_JS)

        # Büyüt düğmesi künyeye taşındı; araç satırı yatay
        # kayabilir çünkü içindeki hiçbir denetim tek erişim
        # yolu değil.
        self.assertIn('id="chart-expand"', APP_JS)
        self.assertIn("chart-cap", APP_JS)

        # Künye ve araç satırı tuvalin **dışında** olmalı.
        chart = paint_chart()
        self.assertNotIn("chart-expand", chart)

    def test_the_candle_count_says_what_it_counts(self) -> None:
        self.assertIn('ZOOM_STEPS[clamped] + " mum"', APP_JS)
        self.assertIn('ZOOM_STEPS[state.focus.zoom] + " mum"', APP_JS)

    def test_fullscreen_keeps_a_way_out(self) -> None:
        """Araç satırı tam ekranda örtülür."""

        self.assertIn('id="chart-close"', APP_JS)
        self.assertIn(".chart-wrap.fullscreen .chart-close", APP_CSS)


class IntervalAndHorizonTest(unittest.TestCase):
    """Mum aralığı ile analiz vadesi ayrı şeylerdir."""

    def test_each_picker_is_labelled(self) -> None:
        self.assertIn("Mum aralığı", APP_JS)
        self.assertIn("Tahmin vadesi", APP_JS)

    def test_the_interval_does_not_rerun_the_analysis(self) -> None:
        """Dilim değişimi yalnızca mumları indirir."""

        start = APP_JS.index("function bindIntervals()")
        body = APP_JS[start : start + 1800]

        self.assertNotIn("journalRecord", body)

    def test_the_horizon_redraws_the_chart(self) -> None:
        """Vade değişince grafik o vadenin senaryosunu çizmeli."""

        start = APP_JS.index("function bindHorizonChips()")
        body = APP_JS[start : APP_JS.index("function bindDeepTabs()")]

        self.assertIn("renderHorizon();", body)
        self.assertIn("drawChart();", body)


class DeepTabTest(unittest.TestCase):
    """Sekmeler yalnızca görünümü değiştirir."""

    def panel(self) -> str:
        start = APP_JS.index("    function renderDeepPanel() {")

        return APP_JS[start : APP_JS.index("    function bindHorizonChips()")]

    def test_there_are_four_tabs_and_summary_is_first(self) -> None:
        start = APP_JS.index("const DEEP_TABS = [")
        table = APP_JS[start : APP_JS.index("function summaryCards(") if
                       APP_JS.index("function summaryCards(") > start
                       else start + 400]

        # 2026-12-23 (sahibin mobil tasarımı): Piyasa sekmesi Detay'a
        # (teknik) katıldı; üç sekme: Sinyal, Tahmin, Detay.
        for key in ("ozet", "senaryo", "teknik"):
            self.assertIn(f'"{key}"', table)

        self.assertNotIn('"piyasa"', table)

        self.assertIn('tab: "ozet",', APP_JS)

    def test_switching_a_tab_writes_no_journal_record(self) -> None:
        """Sekme değiştirmek yeni tahmin üretmemeli."""

        body = self.panel()

        for forbidden in (
            "journalRecord",
            "SBApi.coin(",
            "loadCoin(",
            "fetch(",
        ):
            self.assertNotIn(forbidden, body)

    def test_switching_a_tab_makes_no_request(self) -> None:
        start = APP_JS.index("    function bindDeepTabs() {")
        body = APP_JS[start : APP_JS.index("    function renderFocus(")]

        self.assertIn("renderDeepPanel();", body)

        for forbidden in ("fetch(", "SBApi.coin(", "loadFocus("):
            self.assertNotIn(forbidden, body)

    def test_the_horizon_survives_a_tab_change(self) -> None:
        """Seçili vade sekmeler arasında korunur."""

        body = self.panel()

        # Vade `state.focus.horizon`dan okunur, sabitlenmez.
        self.assertIn("key === state.focus.horizon", body)

        start = APP_JS.index("    function bindDeepTabs() {")
        tabs = APP_JS[start : APP_JS.index("    function renderFocus(")]

        self.assertNotIn("state.focus.horizon =", tabs)

    def test_the_order_book_stays_out_of_the_tabs(self) -> None:
        """Fiyat → grafik → defter sırası üstte sabit."""

        focus = APP_JS[APP_JS.index("    function renderFocus(data) {") :]
        body = focus[: focus.index("pressFeedback")] if "pressFeedback" in focus else focus

        book = body.index("<span>Emir defteri</span>")
        tabs = body.index('class="deep-tabs"')

        self.assertLess(book, tabs)

    def test_the_tab_bar_sticks_below_the_header(self) -> None:
        """Kaydırma kabı `.focus-body`; yapışma noktası 0."""

        rule = css_rule(".deep-tabs")

        self.assertIn("position: sticky", rule)
        self.assertIn("top: 0", rule)

    def test_the_tabs_are_large_enough_to_tap(self) -> None:
        rule = css_rule(".deep-tab")

        match = re.search(r"min-height:\s*(\d+)px", rule)

        self.assertIsNotNone(match)
        self.assertGreaterEqual(int(match.group(1)), 48)


class SummarySplitTest(unittest.TestCase):
    """Yön ile kural kararı ayrı iki bilgidir."""

    def body(self) -> str:
        start = APP_JS.index("    function summaryCards(data) {")

        return APP_JS[start : APP_JS.index("    function pastLinkCard(")]

    def test_both_are_shown_side_by_side(self) -> None:
        body = self.body()

        cells = re.findall(r'<div class="vs-cell">(.*?)</div>', body, re.S)
        self.assertEqual(len(cells), 2)
        self.assertIn("<small>Yön</small>", cells[0])
        self.assertIn("consensus.label", cells[0])
        self.assertIn("<small>Sinyal durumu</small>", cells[1])
        self.assertIn("verdict.action", cells[1])
        self.assertIn("kural kararı", cells[1])

    def test_the_screen_says_they_are_different_questions(self) -> None:
        body = self.body()

        self.assertIn("giriş onayı değildir", body)

    def test_the_block_reason_comes_from_the_engine(self) -> None:
        """Gerekçe motorun çıktısından okunur, uydurulmaz."""

        body = self.body()

        self.assertIn('item.status === "block"', body)
        self.assertIn("Engelin nedeni", body)

    def test_the_past_link_replaced_the_report_card_wording(self) -> None:
        self.assertIn("Geçmiş tahminler", APP_JS)

        start = APP_JS.index("    function pastLinkCard(data) {")
        body = APP_JS[start : APP_JS.index("    function bindPastLink(")]

        self.assertNotIn("bot karnesi", body)

    def test_the_past_link_filters_the_score_screen(self) -> None:
        start = APP_JS.index("    function bindPastLink(data) {")
        body = APP_JS[start : APP_JS.index("    const DEEP_TABS = [")]

        self.assertIn("updateScore({ symbol: data.symbol })", body)
        self.assertIn('showView("score")', body)


class CoinChangeTest(unittest.TestCase):
    """Yeni coin açılınca eskisinin izleri kalmamalı."""

    def test_the_signature_and_levels_are_cleared(self) -> None:
        start = APP_JS.index("    function openFocus(symbol, trader = false) {")
        body = APP_JS[start : start + 2200]

        self.assertIn('state.focus.signature = "";', body)
        self.assertIn("state.focus.cursor = null;", body)
        self.assertIn('state.focus.tab = "ozet";', body)
        self.assertIn("state.focus.counter = false;", body)
        self.assertIn('levels.innerHTML = "";', body)


class IndicatorHelpTest(unittest.TestCase):
    """Göstergeye dokununca ne olduğu açılır."""

    def test_every_shown_indicator_has_an_explanation(self) -> None:
        start = APP_JS.index("const INDICATOR_HELP = {")
        table = APP_JS[start : APP_JS.index("function bindIndicatorHelp()")]

        for name in (
            "RSI",
            "Stok. RSI",
            "ADX",
            "EMA20",
            "EMA50",
            "VWAP",
            "ATR",
            "Hacim oranı",
            "Agresif alıcı",
        ):
            self.assertIn(name, table)

    def test_it_opens_in_place(self) -> None:
        start = APP_JS.index("function bindIndicatorHelp()")
        body = APP_JS[start : APP_JS.index("function renderPatterns(")]

        self.assertIn("stat-help", body)
        self.assertIn('cell.setAttribute("tabindex", "0")', body)


if __name__ == "__main__":
    unittest.main()
