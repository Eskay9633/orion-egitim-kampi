"""Güven kalibrasyonu ve coin karnesi.

İsabet oranı "kaçı tuttu" der. Kalibrasyon başka bir şey sorar:
**bot %76 dediğinde gerçekten 100'de 76'sı mı tutuyor?** Her
tahmine %90 yazıp %60 tutturan bir bot iyi bir isabet oranı
gösterebilir, ama ağzından çıkan sayı yalandır — ve kullanıcı
pozisyon büyüklüğünü o sayıya göre seçer.

Buradaki kritik ayrıntı aralığın neye göre hesaplandığıdır: aynı
anda üretilen üç kayıt bağımsız değildir; aralığı kayıt sayısına
göre hesaplamak onu olduğundan dar gösterir ve bot kendini
gerçekte olduğundan iyi tanır.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals import journal

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
CREATED = 1_700_000_000_000


def run(payload: dict) -> dict:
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


def closed(
    *,
    symbol: str = "TESTUSDT",
    horizon: str = "short",
    at: int = CREATED,
    probability: float = 70.0,
    status: str = "hit",
    entered: bool = True,
    held_minutes: int = 60,
) -> dict:
    """Kapanmış bir defter kaydı."""

    return {
        "id": f"{symbol}:{horizon}:{at}",
        "symbol": symbol,
        "base_asset": symbol.replace("USDT", ""),
        "horizon": horizon,
        "horizon_title": "Kısa vade",
        "interval": "15m",
        "direction": "up",
        "price": 100.0,
        "target": 104.0,
        "target_zone_low": 103.0,
        "target_zone_high": 105.0,
        "entry_low": 99.5,
        "entry_high": 100.5,
        "probability": probability,
        "confidence": 75,
        "invalidation": 97.0,
        "rule_action": "ALIM İZLENEBİLİR",
        "rule_score": 60,
        "created_at": at,
        "deadline": at + 16 * 15 * MINUTE,
        "status": status,
        "resolved_at": at + held_minutes * MINUTE,
        "outcome_price": 104.0 if status == "hit" else 97.0,
        "entered": entered,
        "notified_at": 0,
        "checked_at": at,
        # Kayıt güncel ölçüm kuralıyla kapanmış sayılır;
        # doğrulanmış kümeye girmesi için sürümü yazılı olmalı.
        "rule_version": journal.RULE_VERSION,
    }


def group(at: int, probability: float, statuses: list[str]) -> list[dict]:
    """Tek bir tahmin: aynı anda üretilen üç kayıt."""

    return [
        closed(
            at=at,
            horizon=name,
            probability=probability,
            status=status,
        )
        for name, status in zip(
            ("short", "medium", "long"),
            statuses,
        )
    ]


class CalibrationTest(unittest.TestCase):
    def test_interval_counts_predictions_not_records(self):
        """Aralık kayıt sayısına göre hesaplanmaz.

        Tek bir tahmin üç kayıt üretir. Üçünü bağımsız saymak
        aralığı daraltır ve bot kendini olduğundan iyi tanır.
        """

        entries = group(CREATED, 70.0, ["hit", "hit", "hit"])

        summary = journal.stats(entries)
        bucket = summary["buckets"]["65-80"]

        self.assertEqual(bucket["closed"], 3)
        self.assertEqual(bucket["groups"], 1)

        # Tek tahminden çıkan aralık, üç kayıttan çıkanla aynı
        # olamaz: bir gözlem üç gözlem kadar bilgi taşımaz.
        one = journal.wilson_interval(1, 1)
        three = journal.wilson_interval(3, 3)

        self.assertEqual((bucket["low"], bucket["high"]), one)
        self.assertNotEqual(one, three)
        self.assertLess(bucket["low"], three[0])

    def test_wide_interval_is_reported_as_undetermined(self):
        """Aralık botun dediğini kapsıyorsa sapma ölçülmemiştir."""

        entries = group(CREATED, 70.0, ["hit", "hit", "miss"])

        bucket = journal.stats(entries)["buckets"]["65-80"]

        self.assertLessEqual(bucket["low"], bucket["predicted"])
        self.assertGreaterEqual(bucket["high"], bucket["predicted"])
        self.assertEqual(bucket["verdict"], "belirsiz")

    def test_overclaiming_is_named_once_it_is_measured(self):
        """Yeterli tahmin biriktiğinde sapma adlandırılır."""

        entries = []

        # Bot her seferinde %90 diyor, onda biri tutuyor.
        for index in range(10):
            entries.extend(
                group(
                    CREATED + index * 3600_000,
                    90.0,
                    ["hit" if index == 0 else "miss"] * 3,
                )
            )

        bucket = journal.stats(entries)["buckets"]["80-95"]

        self.assertEqual(bucket["groups"], 10)
        self.assertLess(bucket["high"], bucket["predicted"])
        self.assertEqual(bucket["verdict"], "iddialı")

    def test_underclaiming_is_named_too(self):
        entries = []

        # Bot %55 diyor, hepsi tutuyor.
        for index in range(10):
            entries.extend(
                group(CREATED + index * 3600_000, 55.0, ["hit"] * 3)
            )

        bucket = journal.stats(entries)["buckets"]["50-65"]

        self.assertGreater(bucket["low"], bucket["predicted"])
        self.assertEqual(bucket["verdict"], "mütevazı")

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_calibrate_alike(self):
        entries = []

        for index in range(6):
            entries.extend(
                group(
                    CREATED + index * 3600_000,
                    55.0 + index * 7,
                    ["hit", "miss", "hit" if index % 2 else "miss"],
                )
            )

        mine = journal.stats(entries)["buckets"]

        theirs = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })["buckets"]

        self.assertEqual(sorted(mine), sorted(theirs))

        for key in mine:
            with self.subTest(bucket=key):
                for field in (
                    "closed",
                    "hits",
                    "groups",
                    "low",
                    "high",
                    "verdict",
                ):
                    self.assertEqual(
                        mine[key][field],
                        theirs[key][field],
                        f"{key}.{field} ayrıştı",
                    )


class SymbolRecordTest(unittest.TestCase):
    def entries(self):
        return (
            group(CREATED, 70.0, ["hit", "hit", "miss"])
            + group(CREATED + 3600_000, 70.0, ["miss", "miss", "hit"])
            + group(CREATED + 7200_000, 70.0, ["hit", "hit", "hit"])
            # Başka bir coin: karneye karışmamalı.
            + [
                closed(symbol="OTHERUSDT", at=CREATED, status="miss")
            ]
        )

    def test_record_counts_predictions_of_one_coin(self):
        record = journal.symbol_record(self.entries(), "TESTUSDT")

        self.assertEqual(record["closed"], 3)
        self.assertEqual(record["hits"], 2)
        self.assertEqual(record["misses"], 1)
        self.assertAlmostEqual(record["hit_rate"], 200 / 3, places=3)

    def test_other_coins_are_not_counted(self):
        record = journal.symbol_record(self.entries(), "OTHERUSDT")

        self.assertEqual(record["closed"], 1)
        self.assertEqual(record["hits"], 0)

    def test_last_three_are_oldest_first(self):
        entries = []

        for index, status in enumerate(
            ["hit", "miss", "hit", "hit", "miss"]
        ):
            entries.extend(
                group(CREATED + index * 3600_000, 70.0, [status] * 3)
            )

        record = journal.symbol_record(entries, "TESTUSDT")

        self.assertEqual(record["last"], ["hit", "hit", "miss"])

    def test_average_hold_is_measured_not_promised(self):
        """Ortalama süre vadeden değil gerçekleşenden gelir."""

        entries = [
            closed(at=CREATED, held_minutes=30),
            closed(
                at=CREATED + 3600_000,
                horizon="medium",
                held_minutes=90,
            ),
        ]

        record = journal.symbol_record(entries, "TESTUSDT")

        self.assertEqual(record["average_hold_ms"], 60 * MINUTE)

    def test_unknown_coin_is_empty_not_broken(self):
        record = journal.symbol_record(self.entries(), "YOKUSDT")

        self.assertEqual(record["closed"], 0)
        self.assertIsNone(record["hit_rate"])
        self.assertEqual(record["last"], [])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_agree(self):
        entries = self.entries()

        mine = journal.symbol_record(entries, "TESTUSDT")

        theirs = run({
            "mode": "journal",
            "operation": "symbol_record",
            "entries": entries,
            "symbol": "TESTUSDT",
        })

        self.assertEqual(mine, theirs)


if __name__ == "__main__":
    unittest.main()
