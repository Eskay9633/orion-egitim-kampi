"""Uygulama motoru: paketin şekli ve **tek dalga** kuralı.

Sunucu tarafındaki `build_coin_detail` testlerle çevriliydi ama
uygulamanın kendi yolu (`web/engine/api.js`) ağa çıktığı için
hiç ölçülmüyordu. Burada sahte bir `fetch` ile Node içinde
çalıştırılır.

En kritik ölçü isteklerin **kaç dalgada** gittiğidir. Her dalga
bir gidiş-dönüş demektir; ağa bağlı bir telefonda dalga sayısı
gecikmeyi doğrudan çarpar. Vadeli veri, borsa fiyatları, sembol
künyesi ve saat sağlaması ayrı ayrı bekleniyordu — dördü de
hiçbir şeye bağlı olmadığı hâlde.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNNER = Path(__file__).resolve().parent / "app_engine_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


@unittest.skipUnless(NODE, "node bulunamadı")
class AppEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        result = subprocess.run(
            [NODE, str(RUNNER)],
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:2000])

        cls.report = json.loads(result.stdout)

        if not cls.report["ok"]:
            raise AssertionError(cls.report["error"][:2000])

    def test_detail_has_every_block(self) -> None:
        self.assertEqual(self.report["symbol"], "BTCUSDT")
        self.assertTrue(self.report["has_forecast"])
        self.assertTrue(self.report["has_rules"])
        self.assertGreater(self.report["candles"], 100)

    def test_a_thin_favourite_still_reaches_the_list(self) -> None:
        """Hacim eşiği listeler içindir, kullanıcının seçimi için değil.

        Yıldızlanan coin ince piyasadaysa listeden sessizce
        düşüyordu: künye kümesi, piyasa listelerini kurmak için
        `scanMinQuoteVolume` ile süzülüyor ve favoriler de o
        süzülmüş kümeden okunuyordu. Doğrusu coinin listede
        **görünmesi**, "ince" diye işaretlenmesi ve sinyalinin
        kural K2 tarafından engellenmesidir.
        """

        favorites = self.report["favorites"]

        self.assertEqual(favorites["symbols"], ["INCEUSDT"])

    def test_a_thin_favourite_is_marked_thin(self) -> None:
        """Görünsün ama kendini saklamasın."""

        self.assertEqual(self.report["favorites"]["thin"], [True])

    def test_the_market_lists_still_respect_the_threshold(self) -> None:
        """Eşik kalkmadı: ince coin ilk 20'ye giremez.

        Favoriyi kurtarmak için eşiği tümden kaldırmak, piyasa
        listelerini ölü coinlerle doldururdu.
        """

        self.assertNotIn(
            "INCEUSDT",
            self.report["favorites"]["gainers"],
        )

    def test_data_quality_reports_gap_cuts(self) -> None:
        """Delik kesimi uygulamada da rapor edilir."""

        self.assertIn("gap_cuts", self.report["data_quality_keys"])
        self.assertIn("repairs", self.report["data_quality_keys"])
        self.assertIn("confidence", self.report["data_quality_keys"])

    def test_analysis_fetch_is_a_single_wave(self) -> None:
        """Analizi bekleten her istek aynı dalgada çıkmalı.

        İkinci dalgada yalnızca haber beslemesi kalabilir: haber
        beklenmez, arka planda tazelenir.
        """

        binance_waves = {
            wave
            for wave, url in (
                item.split(" ", 1) for item in self.report["urls"]
            )
            if url.startswith("https://api.binance.com")
            or url.startswith("https://fapi.binance.com")
        }

        self.assertEqual(binance_waves, {"1"})

    def test_alerts_survive_a_restart(self) -> None:
        """Uyarı listesi uygulama açılışında sıfırlanmamalı.

        Liste yalnızca bellekteydi: gece gelen bir hedef bildirimi
        sabah hiç olmamış gibi görünüyordu. Artık saklanıyor ve
        yaşı dolunca düşüyor.
        """

        store = self.report["alert_store"]

        # 30 saatlik uyarı düşer, 2 ve 1 saatlik kalır.
        self.assertEqual(store["symbols"], ["BBB", "CCC"])
        self.assertEqual(store["latest_id"], 3)

    def test_spark_is_cached_and_deduplicated(self) -> None:
        """Liste mini grafiği listeyi bekletmez ve tekrar indirmez.

        Satır başına 24 saatlik mum ucuz ama liste her
        tazelendiğinde yeniden indirilirse ucuz olmaktan çıkar.
        Aynı sembol iki kez istense de tek istek yapılmalı.
        """

        spark = self.report["spark"]

        self.assertEqual(spark["interval"], "1h")
        self.assertEqual(spark["points"], 24)

        # Aynı sembol üç yazımla istendi, tek istek çıktı.
        self.assertEqual(spark["requests_first"], 1)

        # İkinci çağrı tamamen önbellekten.
        self.assertEqual(spark["requests_second"], 0)
        self.assertEqual(spark["cached_points"], 24)

    def test_journal_only_sees_closed_candles(self) -> None:
        """Defter ölçümü oluşmakta olan muma bakmamalı.

        Sunucu tarafı `split_klines` ile son mumu ayıklıyordu,
        uygulama tarafı ham listeyi veriyordu — aynı kayıt iki
        motorda farklı sonuçlanıyordu. Ölçüldü: 600 kaydın 21'i
        (%3,5) farklı kapanıyor. Oluşmakta olan mumun yükseği ve
        düşüğü daha değişebilir; onunla ölçmek, sonucu erken ve
        yanlış yazmaktır.
        """

        defter = self.report["defter"]

        # Sahte borsa gerçekten oluşan bir mum döndürmeli, yoksa
        # test hiçbir şey sınamaz.
        self.assertTrue(defter["ham_olusan_var"])

        self.assertGreater(defter["defter_mum_sayisi"], 0)
        self.assertTrue(defter["defterin_son_mumu_kapandi"])

    def test_symbol_list_is_requested_once(self) -> None:
        """Aynı anda iki yer sembol listesini istese de tek istek."""

        info = [
            url
            for url in self.report["urls"]
            if "exchangeInfo" in url
        ]

        self.assertEqual(len(info), 1)


if __name__ == "__main__":
    unittest.main()
