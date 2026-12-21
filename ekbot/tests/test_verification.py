"""Doğrulanmamış sonuçlar doğrulanmış ölçüme karışmamalı.

Defter üç ayrı durum tanır ve üçü **ayrı** ölçülür:

  * doğrulanmış  — güncel ölçüm kuralıyla, yeterli mumla ölçüldü.
  * bekliyor     — eski ölçüm kuralıyla kapanmış; yeterli mum
                   geçmişi bulundukça yeniden ölçülecek.
  * doğrulanamadı — sonucu eldeki mum verisiyle kanıtlanamıyor.

Bu ayrım olmadan ekran, ölçemediği bir sonucu ölçmüş gibi
gösteriyordu: "oranlara giriyor ama doğrulanamadı diye işaretli"
yazan bir kart, kendi kendini çürütüyordu.

Bir kaydı doğrulanamadığı için **atmak** da, başarısız saymak
da, sıfır getirili saymak da, açık kayda çevirmek de aynı
hatanın ayrı hâlleridir. Kayıt durur; yalnızca doğrulanmış
oranın paydasına girmez.

Karar veren kodun iki kopyası var; her davranış ikisinde birden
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
CREATED = 1_700_000_000_000


def js_stats(entries: list[dict]) -> dict:
    """JavaScript motorunun aynı defter için verdiği özet."""

    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps(
            {
                "mode": "journal",
                "operation": "stats",
                "entries": entries,
            }
        ),
        capture_output=True,
        text=True,
        check=True,
    )

    return json.loads(result.stdout)


def record(
    *,
    horizon: str = "short",
    at: int = CREATED,
    status: str = "hit",
    symbol: str = "TESTUSDT",
    rule_version: int | None = None,
    unproven: bool = False,
) -> dict:
    """Kapanmış bir kayıt; doğrulama durumu ayarlanabilir."""

    version = (
        py_journal.RULE_VERSION if rule_version is None else rule_version
    )

    return {
        "id": f"{symbol}:{horizon}:{at}",
        "symbol": symbol,
        "base_asset": symbol.replace("USDT", ""),
        "horizon": horizon,
        "horizon_title": horizon,
        "interval": "15m",
        "direction": "up",
        "price": 100.0,
        "target": 104.0,
        "target_zone_low": 103.5,
        "target_zone_high": 104.5,
        "entry_low": 99.0,
        "entry_high": 101.0,
        "invalidation": 97.0,
        "probability": 70.0,
        "confidence": 75,
        "rule_action": "ALIM İZLENEBİLİR",
        "rule_score": 60,
        "created_at": at,
        "deadline": at + 16 * 15 * MINUTE,
        "status": status,
        "resolved_at": at + 60 * MINUTE,
        "outcome_price": 104.0 if status == "hit" else 97.0,
        "outcome_unproven": unproven,
        "rule_version": version,
        "entered": True,
    }


def group(at: int, **kwargs) -> list[dict]:
    """Tek bir tahmin: aynı anda üretilen üç kayıt."""

    return [
        record(horizon=key, at=at, **kwargs)
        for key in ("short", "medium", "long")
    ]


class RecordVerificationTest(unittest.TestCase):
    """Tek kaydın durumu."""

    def test_a_current_record_is_verified(self) -> None:
        self.assertEqual(
            py_journal.verification_of(record()), py_journal.VERIFIED
        )

    def test_an_old_rule_record_is_pending(self) -> None:
        self.assertEqual(
            py_journal.verification_of(record(rule_version=1)),
            py_journal.LEGACY,
        )

    def test_a_record_without_a_version_is_pending(self) -> None:
        """Sürümü yazmayan kayıt eski kuralla kapanmıştır.

        Alan kayıt biçimine sonradan eklendi; yokluğu "güncel"
        anlamına gelemez."""

        entry = record()
        del entry["rule_version"]

        self.assertEqual(
            py_journal.verification_of(entry), py_journal.LEGACY
        )

    def test_an_unproven_record_outranks_a_legacy_one(self) -> None:
        """İki durum birdense kötü olan yazılır."""

        self.assertEqual(
            py_journal.verification_of(
                record(rule_version=1, unproven=True)
            ),
            py_journal.UNPROVEN,
        )


class MixedGroupTest(unittest.TestCase):
    """Karma grup sessizce küçültülmez."""

    def mixed(self) -> list[dict]:
        """Üç vadenin biri doğrulanamıyor, ikisi tuttu."""

        entries = group(CREATED)
        entries[2] = record(
            horizon="long", at=CREATED, status="hit", unproven=True
        )

        return entries

    def test_the_group_is_not_verified(self) -> None:
        signals = py_journal.group_signals(self.mixed())

        self.assertEqual(len(signals), 1)
        self.assertEqual(
            signals[0]["verification"], py_journal.UNPROVEN
        )

    def test_it_does_not_become_a_verified_hit(self) -> None:
        """Doğrulanamayan vadeyi atıp kalandan başarı üretilmez.

        Kalan iki kayıt "tuttu" diyor; grup yine de doğrulanmış
        isabete girmiyor."""

        summary = py_journal.stats(self.mixed())

        self.assertEqual(summary["signals"]["closed"], 0)
        self.assertEqual(summary["signals"]["hits"], 0)
        self.assertIsNone(summary["signals"]["hit_rate"])

    def test_the_group_is_not_open_either(self) -> None:
        """Doğrulanamayan tahmin açık kayda çevrilmez."""

        summary = py_journal.stats(self.mixed())

        self.assertEqual(summary["signals"]["open"], 0)
        self.assertEqual(summary["signals"]["unproven_signals"], 1)

    def test_the_records_are_not_deleted(self) -> None:
        """Veri değerlidir: kayıt durur, sayımda görünür."""

        summary = py_journal.stats(self.mixed())

        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["resolved_all"], 3)

    def test_both_engines_agree(self) -> None:
        if not NODE:
            self.skipTest("node yok")

        entries = self.mixed()

        mine = py_journal.stats(entries)["signals"]
        theirs = js_stats(entries)["signals"]

        for key in (
            "closed",
            "open",
            "hits",
            "hit_rate",
            "pending",
            "unproven_signals",
            "resolved_all",
        ):
            self.assertEqual(mine[key], theirs[key], key)


class VerifiedOnlyTest(unittest.TestCase):
    """Ana oran ve getiri yalnızca doğrulanmıştan çıkar."""

    def mixture(self) -> list[dict]:
        """Bir doğrulanmış, bir eski kurallı, bir doğrulanamayan."""

        return (
            group(CREATED, status="hit")
            + group(CREATED + MINUTE, status="miss", rule_version=1)
            + group(CREATED + 2 * MINUTE, status="miss", unproven=True)
        )

    def test_only_the_verified_prediction_is_counted(self) -> None:
        summary = py_journal.stats(self.mixture())["signals"]

        self.assertEqual(summary["closed"], 1)
        self.assertEqual(summary["hits"], 1)
        self.assertEqual(summary["hit_rate"], 100.0)

    def test_the_others_are_counted_in_their_own_buckets(self) -> None:
        summary = py_journal.stats(self.mixture())["signals"]

        self.assertEqual(summary["pending"], 1)
        self.assertEqual(summary["unproven_signals"], 1)

    def test_every_prediction_is_accounted_for(self) -> None:
        """Toplam sayım üç kovayla açıklanabilmeli."""

        summary = py_journal.stats(self.mixture())["signals"]

        self.assertEqual(
            summary["resolved_all"],
            summary["closed"]
            + summary["pending"]
            + summary["unproven_signals"],
        )

        self.assertEqual(
            summary["total"], summary["resolved_all"] + summary["open"]
        )

    def test_the_unverified_are_not_counted_as_misses(self) -> None:
        """İkisi de "tutmadı" ama doğrulanmış tutmadı sayılmaz."""

        summary = py_journal.stats(self.mixture())["signals"]

        self.assertEqual(summary["misses"], 0)

    def test_expectancy_uses_the_same_verified_set(self) -> None:
        """Getiri ile oran aynı kümeden okunmalı."""

        stats = py_journal.stats(self.mixture())

        self.assertEqual(stats["expectancy"]["total"], 1)

    def test_calibration_uses_the_verified_set(self) -> None:
        """Kalibrasyon da doğrulanmış kayıtları sayar."""

        stats = py_journal.stats(self.mixture())

        counted = sum(
            bucket["closed"] for bucket in stats["buckets"].values()
        )

        self.assertEqual(counted, 3)

    def test_both_engines_agree(self) -> None:
        if not NODE:
            self.skipTest("node yok")

        entries = self.mixture()

        mine = py_journal.stats(entries)
        theirs = js_stats(entries)

        self.assertEqual(
            mine["signals"]["hit_rate"], theirs["signals"]["hit_rate"]
        )
        self.assertEqual(
            mine["signals"]["pending"], theirs["signals"]["pending"]
        )
        self.assertEqual(
            mine["signals"]["unproven_signals"],
            theirs["signals"]["unproven_signals"],
        )
        self.assertEqual(mine["legacy"], theirs["legacy"])
        self.assertEqual(mine["unproven"], theirs["unproven"])


class NoVerifiedSampleTest(unittest.TestCase):
    """Doğrulanmış örnek yoksa oran **yazılmaz**."""

    def test_the_rate_is_none_not_zero(self) -> None:
        entries = group(CREATED, status="hit", rule_version=1)

        summary = py_journal.stats(entries)["signals"]

        self.assertIsNone(summary["hit_rate"])
        self.assertEqual(summary["closed"], 0)
        self.assertEqual(summary["pending"], 1)

    def test_the_screen_says_so(self) -> None:
        """Ekran "henüz doğrulanmış sonuç yok" demeli."""

        app = (
            Path(__file__).resolve().parents[1] / "web" / "app.js"
        ).read_text(encoding="utf-8")

        self.assertIn("Henüz doğrulanmış sonuç", app)


if __name__ == "__main__":
    unittest.main()
