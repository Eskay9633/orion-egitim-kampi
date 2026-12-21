"""Odak ekranı ne zaman yenilenmeli?

Kullanıcının "tahmin aksıyor" dediği şey ölçüldüğünde şu çıktı:
odak ekranı 45 saniyede bir **baştan kuruluyordu**. Tuval yeni bir
eleman oluyor, grafik bir an boşalıyor, emir defteri sıçrıyor ve
elde tutulan imleç kayboluyordu.

Oysa analiz yalnızca kapanmış mumlarla yapılır: en kısa vade 15
dakikalıksa tahmin ancak 15 dakikada bir değişebilir. Sabit tur,
aynı sonucu bir mum boyunca yirmi kez indirip yirmi kez çiziyordu.

Bu testler o kuralı sabitler. Davranış tarayıcı gerektirdiği için
burada kaynağın kendisi denetlenir — kural geri alınırsa test
kırılır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNNER = Path(__file__).resolve().parent / "ui_refresh_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


@unittest.skipUnless(NODE, "node bulunamadı")
class RefreshCadenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        result = subprocess.run(
            [NODE, str(RUNNER)],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        cls.report = json.loads(result.stdout)

    def test_no_fixed_analysis_interval(self) -> None:
        """Sabit süreli tam analiz turu geri gelmemeli."""

        self.assertTrue(self.report["sabit_tur_yok"])

    def test_refresh_follows_candle_close(self) -> None:
        self.assertTrue(self.report["kapanisa_bagli"])

    def test_unchanged_analysis_does_not_rebuild(self) -> None:
        """Sonuç aynıysa gövde baştan kurulmaz, grafik çizilir."""

        self.assertTrue(self.report["imza_karsilastirmasi"])

    def test_chart_draws_are_coalesced(self) -> None:
        """Akıştan gelen her tik ayrı çizim yaptırmamalı."""

        self.assertTrue(self.report["kareye_sikistirma"])

    def test_zoom_taps_are_not_time_throttled(self) -> None:
        """Art arda dokunuş yutulmamalı.

        Aynı dokunuşun hem pointerdown hem click üretmesini süreyle
        ayıklamak yanlıştı: 400 ms'lik kilit, üç hızlı dokunuşun
        ikisini de yutuyordu ve düğme "geç algılıyor"
        hissettiriyordu. Ölçüldü: 70'ten üç dokunuşla 20'ye
        inmesi gerekirken 45'te kalıyordu.
        """

        self.assertTrue(self.report["zoom_sure_kilidi_yok"])

    def test_window_listeners_bind_once(self) -> None:
        """Her odak çiziminde yeni dinleyici bırakılmamalı.

        Ölçüldü: dört coin açıp kapatmak dört keydown, dört resize
        ve dört orientationchange dinleyicisi bırakıyordu ve
        hiçbiri kaldırılmıyordu.
        """

        self.assertTrue(self.report["pencere_dinleyicisi_tek_sefer"])

    def test_no_duplicate_function_names(self) -> None:
        """Aynı kapsamda iki tanım: ikincisi birincisini eziyor.

        Gerçekten yaşandı: defter satırı için eklenen `duration`,
        analiz süresini biçimleyen `duration`'ı eziyordu ve
        kapanış süresi "6 sa" yerine "21600.0 sn" olarak
        yazılıyordu.
        """

        self.assertEqual(self.report["tekrar_eden_fonksiyon"], [])

    def test_trace_layer_is_off_by_default(self) -> None:
        """Geçmiş iz açık senaryonun seviyelerini bastırmamalı."""

        self.assertTrue(self.report["iz_varsayilan_kapali"])

    def test_trace_stays_in_the_past(self) -> None:
        """Sağ bölüm ileriye bakan seviyelerin yeri."""

        self.assertTrue(self.report["iz_sol_bolumde_kalir"])

    def test_trace_unit_is_the_prediction(self) -> None:
        """Üç kaydı ayrı çizmek grafiği çizgi yığınına çevirir."""

        self.assertTrue(self.report["iz_tahmin_basina"])

    def test_calibration_shows_the_interval(self) -> None:
        """Oran tek başına değil, belirsizliğiyle çizilir."""

        self.assertTrue(self.report["kalibrasyon_bantli"])

    def test_a_record_leads_to_the_chart(self) -> None:
        """Karne bir oran değil, doğrulanabilir kayıt olmalı.

        Kullanıcı borsanın grafiğinde hangi aralığa bakacağını
        bilmeden "tuttu"yu doğrulayamaz; her kayıttan grafiğe bir
        yol çıkmalı.
        """

        self.assertTrue(self.report["kayittan_grafige"])

    def test_opening_from_a_record_turns_the_trace_on(self) -> None:
        """Gelinen soru "nerede olduğu", cevabı iz katmanıdır."""

        self.assertTrue(self.report["kayittan_iz_acilir"])

    def test_the_score_screen_shows_what_it_earns(self) -> None:
        """İsabet oranı tek başına yanıltır.

        %42 tutturan bir bot, ödülü riskinden büyükse kazandırır.
        Ekran bunu söylemediği sürece kullanıcı her bakışında
        yanlış sonucu çıkarır.
        """

        self.assertTrue(self.report["beklenen_deger_var"])

    def test_the_equation_matches_the_headline(self) -> None:
        """Ekrandaki çarpım başlıktaki sayıyı vermeli.

        İsabet oranı ile getiri ortalamaları farklı bölüşümlerdir;
        aynı satırda çarpılırsa denklem tutmaz. Paylar
        yuvarlanmış yüzdeden değil **adetlerden** okunur ve tam
        sıfır getiriler kendi payında görünür.
        """

        self.assertTrue(self.report["denklem_baslikla_tutarli"])

    def test_the_strip_title_counts_what_it_shows(self) -> None:
        """Başlık 19 deyip 23 blok çizmemeli."""

        self.assertTrue(self.report["serit_basligi_dogru"])

    def test_the_expectancy_carries_its_uncertainty(self) -> None:
        """Aralık sıfırı kapsıyorsa işaretin yönü ayrışmamıştır.

        Tek örnekte hiç aralık kurulmaz ve "kanıtlandı" gibi
        mutlak bir söz ekranda durmaz; kullanılan aralığın
        varsayımları açılır bölümde yazılıdır.
        """

        self.assertTrue(self.report["beklenen_deger_belirsizligi"])

    def test_no_unmeasured_percentage_on_screen(self) -> None:
        """Ölçülmeyen bir yüzde iddia edilemez.

        `probability_up` eğilim puanının doğrusal bir
        yeniden ölçeklemesiydi: deftere yazılmıyor,
        kalibrasyona girmiyor, doğrulanamıyordu.
        """

        self.assertTrue(self.report["sahte_yuzde_yok"])

    def test_the_dial_shows_one_quantity(self) -> None:
        """Halkanın dolgusu ile ortasındaki sayı aynı şey olmalı."""

        self.assertTrue(self.report["kadran_tek_olcu"])

    def test_the_summary_names_the_measured_event(self) -> None:
        """Defter "dokunma"yı değil, sınırdan önce varmayı ölçer."""

        self.assertTrue(self.report["ozet_olcuyu_soyler"])

    def test_the_strip_keeps_real_chronological_order(self) -> None:
        """"Eskiden yeniye" diyorsa gerçek kronoloji olmalı.

        Önceki çözüm açık tahminleri şeridin sonuna taşıyordu;
        gri blok sorunu geçiyor ama sıra bozuluyordu. Şerit artık
        motorun `timeline` dizisini olduğu gibi çiziyor: gruplar
        tam defter üzerinden kuruluyor, sıra üretim sırası ve
        başlık, bloklar, sayaçlar aynı diziyi sayıyor.
        """

        self.assertTrue(self.report["serit_sonuc_gosterir"])


if __name__ == "__main__":
    unittest.main()
