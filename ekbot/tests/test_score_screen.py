"""İsabet ekranının ölçüm davranışı.

Bu dosya ekranın **çizimini** değil, ekrandaki her sayının
arkasındaki kuralı sınar. Her sınama bir kez gerçekten yanlış
cevap vermiş bir soruyu koruyor:

  * Vadesi dolmuş bir tahmin, günler sonra hedefe değdiği için
    "tuttu" yazılabiliyordu.
  * Tek bir kayıt, standart hatası sıfır sayıldığı için
    "aralık sıfırın bir tarafında" diye kesinlik iddiasına
    dönüşüyordu.
  * Getirinin işareti ile tahminin "tuttu / tutmadı" durumu
    karıştırılınca ekrandaki çarpım başlıktaki sayıyı
    vermiyordu.
  * Zaman şeridi kırpılmış bir kayıt kuyruğundan grup kuruyor,
    üçüncü kaydı kırpmanın dışında kalan açık tahminleri
    "sonuçlandı" sayıyordu.

Karar veren kodun iki kopyası var (`signals/journal.py` ve
`web/engine/journal.js`); her davranış sınaması ikisinde birden
doğrulanır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals import journal as py_journal

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
CANDLE = 15 * MINUTE

CREATED = 1_700_000_000_000

# 16 mumluk kısa vade: 15 dakika × 16 = 4 saat.
DEADLINE = CREATED + 16 * CANDLE


def entry(
    key: str = "TESTUSDT",
    horizon: str = "short",
    direction: str = "up",
    status: str = "open",
    created: int = CREATED,
    deadline: int | None = None,
    **overrides,
) -> dict:
    """Giriş bölgesinin ortası 100,0 olacak biçimde kurulur."""

    base = {
        "id": f"{key}:{horizon}:{created}",
        "symbol": key,
        "base_asset": key.replace("USDT", ""),
        "horizon": horizon,
        "horizon_title": horizon,
        "interval": "15m",
        "direction": direction,
        "price": 100.0,
        "entry_low": 99.0,
        "entry_high": 101.0,
        "target": 104.0 if direction == "up" else 96.0,
        "target_zone_low": 103.5 if direction == "up" else 95.5,
        "target_zone_high": 104.5 if direction == "up" else 96.5,
        "invalidation": 97.0 if direction == "up" else 103.0,
        "probability": 70.0,
        "confidence": 75,
        "rule_action": "ALIM İZLENEBİLİR",
        "rule_score": 60,
        "created_at": created,
        "deadline": DEADLINE if deadline is None else deadline,
        "status": status,
        "resolved_at": 0,
        "outcome_price": 0,
        "outcome_reason": "",
        "outcome_unproven": False,
        "rule_version": py_journal.RULE_VERSION,
        "entered": True,
        "notified_at": 0,
        "checked_at": 0,
    }

    base.update(overrides)

    return base


def candle(offset_minutes: int, high: float, low: float) -> dict:
    """`offset_minutes` dakika sonra **açılan** 15 dakikalık mum."""

    open_time = CREATED + offset_minutes * MINUTE

    return {
        "open_time": open_time,
        "close_time": open_time + CANDLE - 1,
        "open": 100.0,
        "high": high,
        "low": low,
        "close": (high + low) / 2,
        "volume": 10.0,
    }


def js(payload: dict) -> dict:
    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
    )

    if result.returncode != 0:
        raise AssertionError(result.stderr[:1500])

    return json.loads(result.stdout)


class DeadlineTest(unittest.TestCase):
    """Vade, ölçümün sınırıdır."""

    def resolve(self, item, candles, now):
        outcome = py_journal.resolve(item, candles, now)

        if NODE:
            self.assertEqual(
                outcome,
                js({
                    "mode": "journal",
                    "operation": "resolve",
                    "entry": item,
                    "candles": candles,
                    "now": now,
                }),
                "Python ve JavaScript aynı sonucu vermeli",
            )

        return outcome

    def test_a_touch_after_the_deadline_is_not_a_hit(self) -> None:
        """Ölçümün kırdığı asıl kural buydu.

        `resolve` hedef/stop kontrolünü vade kontrolünden **önce**
        yapıyor ve mumları yalnızca `open_time >= created_at` ile
        süzüyordu. Vadesi dört saatte dolan bir tahmin, iki gün
        sonra hedefe değdiği için "tuttu" yazılıyordu: ekrandaki
        isabet oranı, ölçmediği bir başarıyı sayıyordu.
        """

        # Vade içinde hiçbir şey olmuyor; temas vadeden sonra.
        candles = [
            candle(15, 101.0, 99.0),
            candle(255, 110.0, 99.0),
        ]

        outcome = self.resolve(entry(), candles, DEADLINE + 10 * CANDLE)

        self.assertEqual(outcome["status"], py_journal.EXPIRED)
        self.assertEqual(outcome["reason"], py_journal.REASON_DEADLINE)

    def test_a_stop_after_the_deadline_is_not_a_miss_either(self) -> None:
        """Kural simetrik: vade sonrası stop da sayılmaz."""

        candles = [
            candle(15, 101.0, 99.0),
            candle(255, 101.0, 90.0),
        ]

        outcome = self.resolve(entry(), candles, DEADLINE + 10 * CANDLE)

        self.assertEqual(outcome["status"], py_journal.EXPIRED)

    def test_the_expiry_price_comes_from_inside_the_window(self) -> None:
        """Süre dolumu çıkışı vade sonrasındaki mumdan alınmaz.

        Eski kod `relevant[-1]`i kullanıyordu; liste vade
        sonrasını da içerdiği için çıkış fiyatı günler sonraki bir
        mumdan geliyor, "varsayımsal getiri" ölçülmemiş bir
        hareketi sayıyordu.
        """

        inside = candle(225, 102.0, 100.0)
        outside = candle(255, 130.0, 128.0)

        outcome = self.resolve(
            entry(),
            [candle(15, 101.0, 99.0), inside, outside],
            DEADLINE + 10 * CANDLE,
        )

        self.assertEqual(outcome["price"], inside["close"])
        self.assertNotEqual(outcome["price"], outside["close"])

    def test_a_candle_straddling_the_deadline_is_marked_unproven(
        self,
    ) -> None:
        """Sınır mumu olay sırasını kanıtlamaz.

        Vade bir mumun ortasında bitiyorsa o mumun hedefe değmesi,
        vade **dolmadan** değdiğini göstermez. Sonuç sayılmaz ama
        belirsizlik de gizlenmez: kayıt "doğrulanamadı" diye
        işaretlenir.
        """

        # Vadeyi kesen mum: 225. dakikada açılıyor, 240'ta biten
        # vadeden sonra kapanıyor ve hedefe değiyor.
        straddling = candle(233, 105.0, 99.0)

        self.assertLess(straddling["open_time"], DEADLINE)
        self.assertGreater(straddling["close_time"], DEADLINE)

        outcome = self.resolve(
            entry(),
            [candle(15, 101.0, 99.0), straddling],
            DEADLINE + CANDLE,
        )

        self.assertEqual(outcome["status"], py_journal.EXPIRED)
        self.assertTrue(outcome["unproven"])
        self.assertEqual(
            outcome["reason"], py_journal.REASON_DEADLINE_BOUNDARY
        )

    def test_a_touch_inside_the_window_still_counts(self) -> None:
        """Düzeltme ölçümü kısıtlamamalı: vade içi temas sayılır."""

        outcome = self.resolve(
            entry(),
            [candle(15, 104.5, 99.0)],
            CREATED + 60 * MINUTE,
        )

        self.assertEqual(outcome["status"], py_journal.HIT)
        self.assertEqual(outcome["reason"], py_journal.REASON_TARGET)

    def test_expiry_without_any_candle_is_unproven(self) -> None:
        """Eksik mum geçmişi ölçülmüş sonuç sayılmaz."""

        outcome = self.resolve(entry(), [], DEADLINE + CANDLE)

        self.assertEqual(outcome["status"], py_journal.EXPIRED)
        self.assertTrue(outcome["unproven"])
        self.assertEqual(outcome["price"], 0)

    def test_the_same_candle_policy_is_a_miss_in_both_engines(
        self,
    ) -> None:
        """Aynı mumda hedef ve stop: politika açık ve ortak."""

        outcome = self.resolve(
            entry(),
            [candle(15, 105.0, 96.0)],
            CREATED + 60 * MINUTE,
        )

        self.assertEqual(outcome["status"], py_journal.MISS)
        self.assertEqual(outcome["reason"], py_journal.REASON_BOTH)


class CoverageTest(unittest.TestCase):
    """Yeniden ölçüm ancak geçmiş yeterliyse yapılabilir."""

    def test_a_late_candle_window_does_not_cover_the_entry(self) -> None:
        self.assertFalse(
            py_journal.covers_window(entry(), [candle(120, 101.0, 99.0)])
        )

    def test_a_window_reaching_the_entry_covers_it(self) -> None:
        self.assertTrue(
            py_journal.covers_window(entry(), [candle(0, 101.0, 99.0)])
        )

    def test_no_candles_never_covers(self) -> None:
        self.assertFalse(py_journal.covers_window(entry(), []))

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_parity(self) -> None:
        for candles in ([], [candle(0, 101.0, 99.0)], [candle(120, 101.0, 99.0)]):
            self.assertEqual(
                py_journal.covers_window(entry(), candles),
                js({
                    "mode": "journal",
                    "operation": "covers",
                    "entry": entry(),
                    "candles": candles,
                })["covers"],
            )


class UncertaintyTest(unittest.TestCase):
    """Tek örnek kesinlik üretemez."""

    def test_a_single_sample_has_no_interval(self) -> None:
        """Eskiden tek örnekte standart hata sıfır kabul ediliyordu.

        `low == high == ortalama` çıkıyor, `proven` de True
        oluyordu: bir tek kayıt "işaret ölçülmüş sayılır" diye
        ekrana geliyordu. Ortalama gösterilebilir; aralık ve
        kesinlik iddiası gösterilemez.
        """

        value = py_journal.expectancy([{"return_percent": 4.0}])

        self.assertEqual(value["count"], 1)
        self.assertAlmostEqual(value["average"], 4.0)
        self.assertIsNone(value["low"])
        self.assertIsNone(value["high"])
        self.assertFalse(value["sign_clear"])

    def test_two_samples_do_produce_an_interval(self) -> None:
        value = py_journal.expectancy([
            {"return_percent": 4.0},
            {"return_percent": 2.0},
        ])

        self.assertIsNotNone(value["low"])
        self.assertLess(value["low"], value["average"])
        self.assertGreater(value["high"], value["average"])

    def test_the_interval_only_clears_the_sign_when_it_should(
        self,
    ) -> None:
        wide = py_journal.expectancy([
            {"return_percent": 4.0},
            {"return_percent": -3.0},
        ])

        self.assertFalse(wide["sign_clear"])

        tight = py_journal.expectancy(
            [{"return_percent": 4.0 + index * 0.01} for index in range(12)]
        )

        self.assertTrue(tight["sign_clear"])

    def test_an_empty_set_claims_nothing(self) -> None:
        value = py_journal.expectancy([])

        self.assertEqual(value["count"], 0)
        self.assertIsNone(value["average"])
        self.assertIsNone(value["low"])
        self.assertFalse(value["sign_clear"])


class DistributionTest(unittest.TestCase):
    """Ortalama ile onu açıklayan dağılım aynı kümeden gelmeli."""

    def test_the_distribution_reproduces_the_average(self) -> None:
        """Ekrandaki çarpım başlıktaki sayıyı **vermeli**.

        Özdeşlik: ortalama = artı payı × artı ortalaması
                           + eksi payı × eksi ortalaması
        """

        values = [4.0, 2.0, -1.0, -3.0, 0.5]

        value = py_journal.expectancy(
            [{"return_percent": item} for item in values]
        )

        win_share = value["wins"] / value["count"]
        loss_share = value["losses"] / value["count"]

        self.assertAlmostEqual(
            win_share * value["average_win"]
            + loss_share * value["average_loss"],
            value["average"],
            places=9,
        )

    def test_a_zero_return_is_its_own_share(self) -> None:
        """Sıfır getirilerin nasıl sayıldığı açık olmalı.

        Eskiden sıfırlar `value <= 0` ile **kaybettiren** tarafa
        yazılıyordu: ekranda "kaybettiren %40" yazıyor ama o
        tahminlerin hiçbiri kaybettirmemiş oluyordu. Artık üç
        pay var ve sıfırın ortalamaya katkısı sıfır olduğu için
        özdeşlik yine kesin.
        """

        values = [4.0, 0.0, 0.0, -2.0]

        value = py_journal.expectancy(
            [{"return_percent": item} for item in values]
        )

        self.assertEqual(value["wins"], 1)
        self.assertEqual(value["zeros"], 2)
        self.assertEqual(value["losses"], 1)

        # Sıfırlar kaybettiren ortalamasını kirletmiyor.
        self.assertAlmostEqual(value["average_loss"], -2.0)

        self.assertAlmostEqual(
            value["wins"] / value["count"] * value["average_win"]
            + value["losses"] / value["count"] * value["average_loss"],
            value["average"],
            places=9,
        )

        # Üç pay tam yüzdeyi dolduruyor.
        self.assertAlmostEqual(
            value["win_rate"] + value["loss_rate"] + value["zero_rate"],
            100.0,
            places=9,
        )

    def test_the_numbers_are_not_rounded_in_the_payload(self) -> None:
        """Hesapta yuvarlanmamış değerler kullanılmalı.

        Oran 2/3 ise yükün taşıdığı sayı 66,7 değil
        66,666… olmalı; yuvarlama yalnızca gösterimde yapılır.
        """

        value = py_journal.expectancy([
            {"return_percent": 1.0},
            {"return_percent": 2.0},
            {"return_percent": -1.0},
        ])

        self.assertNotAlmostEqual(value["win_rate"], 66.7, places=6)
        self.assertAlmostEqual(value["win_rate"], 200 / 3, places=9)

    def test_missing_return_data_is_not_counted_as_zero(self) -> None:
        """Eksik getiri sıfır sayılmaz; kapsam ayrıca görünür."""

        value = py_journal.expectancy([
            {"return_percent": 4.0},
            {"return_percent": None},
            {"return_percent": None},
        ])

        self.assertEqual(value["count"], 1)
        self.assertEqual(value["total"], 3)
        self.assertAlmostEqual(value["average"], 4.0)
        self.assertEqual(value["zeros"], 0)

    def test_the_hit_rate_and_the_positive_return_rate_differ(
        self,
    ) -> None:
        """İki ayrı ölçüdür; ekran ikisini karıştırmamalı.

        Çoğunluğu tutmayan bir tahmin: bir kayıt büyük kazanıyor,
        ikisi az kaybediyor. Durumu "tutmadı", getirisi artıda.
        """

        group = [
            entry(horizon="short", status="hit", outcome_price=110.0),
            entry(horizon="medium", status="miss", outcome_price=99.5),
            entry(horizon="long", status="miss", outcome_price=99.5),
        ]

        summary = py_journal.stats(group)

        self.assertEqual(summary["signals"]["hit_rate"], 0.0)
        self.assertEqual(summary["expectancy"]["win_rate"], 100.0)
        self.assertGreater(summary["expectancy"]["average"], 0)


class OutcomeMixTest(unittest.TestCase):
    """Açık, süresi dolmuş, eksik verili ve sıfır getirili kayıtlar."""

    def summary(self, entries):
        result = py_journal.stats(entries)

        if NODE:
            self.assertEqual(
                json.loads(json.dumps(result)),
                js({
                    "mode": "journal",
                    "operation": "stats",
                    "entries": entries,
                }),
            )

        return result

    def test_expired_predictions_sit_in_the_denominator(self) -> None:
        """Süresi dolan tahmin isabetsiz sayılır, dışarı atılmaz."""

        entries = [
            entry("AUSDT", status="hit", outcome_price=104.0, created=CREATED),
            entry(
                "BUSDT",
                status="expired",
                outcome_price=100.0,
                created=CREATED + 1000,
            ),
        ]

        signals = self.summary(entries)["signals"]

        self.assertEqual(signals["closed"], 2)
        self.assertEqual(signals["expired"], 1)
        self.assertEqual(signals["hit_rate"], 50.0)

    def test_the_donut_denominator_is_the_closed_set(self) -> None:
        """Halkanın dilimleri ile ortasındaki oran aynı paydayı almalı.

        Halkaya açık tahminler de bir dilim olarak giriyordu;
        merkezdeki yüzde ise yalnızca kapalıları sayıyordu. Gözle
        okunan oran merkezdeki sayıyı tutmuyordu.
        """

        entries = [
            entry("AUSDT", status="hit", outcome_price=104.0, created=CREATED),
            entry(
                "BUSDT",
                status="miss",
                outcome_price=97.0,
                created=CREATED + 1000,
            ),
            entry("CUSDT", status="open", created=CREATED + 2000),
        ]

        signals = self.summary(entries)["signals"]

        slices = (
            signals["hits"] + signals["misses"] + signals["expired"]
        )

        self.assertEqual(slices, signals["closed"])
        self.assertEqual(signals["open"], 1)
        self.assertEqual(signals["total"], slices + signals["open"])

    def test_an_open_record_keeps_its_prediction_open(self) -> None:
        """Grup, kayıtlarının tamamı kapanınca sonuçlanır."""

        group = [
            entry(horizon="short", status="hit", outcome_price=104.0),
            entry(horizon="medium", status="miss", outcome_price=97.0),
            entry(horizon="long", status="open"),
        ]

        signals = self.summary(group)["signals"]

        self.assertEqual(signals["total"], 1)
        self.assertEqual(signals["open"], 1)
        self.assertEqual(signals["closed"], 0)

    def test_a_zero_return_record_is_counted_and_visible(self) -> None:
        """Çıkışı tam girişin ortasına denk gelen kayıt kaybolmaz."""

        # Bölge 99–101, ortası 100; çıkış da 100 → getiri tam sıfır.
        group = [
            entry(horizon=name, status="expired", outcome_price=100.0)
            for name in ("short", "medium", "long")
        ]

        summary = self.summary(group)

        self.assertEqual(summary["expectancy"]["count"], 1)
        self.assertEqual(summary["expectancy"]["zeros"], 1)
        self.assertEqual(summary["expectancy"]["average"], 0.0)

    def test_records_without_an_exit_are_reported_as_uncovered(
        self,
    ) -> None:
        """Kapandığı hâlde çıkış fiyatı olmayan kayıt sıfır sayılmaz."""

        group = [
            entry(horizon=name, status="expired", outcome_price=0)
            for name in ("short", "medium", "long")
        ]

        value = self.summary(group)["expectancy"]

        self.assertEqual(value["count"], 0)
        self.assertEqual(value["total"], 1)
        self.assertIsNone(value["average"])

    def test_unproven_records_are_counted_separately(self) -> None:
        entries = [
            entry(
                "AUSDT",
                status="expired",
                outcome_price=100.0,
                outcome_unproven=True,
            ),
            entry(
                "BUSDT",
                status="hit",
                outcome_price=104.0,
                created=CREATED + 1000,
            ),
        ]

        summary = self.summary(entries)

        self.assertEqual(summary["unproven"], 1)

    def test_legacy_records_are_counted_separately(self) -> None:
        entries = [
            entry(
                "AUSDT",
                status="hit",
                outcome_price=104.0,
                rule_version=1,
            ),
        ]

        self.assertEqual(self.summary(entries)["legacy"], 1)


class LegacyRecheckTest(unittest.TestCase):
    """Eski kuralla kapanmış kayıtlar: sil değil, yeniden ölç.

    `resolve` düzeltilince o kuraldan önce kapanmış kayıtlar
    yanlış sonuç taşıyor olabilir. Kullanıcının defteri
    silinmez; yeterli mum geçmişi bulunabilirse kayıt yeniden
    ölçülür, bulunamazsa "doğrulanamadı" diye işaretlenir.
    """

    def setUp(self) -> None:
        import tempfile

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)

        self.store = py_journal.Journal(
            Path(folder.name) / "journal.json"
        )

    def seed(self, item) -> None:
        self.store._write([item])

    def test_a_legacy_hit_after_the_deadline_is_corrected(self) -> None:
        """Düzeltmenin asıl işi: yanlış "tuttu"yu geri almak."""

        stale = entry(
            status="hit",
            outcome_price=104.0,
            resolved_at=DEADLINE + 10 * CANDLE,
            rule_version=1,
        )

        self.seed(stale)

        # Vade içinde hiçbir şey olmuyor; temas vadeden sonra.
        def candles(symbol, interval, limit):
            return [
                candle(0, 101.0, 99.0),
                candle(120, 101.0, 99.0),
                candle(255, 110.0, 99.0),
            ]

        outcome = self.store.evaluate(
            candles, DEADLINE + 20 * CANDLE
        )

        self.assertEqual(outcome["rechecked"], 1)

        fixed = self.store.entries()[0]

        self.assertEqual(fixed["status"], py_journal.EXPIRED)
        self.assertEqual(fixed["rule_version"], py_journal.RULE_VERSION)
        self.assertFalse(fixed["outcome_unproven"])

    def test_a_legacy_record_without_history_is_flagged(self) -> None:
        """Yeterli geçmiş yoksa sonuç ölçülmüş gibi gösterilmez."""

        stale = entry(
            status="hit",
            outcome_price=104.0,
            resolved_at=DEADLINE,
            rule_version=1,
        )

        self.seed(stale)

        # Mum penceresi tahminin doğuşundan çok sonra başlıyor.
        def candles(symbol, interval, limit):
            return [candle(600, 101.0, 99.0)]

        self.store.evaluate(candles, DEADLINE + 20 * CANDLE)

        flagged = self.store.entries()[0]

        self.assertTrue(flagged["outcome_unproven"])
        self.assertEqual(
            flagged["outcome_reason"],
            py_journal.REASON_LEGACY_UNVERIFIED,
        )

        # Kayıt silinmedi ve sonucu korundu.
        self.assertEqual(flagged["status"], py_journal.HIT)

    def test_a_record_is_rechecked_at_most_once(self) -> None:
        """Tur sonsuza kadar aynı kaydı indirmemeli."""

        self.seed(
            entry(status="hit", outcome_price=104.0, rule_version=1)
        )

        calls = []

        def candles(symbol, interval, limit):
            calls.append(symbol)

            return [candle(0, 101.0, 99.0)]

        self.store.evaluate(candles, DEADLINE + 20 * CANDLE)
        self.store.evaluate(candles, DEADLINE + 40 * CANDLE)

        self.assertEqual(len(calls), 1)

    def test_a_network_failure_leaves_the_record_for_later(self) -> None:
        self.seed(
            entry(status="hit", outcome_price=104.0, rule_version=1)
        )

        def broken(symbol, interval, limit):
            raise OSError("ağ yok")

        self.store.evaluate(broken, DEADLINE + 20 * CANDLE)

        stale = self.store.entries()[0]

        self.assertEqual(stale.get("rule_version"), 1)

    def test_current_records_are_left_alone(self) -> None:
        """Yeni kuralla kapanmış kayıt yeniden indirilmez."""

        self.seed(
            entry(
                status="hit",
                outcome_price=104.0,
                rule_version=py_journal.RULE_VERSION,
            )
        )

        calls = []

        def candles(symbol, interval, limit):
            calls.append(symbol)

            return []

        outcome = self.store.evaluate(candles, DEADLINE + 20 * CANDLE)

        self.assertEqual(calls, [])
        self.assertEqual(outcome["rechecked"], 0)

    def test_new_records_carry_the_rule_version(self) -> None:
        """Bugün yazılan kayıt hangi kuralla ölçüldüğünü söylemeli."""

        written = py_journal.build_entries(
            {
                "symbol": "TESTUSDT",
                "base_asset": "TEST",
                "rules": {
                    "verdict": {"action": "ALIM İZLENEBİLİR"},
                    "score": 61,
                },
                "forecast": {
                    "horizons": {
                        "short": {
                            "title": "Kısa vade",
                            "interval": "15m",
                            "horizon_candles": 16,
                            "price": 100.0,
                            "confidence": 72,
                            "primary_direction": "up",
                            "primary_targets": [
                                {"price": 104.0, "probability": 68.0}
                            ],
                            "invalidation": {"price": 97.0},
                            "entry_zone": {"low": 99.0, "high": 101.0},
                        }
                    }
                },
            },
            CREATED,
        )

        self.assertEqual(len(written), 1)
        self.assertEqual(
            written[0]["rule_version"], py_journal.RULE_VERSION
        )
        self.assertEqual(written[0]["outcome_reason"], "")
        self.assertFalse(written[0]["outcome_unproven"])


class TimelineTest(unittest.TestCase):
    """Başlık, bloklar ve sayaçlar aynı listeyi saymalı."""

    def timeline(self, entries):
        result = py_journal.stats(entries)

        if NODE:
            self.assertEqual(
                json.loads(json.dumps(result)),
                js({
                    "mode": "journal",
                    "operation": "stats",
                    "entries": entries,
                }),
            )

        return result["timeline"]

    def trio(self, key, created, status, price=104.0):
        return [
            entry(
                key,
                horizon=name,
                status=status,
                created=created,
                outcome_price=price,
            )
            for name in ("short", "medium", "long")
        ]

    def test_groups_are_built_from_full_data(self) -> None:
        """Kırpılmış listeden eksik grup kurulmamalı.

        Şerit `recent` kuyruğundan grup kuruyordu. Bir grubun
        üçüncü kaydı kırpmanın dışında kalınca geri kalan ikisi
        "hepsi kapandı" sayılıyor ve **henüz açık** bir tahmin
        şeritte "tuttu" diye çiziliyordu.
        """

        entries = self.trio("AUSDT", CREATED, "hit")

        # Üçüncü kayıt hâlâ açık: tahmin sonuçlanmamış olmalı.
        entries[2]["status"] = "open"
        entries[2]["outcome_price"] = 0

        blocks = self.timeline(entries)

        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["status"], py_journal.OPEN)
        self.assertEqual(blocks[0]["records"], 3)
        self.assertEqual(blocks[0]["records_closed"], 2)

    def test_the_strip_is_chronological(self) -> None:
        """"Eskiden yeniye" diyorsa sıra gerçek olmalı.

        Önceki çözüm sonuçlananları ayırıp açıkları sona
        iliştiriyordu; açık kalmış **eski** bir tahmin, kendinden
        yeni onlarca tahminin sağına düşüyordu.
        """

        entries = (
            self.trio("AUSDT", CREATED, "open")
            + self.trio("BUSDT", CREATED + 1000, "hit")
            + self.trio("CUSDT", CREATED + 2000, "miss", price=97.0)
        )

        blocks = self.timeline(entries)

        self.assertEqual(
            [block["created_at"] for block in blocks],
            [CREATED, CREATED + 1000, CREATED + 2000],
        )

        self.assertEqual(
            [block["status"] for block in blocks],
            [py_journal.OPEN, py_journal.HIT, py_journal.MISS],
        )

    def test_the_counters_match_the_blocks(self) -> None:
        """Sayaçlar şeridin kendisinden çıkmalı."""

        entries = []

        for index in range(5):
            entries += self.trio(
                f"C{index}USDT",
                CREATED + index * 1000,
                "hit" if index % 2 else "miss",
                price=104.0 if index % 2 else 97.0,
            )

        blocks = self.timeline(entries)

        counts = {}

        for block in blocks:
            counts[block["status"]] = counts.get(block["status"], 0) + 1

        self.assertEqual(len(blocks), sum(counts.values()))
        self.assertEqual(counts[py_journal.HIT], 2)
        self.assertEqual(counts[py_journal.MISS], 3)

    def test_the_strip_is_capped_at_the_newest_predictions(self) -> None:
        """Kırpma **gruplardan sonra** yapılır."""

        entries = []

        for index in range(40):
            entries += self.trio(
                f"C{index}USDT",
                CREATED + index * 1000,
                "hit",
            )

        blocks = self.timeline(entries)

        from config import JOURNAL_TIMELINE

        self.assertEqual(len(blocks), JOURNAL_TIMELINE)

        # En yeniler tutulur ve sıra yine kronolojiktir.
        self.assertEqual(
            blocks[-1]["created_at"], CREATED + 39 * 1000
        )
        self.assertEqual(
            blocks,
            sorted(blocks, key=lambda block: block["created_at"]),
        )

    def test_every_block_can_open_a_record(self) -> None:
        """Bloğa dokununca açılacak kaydın kimliği taşınmalı."""

        blocks = self.timeline(self.trio("AUSDT", CREATED, "hit"))

        self.assertTrue(blocks[0]["ids"])
        self.assertTrue(all(blocks[0]["ids"]))


class SubsetTest(unittest.TestCase):
    """Süzgeç, ölçümün tamamını aynı alt kümeye taşımalı."""

    def entries(self):
        return [
            # Kural onaylı, kısa vade, tuttu.
            entry(
                "AUSDT",
                horizon="short",
                status="hit",
                outcome_price=104.0,
                created=CREATED,
            ),
            # Kural onaylı değil, uzun vade, tutmadı.
            entry(
                "BUSDT",
                horizon="long",
                status="miss",
                outcome_price=97.0,
                created=CREATED + 1000,
                rule_action="BEKLE",
            ),
        ]

    def test_filtering_by_horizon_changes_every_number(self) -> None:
        entries = self.entries()

        short = [item for item in entries if item["horizon"] == "short"]

        whole = py_journal.stats(entries)
        part = py_journal.stats(short)

        self.assertEqual(whole["signals"]["closed"], 2)
        self.assertEqual(part["signals"]["closed"], 1)

        # Kart, halka ve şerit aynı alt kümeden çıkıyor.
        self.assertEqual(part["signals"]["hit_rate"], 100.0)
        self.assertEqual(len(part["timeline"]), 1)
        self.assertEqual(part["expectancy"]["count"], 1)

    def test_filtering_by_scope_keeps_only_flagged_signals(self) -> None:
        entries = self.entries()

        flagged = [
            item for item in entries if py_journal.is_signal(item)
        ]

        self.assertEqual(len(flagged), 1)

        part = py_journal.stats(flagged)

        self.assertEqual(part["signals"]["closed"], 1)
        self.assertEqual(part["signals"]["flagged"], 1)

    def test_a_single_horizon_is_one_record_per_prediction(self) -> None:
        """Tek vadeye süzülünce oran o vadenin hedef başarısıdır.

        Çoğunluk kuralı ancak birden çok kayıt varken devreye
        girer; tek vadede grup tek kayıttan oluşur.
        """

        short = [
            entry(
                f"C{index}USDT",
                horizon="short",
                status="hit" if index else "miss",
                outcome_price=104.0 if index else 97.0,
                created=CREATED + index * 1000,
            )
            for index in range(2)
        ]

        summary = py_journal.stats(short)

        for signal in summary["timeline"]:
            self.assertEqual(signal["records"], 1)

        self.assertEqual(summary["signals"]["hit_rate"], 50.0)
        self.assertEqual(summary["horizons"]["short"]["hit_rate"], 50.0)

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_measure_the_same_subset(self) -> None:
        short = [
            item for item in self.entries() if item["horizon"] == "short"
        ]

        self.assertEqual(
            json.loads(json.dumps(py_journal.stats(short))),
            js({
                "mode": "journal",
                "operation": "stats",
                "entries": short,
            }),
        )


if __name__ == "__main__":
    unittest.main()
