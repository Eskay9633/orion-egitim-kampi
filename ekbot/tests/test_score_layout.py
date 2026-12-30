"""İsabet ekranının telefon düzeni ve bağlantıları.

Bu dosya tarayıcı açmaz: CI'da tarayıcı yok ve bir düzen testinin
ağa ya da ikili bir tarayıcıya bağlı olması, kırıldığında kimsenin
bakmadığı bir test demektir. Burada **kaynak** denetlenir —
dokunma hedefinin kaç piksel olduğu, süzgecin tek anlık görüntüden
çıkıp çıkmadığı, silme düğmesinin onay isteyip istemediği.

Gerçek ölçüm (360 / 390 / 430 px genişlikte taşma ve dokunma
hedefi) geliştirme sırasında Chromium ile yapıldı; burada
korunanlar o ölçümün dayandığı kurallar.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

APP_JS = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
APP_CSS = (ROOT / "web" / "app.css").read_text(encoding="utf-8")
INDEX = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

# İsabet ekranına ait kurallar dosyanın sonundaki bölümde.
SCORE_CSS = APP_CSS[APP_CSS.index("İsabet ekranı — telefon düzeni") :]


def rule(selector: str) -> str:
    """Bir seçicinin gövdesini döndürür."""

    match = re.search(
        re.escape(selector) + r"\s*\{([^}]*)\}",
        SCORE_CSS,
    )

    assert match, f"kural bulunamadı: {selector}"

    return match.group(1)


class TouchTargetTest(unittest.TestCase):
    """Parmak ucu yaklaşık 9 mm; 44 px altındaki hedef ıskalanır."""

    # Ekrandaki her dokunulabilir öğe ve en az yüksekliği.
    #
    # Taban 48 px: 44 px "ıskalanmayan" en küçük ölçüdür, 48 px
    # rahat dokunulan ölçüdür. Süzgeç şeridi ve şerit blokları
    # 44'teydi; ikisi de listeyi değiştiren gerçek düğmeler.
    TARGETS = (
        (".tally", "min-height", 48),
        (".seg-item", "min-height", 48),
        (".filter-chip button", "min-height", 48),
        (".score-more > summary", "min-height", 48),
        (".danger-button", "min-height", 48),
        ("#view-score button.pill", "min-height", 48),
        (".timeline .tl-block", "height", 48),
        ("#view-score .journal-row", "min-height", 48),
    )

    def test_every_touch_target_is_large_enough(self) -> None:
        for selector, prop, floor in self.TARGETS:
            body = rule(selector)

            match = re.search(
                prop + r":\s*(\d+(?:\.\d+)?)px", body
            )

            self.assertIsNotNone(
                match,
                f"{selector} için {prop} yok — dokunma hedefi ölçüsüz",
            )

            self.assertGreaterEqual(
                float(match.group(1)),
                floor,
                f"{selector} dokunma hedefi küçük",
            )

    def test_narrow_phones_keep_their_targets(self) -> None:
        """360 px altında yazı küçülür, hedef küçülmez."""

        narrow = SCORE_CSS[SCORE_CSS.index("@media (max-width: 380px)") :]

        match = re.search(r"\.tally\s*\{[^}]*min-height:\s*(\d+)px", narrow)

        self.assertIsNotNone(match)
        self.assertGreaterEqual(int(match.group(1)), 48)


class OverflowTest(unittest.TestCase):
    """360 px genişlikte yatay taşma olmamalı."""

    def test_no_fixed_width_wider_than_a_small_phone(self) -> None:
        """Sabit genişlik yoksa taşma da olmaz.

        En dar hedef cihaz 360 px; kenar boşluğu düşüldüğünde
        içerik yaklaşık 328 px. Bu bölümde sabit `width` hiç
        kullanılmıyor, ölçüler akışkan.
        """

        for match in re.finditer(
            r"(?<!min-)(?<!max-)width:\s*(\d+(?:\.\d+)?)px", SCORE_CSS
        ):
            self.assertLess(
                float(match.group(1)),
                320,
                "sabit genişlik 360 px'lik ekranda taşar",
            )

    def test_the_grids_are_fluid(self) -> None:
        """Sayaç ve olgu ızgaraları paylı sütun kullanmalı."""

        self.assertIn(
            "grid-template-columns: repeat(4, 1fr)", rule(".tally-row")
        )

        self.assertIn(
            "minmax(0, 1fr)",
            rule(".jd-facts"),
            "minmax(0,…) olmadan uzun metin sütunu şişirir",
        )

    def test_long_values_wrap_instead_of_pushing(self) -> None:
        self.assertIn("overflow-wrap: anywhere", rule(".jd-fact b"))
        self.assertIn("word-break: break-word", rule(".build-line"))


class SingleSnapshotTest(unittest.TestCase):
    """Kartlar, grafikler ve listeler aynı veri anını okumalı."""

    def score(self) -> str:
        start = APP_JS.index("    function renderScore() {")
        end = APP_JS.index("    function updateScore(changes) {")

        return APP_JS[start:end]

    def test_the_journal_is_read_once_per_draw(self) -> None:
        """Defter tek sefer okunur.

        Her kart kendi başına `journalStats()` çağırıyor olsaydı
        arka plan ölçümü iki çağrı arasında bir kaydı
        kapatabilir ve aynı ekranda iki farklı cevap durabilirdi.
        """

        body = self.score()

        self.assertEqual(body.count("SBApi.journalEntries()"), 1)
        self.assertNotIn("SBApi.journalStats()", body)

    def test_every_number_comes_from_the_filtered_subset(self) -> None:
        body = self.score()

        self.assertIn("const entries = scoreSubset(all);", body)
        self.assertIn("SBApi.journalStatsOf(entries)", body)

        # Şerit de aynı ölçümden çıkıyor.
        self.assertIn("outcomeTimeline(stats.timeline)", body)

    def test_the_detail_panel_reads_the_same_snapshot(self) -> None:
        self.assertIn("state.score.snapshot = entries;", self.score())
        self.assertIn("state.score.snapshot || []", APP_JS)

    def test_the_engine_can_measure_a_subset(self) -> None:
        """Alt küme ölçümü iki motorda da olmalı."""

        journal_js = (
            ROOT / "web" / "engine" / "journal.js"
        ).read_text(encoding="utf-8")

        self.assertIn("function stats(list) {", journal_js)
        self.assertIn("const entries = list || load();", journal_js)

        journal_py = (
            ROOT / "signals" / "journal.py"
        ).read_text(encoding="utf-8")

        self.assertIn(
            "def stats(entries: list[dict]) -> dict:", journal_py
        )


class FilterTest(unittest.TestCase):
    """Süzgeç gerçek olmalı, süs değil."""

    def test_the_horizon_choice_filters_the_records(self) -> None:
        self.assertIn(
            'entry.horizon !== filters.horizon', APP_JS
        )

    def test_the_scope_choice_separates_flagged_signals(self) -> None:
        self.assertIn(
            'filters.scope === "flagged" && !isFlagged(entry)', APP_JS
        )

        # Kural listesi motorla aynı olmalı.
        journal_py = (
            ROOT / "signals" / "journal.py"
        ).read_text(encoding="utf-8")

        for action in ("ALIM İZLENEBİLİR", "SATIŞ BASKISI"):
            self.assertIn(action, APP_JS)
            self.assertIn(action, journal_py)

    def test_the_counters_are_real_buttons(self) -> None:
        """Sayaçlara dokununca liste süzülmeli."""

        self.assertIn('data-status="${status}"', APP_JS)
        self.assertIn('aria-pressed="${active}"', APP_JS)
        self.assertIn(
            'status: state.score.status === next ? "all" : next,',
            APP_JS,
        )

    def test_the_selected_state_is_visible(self) -> None:
        """Seçili durum belirgin olmalı, sezgiye bırakılmamalı."""

        # Renk tek başına yetmez: çerçeve de değişmeli.
        self.assertIn("box-shadow: inset", rule(".tally.on"))
        # Durum kutusunun zemini zaten duruma göre renkli;
        # seçim ayrıca çerçeveyle işaretlenir.
        self.assertIn("currentColor", rule(".tally.on"))
        # Seçili sekme onaylanan tasarımda yeşil hap.
        self.assertIn("background: var(--green-soft)", rule(".seg-item.on"))

    def test_the_filter_scope_and_a_reset_are_shown(self) -> None:
        self.assertIn('id="score-reset"', APP_JS)
        self.assertIn('id="score-unfilter"', APP_JS)
        self.assertIn("filter-chip", APP_JS)

    def test_filters_survive_a_refresh(self) -> None:
        """Yenilemede kapsam kaybolmamalı."""

        self.assertIn('localStorage.getItem("signalbot.score")', APP_JS)
        self.assertIn("writeScoreFilters();", APP_JS)

    def test_the_scroll_position_survives_a_redraw(self) -> None:
        self.assertIn("const keep = holder.scrollTop;", APP_JS)
        self.assertIn("holder.scrollTop = keep;", APP_JS)


class LocalDayTest(unittest.TestCase):
    """"Bugün" cihazın yerel günü olmalı."""

    def test_the_day_starts_at_local_midnight(self) -> None:
        """UTC ile yerel gün karıştırılırsa kart yanlış günü sayar."""

        start = APP_JS.index("function localDayStart() {")
        body = APP_JS[start : start + 400]

        self.assertIn("now.getFullYear()", body)
        self.assertIn("now.getMonth()", body)
        self.assertIn("now.getDate()", body)

        # UTC karşılıkları kullanılmamalı.
        self.assertNotIn("getUTCDate()", body)
        self.assertNotIn("Date.UTC", body)

    def test_today_counts_what_was_produced_today(self) -> None:
        """Bugün üretilenlerle bugün sonuçlananlar karışmamalı."""

        self.assertIn(
            "entries.filter((entry) => entry.created_at >= since)",
            APP_JS,
        )

        self.assertIn("bugün üretilen", APP_JS)


class HeroCardTest(unittest.TestCase):
    """Üstte iki ana kart."""

    def test_the_panel_follows_the_asked_order(self) -> None:
        """Kapsam → bugün → toplam → vade → liste.

        Kullanıcı önce sayıyı görüp kapsamı sonra öğrenmemeli;
        kayıtlara ulaşmak için de altı katlı bölüm geçmemeli."""

        score = APP_JS[APP_JS.index("    function renderScore() {") :]

        body = score[score.index("panel.innerHTML = `") :]

        order = [
            'class="score-scope"',             # Kapsam şeridi
            "${todayCard(entries)}",            # Bugünkü tahminler
            "${totalCard(stats, signals)}",     # Toplam isabet
            "<span>Vade</span>",                # Vade seçimi
            "${recordListCard(",                # Tahmin listesi
            "${expectancyCard(",                # Getiri (katlı)
            "Olasılık kalibrasyonu",            # Kalibrasyon (katlı)
        ]

        seen = -1

        for needle in order:
            at = body.find(needle)

            self.assertGreater(
                at, seen, f"sıra bozuk: {needle}"
            )

            seen = at

    def test_the_donut_is_not_repeated_in_the_main_flow(self) -> None:
        """Aynı sonuç hem halka hem çubuk olarak durmasın."""

        score = APP_JS[APP_JS.index("    function renderScore() {") :]
        body = score[score.index("panel.innerHTML = `") :]

        donut = body.index("${outcomeDonut(signals)}")
        summary = body.rindex("<summary>", 0, donut)
        head = body.rindex("<details", 0, donut)

        # Halka katlanabilir bölümün içinde olmalı.
        self.assertLess(head, summary)
        self.assertIn("score-more", body[head:summary])

    def test_today_reports_every_state(self) -> None:
        start = APP_JS.index("function todayCard(entries) {")
        body = APP_JS[start : APP_JS.index("function totalCard(")]

        for label in ("tuttu", "tutmadı", "süresi doldu", "açık"):
            self.assertIn(label, body.lower())

        self.assertIn("signals.total", body)
        self.assertIn("signals.closed", body)

    def test_the_total_card_reports_open_predictions(self) -> None:
        start = APP_JS.index("function totalCard(stats, signals) {")
        body = APP_JS[start : APP_JS.index("function outcomeDonut(")]

        self.assertIn("açık — orana girmez", body)

        # Payda ve süre dolanların etkisi ayrıntıda yazılı.
        self.assertIn("sonuçlanan tahmin", APP_JS)
        self.assertIn("paydadadır", APP_JS)


class DonutTest(unittest.TestCase):
    """Halka ile merkezdeki oran aynı paydayı kullanmalı."""

    def body(self) -> str:
        start = APP_JS.index("function outcomeDonut(signals) {")

        return APP_JS[start : APP_JS.index("function outcomeTimeline(")]

    def test_open_predictions_are_not_a_slice(self) -> None:
        body = self.body()

        self.assertIn("const closed = hit + miss + expired;", body)
        self.assertNotIn('label: "açık"', body)

    def test_the_middle_uses_the_closed_set(self) -> None:
        self.assertIn("Math.round((hit / closed) * 100)", self.body())

    def test_the_open_count_is_shown_separately(self) -> None:
        self.assertIn("Açık ${open} tahmin halkaya girmez", self.body())


class TimelineWiringTest(unittest.TestCase):
    """Başlık, bloklar ve sayaçlar aynı diziyi saymalı."""

    def body(self) -> str:
        start = APP_JS.index("function outcomeTimeline(timeline) {")

        return APP_JS[start : APP_JS.index("function expectancyCard(")]

    def test_one_array_feeds_all_three(self) -> None:
        body = self.body()

        self.assertIn("const blocks = timeline || [];", body)
        self.assertIn("Son ${blocks.length} tahmin", body)
        self.assertIn("blocks.forEach((block) => {", body)
        self.assertIn("blocks\n                        .map", body)

    def test_the_blocks_open_a_prediction(self) -> None:
        self.assertIn("data-open-entry=", self.body())
        self.assertIn("[data-open-entry]", APP_JS)

    def test_there_is_only_one_detail_panel(self) -> None:
        """Aynı işin ikinci kopyası yazılmamalı."""

        self.assertEqual(
            APP_JS.count("function toggleJournalDetail("), 1
        )


class DetailTest(unittest.TestCase):
    """Kayıt ayrıntısı soruları cevaplamalı."""

    def body(self) -> str:
        start = APP_JS.index("function toggleJournalDetail(anchor, id) {")

        return APP_JS[start : APP_JS.index("    function renderScore()")]

    def test_it_names_every_requested_field(self) -> None:
        body = self.body()

        for label in (
            '"Yön"',
            '"Vade"',
            '"Üretildi"',
            '"Sonuçlandı"',
            "Giriş bölgesi",
            '"Hedef"',
            "Stop (geçersizleme)",
            "Sonuç nedeni",
            "Getiri varsayımı",
        ):
            self.assertIn(label, body)

    def test_it_separates_accuracy_from_tradability(self) -> None:
        self.assertIn("İşlem yapılabilirlik", self.body())

    def test_it_states_the_costs_are_excluded(self) -> None:
        self.assertIn("dahil değildir", self.body())

    def test_a_down_scenario_is_not_a_spot_gain(self) -> None:
        self.assertIn("spot alım kazancı", self.body())


class WordingTest(unittest.TestCase):
    """Mutlak iddialar ekranda durmamalı."""

    def test_the_headline_is_not_a_promise(self) -> None:
        self.assertNotIn("Bu bot ne kazandırıyor", APP_JS)
        self.assertIn("Varsayımsal ortalama getiri", APP_JS)

    def test_nothing_is_called_proven(self) -> None:
        self.assertNotIn("kanıtlanmadı", APP_JS)
        self.assertNotIn("işaret ölçülmüş sayılır", APP_JS)

    def test_the_interval_assumptions_are_written_down(self) -> None:
        self.assertIn("Aralığın varsayımı", APP_JS)
        self.assertIn("normal", APP_JS)

    def test_status_is_not_carried_by_colour_alone(self) -> None:
        """Renk körlüğü ve güneş altındaki ekran için."""

        self.assertIn("const SCORE_MARK = {", APP_JS)
        self.assertIn("SCORE_MARK[status]", APP_JS)
        self.assertIn("SCORE_MARK[entry.status]", APP_JS)


class MaintenanceTest(unittest.TestCase):
    """"Defteri sil" ana listeden kalkmalı."""

    def test_the_delete_button_lives_in_a_secondary_menu(self) -> None:
        start = APP_JS.index('id="score-clear"')

        # Düğmeden geriye doğru bakıldığında ikincil menü olmalı.
        before = APP_JS[max(0, start - 800) : start]

        self.assertIn("danger-zone", before)
        self.assertIn("<summary>Defter bakımı</summary>", before)

    def test_it_is_not_in_the_record_card_title(self) -> None:
        start = APP_JS.index("<span>Kayıtlar</span>")
        card = APP_JS[start : start + 600]

        self.assertNotIn("score-clear", card)

    def test_deleting_asks_for_an_explicit_confirmation(self) -> None:
        self.assertIn("window.confirm(", APP_JS)
        self.assertIn("geri alınamaz", APP_JS)
        self.assertIn("if (!ok) return;", APP_JS)


class ThemeTest(unittest.TestCase):
    """Açık tema korunur, koyu tema bozulmaz."""

    def test_the_score_styles_use_theme_tokens(self) -> None:
        """Sabit renk yazılırsa koyu temada okunmaz olur."""

        # Yalnızca gölge için sabit rgba'ya izin var.
        colours = re.findall(
            r"(?:^|\s)(?:color|background):\s*(#[0-9a-fA-F]{3,8})",
            SCORE_CSS,
        )

        self.assertEqual(colours, [], f"sabit renk: {colours}")

    def test_the_light_theme_is_still_the_default(self) -> None:
        self.assertIn("color-scheme: light;", APP_CSS)
        self.assertIn('[data-theme="dark"]', APP_CSS)


class BrandTest(unittest.TestCase):
    """EK BOT logosu korunmalı."""

    def test_the_logo_is_untouched(self) -> None:
        self.assertIn("EK", INDEX)
        self.assertIn("BOT", INDEX)

    def test_the_other_screens_keep_their_tabs(self) -> None:
        for view in ("market", "focus", "alerts", "score", "settings"):
            self.assertIn(f'data-view="{view}"', INDEX)

    def test_paper_account_lives_in_the_ledger_not_a_tab(self) -> None:
        """Kağıt hesap ayrı sekme değil (2135ff9, 2026-12-24).

        Sanal hesap Trader'ın üstüne, geçmiş hesap Karne'deki
        arşiv kartına taşındı. Sekme geri eklenmemeli; hesabın
        gösterildiği yer kalmalı."""
        self.assertNotIn('data-view="paper"', INDEX)
        self.assertNotIn('id="view-paper"', INDEX)
        self.assertIn('id="paper-panel"', INDEX)
        self.assertIn("SBApi.paperLedger", APP_JS)

    def test_news_is_not_on_the_screen(self) -> None:
        """Haber ekrandan kalktı (sahibin kararı 2026-12-22).

        Kripto haberleri Orion'da Vera'nın işidir; EK BOT ekranı
        haber göstermez ve analiz isteği haber çekmez. Haber
        sinyal kararına hiç girmediği için defter ve karne
        değişmez."""
        self.assertNotIn('data-view="news"', INDEX)
        self.assertNotIn('id="view-news"', INDEX)
        self.assertNotIn('coin-news', APP_JS)
        self.assertIn('news: false', APP_JS)


class BuildStampTest(unittest.TestCase):
    """Sürüm bilgisi doğrulanabilir olmalı."""

    def test_the_screen_shows_which_build_is_running(self) -> None:
        self.assertIn('id="score-build"', APP_JS)
        self.assertIn("window.SBBuild", APP_JS)
        self.assertIn("function renderBuildLine()", APP_JS)

    def test_the_stamp_names_where_the_engine_came_from(self) -> None:
        start = APP_JS.index("function renderBuildLine() {")
        body = APP_JS[start : start + 900]

        self.assertIn("uygulama (APK)", body)
        self.assertIn("tarayıcı", body)

    def test_the_default_version_matches_the_manifest(self) -> None:
        build = (
            ROOT / "web" / "engine" / "build.js"
        ).read_text(encoding="utf-8")

        manifest = (
            ROOT / "android" / "AndroidManifest.xml"
        ).read_text(encoding="utf-8")

        version = re.search(
            r'android:versionName="([^"]*)"', manifest
        ).group(1)

        self.assertIn(f'version: "{version}"', build)

    def test_the_build_script_stamps_the_embedded_copy(self) -> None:
        script = (
            ROOT / "android" / "build_apk.sh"
        ).read_text(encoding="utf-8")

        self.assertIn("$ASSET_DIR/engine/build.js", script)
        self.assertIn("rev-parse --short HEAD", script)


class TotalBarTest(unittest.TestCase):
    """Başlıktaki oran ile çubuk aynı paydayı kullanmalı."""

    def body(self) -> str:
        start = APP_JS.index("function totalCard(stats, signals) {")

        return APP_JS[start : APP_JS.index("function outcomeDonut(")]

    def test_the_bar_is_filled_from_the_closed_set(self) -> None:
        """Payda sonuçlanan tahmin; açıklar çubuğa girmez.

        Çubuk açıkları da sayarsa gözle okunan doluluk
        başlıktaki yüzdeyi tutmaz ve aynı kartta iki farklı
        cevap yan yana durur."""

        body = self.body()

        self.assertIn(
            "const fill = closed ? (hits / closed) * 100 : 0;", body
        )

        # Açık sayısı çubuğun payına ya da paydasına girmemeli.
        self.assertNotIn("hits / (closed + open)", body)
        self.assertNotIn("open) * 100", body)

    def test_the_headline_and_the_bar_share_a_denominator(self) -> None:
        body = self.body()

        # İkisi de signals.closed üzerinden okunur.
        self.assertIn("const closed = signals.closed || 0;", body)
        self.assertIn("Math.round(signals.hit_rate)", body)

    def test_the_counts_are_written_out(self) -> None:
        """"35 tuttu / 110 sonuçlandı" okunabilir olmalı."""

        body = self.body()

        self.assertIn("${hits} tuttu", body)
        self.assertIn("${closed} sonuçlandı", body)

    def test_open_predictions_stay_outside(self) -> None:
        body = self.body()

        self.assertIn("açık — orana girmez", body)
        self.assertIn("sonuçlanan tahmin", body)

    def test_the_headline_rate_is_neutral(self) -> None:
        """Ana oran bir başarı yargısı değildir; renk verilmez.

        %32 kötü de olabilir iyi de: bunu belirleyen ödül / risk
        oranıdır ve o, beklenen değer kartında durur. Yeşil bir
        yüzde, sayının kendisini bir karneye çevirir."""

        body = self.body()

        self.assertIn('<div class="hero-rate">${rate}</div>', body)

        # Eski davranış: Wilson aralığına göre yeşil/kırmızı.
        self.assertNotIn("hero-rate ${tone}", body)
        self.assertNotIn("signals.hit_low > 50", body)

        # Oranın kendisi nötr bir metin rengi kullanmalı.
        self.assertIn("color: var(--text)", rule(".score-hero .hero-rate"))

    def test_the_bar_colour_comes_from_a_theme_token(self) -> None:
        """Sabit renk yazılırsa koyu temada okunmaz olur.

        Çubuğun kendisi onaylanan tasarımda yeşil; yargı
        taşıyan yer **başlıktaki oran** ve o nötr kalıyor."""

        body = rule(".score-hero .hero-bar i")

        self.assertIn("var(--", body)
        self.assertNotIn("#", body)


class UnitNoteTest(unittest.TestCase):
    """Vade seçimi ölçüm birimini değiştirir; ekran söylemeli."""

    def body(self) -> str:
        start = APP_JS.index("function unitNote(horizon) {")

        return APP_JS[start : APP_JS.index("function todayCard(")]

    def test_no_note_without_a_horizon(self) -> None:
        """Her zaman duran bir uyarı, okunmayan bir uyarıdır."""

        self.assertIn('if (horizon === "all") return "";', self.body())

    def test_the_note_names_the_unit(self) -> None:
        body = self.body()

        self.assertIn("Ölçüm birimi", body)
        self.assertIn("tek kayıttır", body)
        self.assertIn("hedef", body)

    def test_every_horizon_has_a_name(self) -> None:
        start = APP_JS.index("const HORIZON_UNIT = {")
        table = APP_JS[start : APP_JS.index("function unitNote(")]

        for key in ("short", "medium", "long"):
            self.assertIn(f"{key}:", table)

    def test_the_filter_card_shows_it(self) -> None:
        self.assertIn("${unitNote(state.score.horizon)}", APP_JS)

    def test_the_note_is_readable_in_both_themes(self) -> None:
        """Sabit renk yazılmaz; tokenlar iki temada da tanımlı."""

        body = rule(".unit-note")

        self.assertIn("var(--", body)
        self.assertNotIn("#", body)


class CollapsedDetailTest(unittest.TestCase):
    """Getiri ve kalibrasyon ilk ekranı doldurmamalı."""

    def test_expectancy_is_collapsible(self) -> None:
        start = APP_JS.index("function expectancyCard(stats, signals) {")
        body = APP_JS[start : APP_JS.index("function methodNote(")]

        self.assertIn('<details class="card score-more">', body)

        # Boş durum da açılır bölüm olmalı: ekran zıplamasın.
        self.assertEqual(body.count('<details class="card score-more">'), 2)

    def test_the_headline_number_survives_the_fold(self) -> None:
        """Sayı özette durur; her bakışta bölüm açılmasın."""

        start = APP_JS.index("function expectancyCard(stats, signals) {")
        body = APP_JS[start : APP_JS.index("function methodNote(")]

        self.assertIn('<em class="sum-value ${tone}">', body)

    def test_calibration_is_collapsible(self) -> None:
        self.assertIn(
            '<details class="card score-more">\n'
            "                <summary>Olasılık kalibrasyonu</summary>",
            APP_JS,
        )

    def test_the_intro_explanation_is_folded(self) -> None:
        """Ekran açılınca sayılar görünmeli, anlatım değil.

        Beş satırlık giriş metni "Bugünkü tahminler" kartını
        katlamanın altına itiyordu."""

        head = INDEX[INDEX.index('<section class="view" id="view-score"') :]
        head = head[: head.index('<div id="score-panel">')]

        self.assertIn("<details", head)
        self.assertIn("score-more", head)
        self.assertIn('id="score-intro"', head)

        # "Yenile" katlanmaz: her zaman erişilebilir.
        summary = head.index("<details")
        self.assertLess(head.index('id="score-refresh"'), summary)

    def test_the_first_screen_is_not_a_wall_of_text(self) -> None:
        """Süzgeç kartındaki uzun anlatım açılır bölüme indi."""

        score = APP_JS[APP_JS.index("    function renderScore() {") :]

        self.assertNotIn(
            "Bir coini her açtığınızda üretilen \" +\n", score
        )

        # Kapsam kompakt bir şerit; anlatımı ölçüm bölümünde.
        self.assertIn('class="score-scope"', score)
        self.assertIn("<b>Kapsam.</b>", APP_JS)



class ConfidenceIsAScoreTest(unittest.TestCase):
    """Güven bir olasılık değil, puandır (2026-12-30)."""

    def test_gauge_says_score(self) -> None:
        self.assertIn('"güven puanı"', APP_JS)
        self.assertIn("güven puanı ${Math.round(signal.confidence", APP_JS)
        self.assertIn("güven puanı ${Math.round(entry.confidence", APP_JS)
        self.assertNotIn("güven %", APP_JS)

    def test_calibration_names_what_it_measures(self) -> None:
        self.assertIn("<summary>Olasılık kalibrasyonu</summary>", APP_JS)
        self.assertNotIn("<summary>Güven kalibrasyonu</summary>", APP_JS)


if __name__ == "__main__":
    unittest.main()
