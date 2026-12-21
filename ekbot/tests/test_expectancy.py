"""Beklenen değer: isabet oranının eksik yarısı.

Karne yalnızca "%42" diyordu. Bu sayı tek başına yanıltır: %42
tutturan bir bot, ödülü riskinden büyükse kazandırır. Ekranda
yalnızca oran durduğu sürece kullanıcı her bakışında "bot
piyasayı okuyamıyor" sonucunu çıkarır — oysa ölçülmesi gereken
şey oran ile kazanç/kayıp büyüklüğünün **çarpımıdır**.

Sayı bir vaat değil aritmetiktir: her sinyale giriş bölgesinin
**ortasından** girip hedefte ya da geçersizlemede çıkmış
olsaydınız ne olurdu. İki fiyat da kayıtta yazılıdır, o yüzden
tek tek doğrulanabilir.

Birim **tahmindir**, kayıt değil — başlıktaki oranla aynı birim.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.journal import (
    RULE_VERSION,
    expectancy,
    group_signals,
    record_return,
    stats,
)

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

CREATED = 1_700_000_000_000


def entry(
    key: str,
    horizon: str = "short",
    direction: str = "up",
    status: str = "hit",
    exit_price: float = 104.0,
    low: float = 99.0,
    high: float = 101.0,
    created: int = CREATED,
) -> dict:
    """Giriş bölgesinin ortası 100,0 olacak şekilde kurulur."""

    return {
        "id": f"{key}:{horizon}:{created}",
        "symbol": key,
        "base_asset": key.replace("USDT", ""),
        "horizon": horizon,
        "horizon_title": horizon,
        "interval": "15m",
        "direction": direction,
        "price": 100.0,
        "entry_low": low,
        "entry_high": high,
        "target": 104.0 if direction == "up" else 96.0,
        "invalidation": 97.0 if direction == "up" else 103.0,
        "probability": 70.0,
        "confidence": 75,
        "rule_action": "watch",
        "rule_score": 60,
        "created_at": created,
        "deadline": created + 3_600_000,
        "status": status,
        "resolved_at": created + 600_000,
        "outcome_price": exit_price,
        "entered": True,
        # Kayıt güncel ölçüm kuralıyla kapanmış sayılır;
        # doğrulanmış kümeye girmesi için sürümü yazılı olmalı.
        "rule_version": RULE_VERSION,
    }


class RecordReturnTest(unittest.TestCase):
    def test_it_measures_from_the_middle_of_the_zone(self):
        """Bölgenin en iyi ucundan ölçmek karneyi şişirirdi."""

        # Bölge 98–102, ortası 100. Çıkış 103 → %3.
        item = entry("AUSDT", low=98.0, high=102.0, exit_price=103.0)

        self.assertAlmostEqual(record_return(item), 3.0, places=6)

    def test_a_down_scenario_profits_when_price_falls(self):
        item = entry(
            "AUSDT",
            direction="down",
            exit_price=97.0,
            low=99.0,
            high=101.0,
        )

        self.assertAlmostEqual(record_return(item), 3.0, places=6)

    def test_a_broken_down_scenario_loses(self):
        item = entry(
            "AUSDT",
            direction="down",
            status="miss",
            exit_price=103.0,
        )

        self.assertAlmostEqual(record_return(item), -3.0, places=6)

    def test_a_record_without_an_exit_is_not_counted(self):
        """Açık kayıt getirisi bilinmez; sıfır sayılmaz."""

        self.assertIsNone(
            record_return(entry("AUSDT", status="open", exit_price=0))
        )

    def test_a_record_without_a_zone_falls_back_to_its_price(self):
        item = entry("AUSDT", low=0.0, high=0.0, exit_price=105.0)

        self.assertAlmostEqual(record_return(item), 5.0, places=6)


class ExpectancyTest(unittest.TestCase):
    def test_a_losing_hit_rate_can_still_be_profitable(self):
        """Asıl mesele: %33 isabet kazandırabilir.

        İki kayıp −%1, bir kazanç +%4 → ortalama +%0,67. Ekran
        yalnızca "%33" derse kullanıcı yanlış sonuç çıkarır.
        """

        entries = [
            entry("AUSDT", exit_price=104.0, created=CREATED),
            entry(
                "BUSDT",
                status="miss",
                exit_price=99.0,
                created=CREATED + 1000,
            ),
            entry(
                "CUSDT",
                status="miss",
                exit_price=99.0,
                created=CREATED + 2000,
            ),
        ]

        summary = stats(entries)

        self.assertEqual(summary["signals"]["hits"], 1)
        self.assertEqual(summary["signals"]["closed"], 3)

        value = summary["expectancy"]

        self.assertEqual(value["count"], 3)
        self.assertAlmostEqual(value["average"], 0.667, places=2)
        self.assertAlmostEqual(value["average_win"], 4.0, places=2)
        self.assertAlmostEqual(value["average_loss"], -1.0, places=2)

    def test_a_winning_hit_rate_can_still_lose_money(self):
        """Tersi de doğrudur: %67 isabet kaybettirebilir."""

        entries = [
            entry("AUSDT", exit_price=100.5, created=CREATED),
            entry("BUSDT", exit_price=100.5, created=CREATED + 1000),
            entry(
                "CUSDT",
                status="miss",
                exit_price=97.0,
                created=CREATED + 2000,
            ),
        ]

        summary = stats(entries)

        self.assertGreater(summary["signals"]["hit_rate"], 50)
        self.assertLess(summary["expectancy"]["average"], 0)

    def test_the_unit_is_the_prediction_not_the_record(self):
        """Üç vade tek tahmindir; getirisi ortalamalarıdır.

        Aynı anda üretilen üç kaydı ayrı saymak, bir kararı üç
        kez tartmak olurdu — başlıktaki oranla da aynı birim
        olmazdı.
        """

        group = [
            entry("AUSDT", horizon="short", exit_price=104.0),
            entry("AUSDT", horizon="medium", exit_price=102.0),
            entry("AUSDT", horizon="long", exit_price=99.0),
        ]

        signals = group_signals(group)

        self.assertEqual(len(signals), 1)

        # (%4 + %2 - %1) / 3 = %1,667
        self.assertAlmostEqual(
            signals[0]["return_percent"], 1.667, places=2
        )

        self.assertAlmostEqual(
            stats(group)["expectancy"]["average"], 1.667, places=2
        )

    def test_open_predictions_do_not_count(self):
        entries = [
            entry("AUSDT", exit_price=104.0, created=CREATED),
            entry(
                "BUSDT",
                status="open",
                exit_price=0,
                created=CREATED + 1000,
            ),
        ]

        self.assertEqual(stats(entries)["expectancy"]["count"], 1)

    def test_a_wide_interval_does_not_separate_the_sign(self):
        """Az kayıtla işaretin bile kesin olmadığı görünmeli."""

        entries = [
            entry("AUSDT", exit_price=104.0, created=CREATED),
            entry(
                "BUSDT",
                status="miss",
                exit_price=97.0,
                created=CREATED + 1000,
            ),
        ]

        value = stats(entries)["expectancy"]

        self.assertLess(value["low"], 0)
        self.assertGreater(value["high"], 0)
        self.assertFalse(value["sign_clear"])

    def test_a_consistent_run_separates_the_sign(self):
        entries = [
            entry(f"C{index}USDT", exit_price=104.0, created=CREATED + index)
            for index in range(12)
        ]

        value = stats(entries)["expectancy"]

        self.assertGreater(value["low"], 0)
        self.assertTrue(value["sign_clear"])

    def test_the_equation_produces_the_headline(self):
        """Ekrandaki çarpım başlıktaki sayıyı **vermeli**.

        Kart önce isabet oranını getiri ortalamalarıyla
        çarpıyordu: iki farklı bölüşüm. %33 × +3,17 − %67 × −2,69
        = −0,76 çıkıyor, oysa başlık +0,31 diyordu. Bir tahmin
        çoğunlukla tutmasa da getirisi artıda kapanabilir (bir
        kayıt büyük kazanır, ikisi az kaybeder), o yüzden
        "tuttu" oranı ile "kazandıran" oranı aynı şey değildir.

        Bölüşüm getirinin işaretine göre olunca özdeşlik kesindir.
        """

        entries = [
            entry("AUSDT", exit_price=104.0, created=CREATED),
            entry("BUSDT", exit_price=102.0, created=CREATED + 1000),
            entry(
                "CUSDT",
                status="miss",
                exit_price=98.5,
                created=CREATED + 2000,
            ),
            entry(
                "DUSDT",
                status="miss",
                exit_price=97.0,
                created=CREATED + 3000,
            ),
            entry(
                "EUSDT",
                direction="down",
                exit_price=96.0,
                created=CREATED + 4000,
            ),
        ]

        value = stats(entries)["expectancy"]

        share = value["win_rate"] / 100

        self.assertAlmostEqual(
            share * value["average_win"]
            + (1 - share) * value["average_loss"],
            value["average"],
            places=2,
        )

    def test_the_win_rate_is_not_the_hit_rate(self):
        """İkisi farklı bölüşümdür; fikstür bunu göstermeli.

        Çoğunluğu tutmayan bir tahmin: bir kayıt büyük kazanıyor,
        ikisi az kaybediyor. Durumu "tutmadı", getirisi artıda.
        """

        group = [
            entry("AUSDT", horizon="short", exit_price=110.0),
            entry(
                "AUSDT",
                horizon="medium",
                status="miss",
                exit_price=99.5,
            ),
            entry(
                "AUSDT",
                horizon="long",
                status="miss",
                exit_price=99.5,
            ),
        ]

        summary = stats(group)

        # Çoğunluk kaybettirdi: tahmin "tutmadı" sayılır.
        self.assertEqual(summary["signals"]["hits"], 0)
        self.assertEqual(summary["signals"]["hit_rate"], 0.0)

        # Ama getirisi artıda: (10 - 0,5 - 0,5) / 3 = +3,0
        self.assertGreater(summary["expectancy"]["average"], 0)
        self.assertEqual(summary["expectancy"]["win_rate"], 100.0)

    def test_an_empty_journal_says_nothing(self):
        value = expectancy([])

        self.assertEqual(value["count"], 0)
        self.assertIsNone(value["average"])
        self.assertFalse(value["sign_clear"])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_parity_with_javascript(self):
        entries = [
            entry("AUSDT", horizon="short", exit_price=104.0),
            entry("AUSDT", horizon="medium", exit_price=101.0),
            entry(
                "BUSDT",
                status="miss",
                exit_price=97.0,
                created=CREATED + 1000,
            ),
            entry(
                "CUSDT",
                direction="down",
                exit_price=96.5,
                created=CREATED + 2000,
            ),
            entry(
                "DUSDT",
                status="open",
                exit_price=0,
                created=CREATED + 3000,
            ),
        ]

        result = subprocess.run(
            [NODE, str(RUNNER)],
            input=json.dumps({
                "mode": "journal",
                "operation": "stats",
                "entries": entries,
            }),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            raise AssertionError(result.stderr[:1500])

        mirror = json.loads(result.stdout)
        native = json.loads(json.dumps(stats(entries)))

        self.assertEqual(native["expectancy"], mirror["expectancy"])
        self.assertEqual(native, mirror)


if __name__ == "__main__":
    unittest.main()
