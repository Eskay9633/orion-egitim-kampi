"""Defter ne zaman ölçülür ve ne unutmaz?

Kullanıcının "İsabet boş, veri girmiyor" dediği şey ölçüldüğünde
şu çıktı: defter yalnızca **İsabet sekmesi açıldığında**
değerlendiriliyordu. Kullanıcı o ekrana girmezse hiçbir tahmin
kapanmıyor, kayıtlar açık kalıyordu.

İkinci hata daha sessizdi: giriş bölgesine değme bilgisi her
ölçümde sıfırdan hesaplanıp üzerine yazılıyordu. Kayıt yaşlandıkça
çekilen mum penceresi giriş anını dışarıda bırakır ve olmuş bir
şey olmamış olurdu.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals import journal as journal_module

RUNNER = Path(__file__).resolve().parent / "ui_refresh_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
CREATED = 1_700_000_000_000


def candle(offset: int, high: float, low: float) -> dict:
    at = CREATED + offset * MINUTE

    return {
        "open_time": at,
        "close_time": at + 15 * MINUTE - 1,
        "open": (high + low) / 2,
        "high": high,
        "low": low,
        "close": (high + low) / 2,
        "volume": 10.0,
        "quote_volume": 1000.0,
        "taker_buy_base": 5.0,
        "taker_buy_quote": 500.0,
    }


class StickyEntryTest(unittest.TestCase):
    """Bölgeye bir kez değildiyse bu bilgi silinmez."""

    def setUp(self):
        folder = tempfile.mkdtemp()

        self.addCleanup(shutil.rmtree, folder, True)

        self.journal = journal_module.Journal(
            Path(folder) / "journal.json"
        )

    def entry(self) -> dict:
        return {
            "id": "TESTUSDT:short:1",
            "symbol": "TESTUSDT",
            "base_asset": "TEST",
            "horizon": "short",
            "horizon_title": "Kısa vade",
            "interval": "15m",
            "direction": "up",
            "price": 100.0,
            "target": 110.0,
            "target_zone_low": 109.0,
            "target_zone_high": 111.0,
            "entry_low": 99.0,
            "entry_high": 101.0,
            "probability": 70.0,
            "confidence": 75,
            "invalidation": 90.0,
            "rule_action": "ALIM İZLENEBİLİR",
            "rule_score": 60,
            "created_at": CREATED,
            "deadline": CREATED + 400 * MINUTE,
            "status": "open",
            "resolved_at": 0,
            "outcome_price": 0,
            "entered": False,
            "notified_at": 0,
            "checked_at": 0,
        }

    def test_touch_survives_a_shorter_window(self):
        """Pencere daralınca "değdi" bilgisi kaybolmamalı.

        Önce bölgeye değen bir mum görülür. Sonraki ölçümde
        çekilen mumlar o anı içermez — yeniden hesap "değmedi"
        derdi, ama olmuş bir şey olmamış olamaz.
        """

        self.journal._write([self.entry()])

        # 1. tur: bölgeye değen mum penceredeydi.
        touched = [candle(15, 101.0, 99.5), candle(30, 103.0, 102.0)]

        self.journal.evaluate(
            lambda symbol, interval, limit: touched,
            CREATED + 45 * MINUTE,
        )

        self.assertTrue(self.journal.entries()[0]["entered"])

        # 2. tur: pencere kaydı, giriş anı dışarıda kaldı.
        later = [candle(60, 104.0, 103.0), candle(75, 105.0, 104.0)]

        self.journal.evaluate(
            lambda symbol, interval, limit: later,
            CREATED + 90 * MINUTE,
        )

        self.assertTrue(
            self.journal.entries()[0]["entered"],
            "değme bilgisi ikinci ölçümde silindi",
        )

    def test_untouched_record_stays_untouched(self):
        """Sticky olmak, hiç değmemiş kaydı değmiş yapmaz.

        Bölge fiyatı içine almıyor (üretimde olmaz ama elle
        yazılmış ya da bozuk bir kayıt böyle olabilir) ve hiçbir
        mum oraya uğramıyor: cevap hayır kalmalı.
        """

        entry = self.entry()

        entry["entry_low"] = 101.5
        entry["entry_high"] = 102.0

        self.journal._write([entry])

        away = [candle(15, 105.0, 104.0), candle(30, 106.0, 105.0)]

        self.journal.evaluate(
            lambda symbol, interval, limit: away,
            CREATED + 45 * MINUTE,
        )

        self.assertFalse(self.journal.entries()[0]["entered"])


@unittest.skipUnless(NODE, "node bulunamadı")
class MeasurementCadenceTest(unittest.TestCase):
    """Ölçüm İsabet ekranına bağlı kalmamalı.

    Davranış tarayıcı gerektirdiği için kaynağın kendisi
    denetlenir — kural geri alınırsa test kırılır.
    """

    @classmethod
    def setUpClass(cls):
        result = subprocess.run(
            [NODE, str(RUNNER)],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        cls.report = json.loads(result.stdout)

    def test_journal_is_measured_on_a_timer(self):
        self.assertTrue(self.report["defter_zamanlayicisi"])

    def test_journal_is_measured_when_the_app_returns(self):
        """Arka planda kapanmış tahminler öne gelince ölçülür."""

        self.assertTrue(self.report["defter_one_gelince"])

    def test_time_labels_scale_with_width(self):
        """Sabit sekiz etiket yatay ekranı boş bırakıyordu."""

        self.assertTrue(self.report["saat_etiketi_olcekli"])

    def test_fullscreen_has_an_interval_selector(self):
        """Tam ekran sayfayı örtüyor; seçici içeride de olmalı."""

        self.assertTrue(self.report["tam_ekran_dilim_secici"])

    def test_interval_selectors_share_one_decision(self):
        """İki şerit ayrı yazılırsa seçim ayrışır."""

        self.assertTrue(self.report["dilim_secici_tek_kaynak"])

    def test_recommendation_survives_a_restart(self):
        """Tavsiye her açılışta sıfırlanmamalı."""

        self.assertTrue(self.report["tavsiye_kalici"])

    def test_a_stale_recommendation_stops_anchoring(self):
        self.assertTrue(self.report["tavsiye_bayatlar"])

    def test_sweep_pool_reads_all_three_sources(self):
        """Havuz: tavsiye, favoriler ve ilk 20 yükselen.

        Sıra ve eleme `tests/test_sweep_pool.py` içinde ölçülür;
        burada yalnızca üç kaynağın da bağlı olduğu denetlenir.
        """

        self.assertTrue(self.report["tarama_havuzu"])

    def test_sweep_goes_one_coin_at_a_time(self):
        """Bir turda hepsi birden ağa çıkmasın."""

        self.assertTrue(self.report["tarama_sirali"])

    def test_enterable_list_does_not_wait_for_the_market_fetch(self):
        """Okuduğu her şey yerel; ağ çekimi düşse de çizilmeli."""

        self.assertTrue(self.report["liste_bagimsiz"])

    def test_the_redundant_scoreboard_card_is_gone(self):
        """Giriş bölgesi fiyatı içerdiği için hep %100 yazıyordu."""

        self.assertTrue(self.report["girilebilir_karnesi_kalkti"])


if __name__ == "__main__":
    unittest.main()
