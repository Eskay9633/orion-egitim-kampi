"""Giriş bölgesine gerçekten girilebildi mi?

Karne "sonuçlanan tahminlerin hiçbirinde fiyat giriş bölgesine
uğramadı" diyordu. Oysa giriş bölgesi fiyatın **etrafına**
kurulur: sinyalin doğduğu anda fiyat zaten bölgenin içindedir,
yani o işleme o an girilebilirdi.

Hatanın kaynağı ölçümdeydi. `resolve` yalnızca kaydın
oluşturulmasından **sonraki** mumlara bakar ve sonucu veren mumun
kendi dokunuşunu saymaz (sıra bilinemez). Hızlı kapanan bir kayıtta
— ilk mum ya hedefe ya sınıra değer — arada bölgeye değen mum
kalmaz ve kayıt "girilemedi" diye yazılırdı.

Bu testler iki şeyi bağlar: bölgenin fiyatı içine aldığı
(düzeltmenin dayandığı varsayım) ve ölçümün bunu saydığı.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import market.binance as binance
import market.exchanges as exchanges
from signals import journal, service
from tests.synthetic import (
    fake_exchange_price,
    fake_futures_request_json,
    fake_request_json,
)

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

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
    }


def record(**overrides) -> dict:
    """Gerçekçi kayıt: bölge fiyatı içine alır."""

    base = {
        "id": "TESTUSDT:short:1",
        "symbol": "TESTUSDT",
        "horizon": "short",
        "interval": "15m",
        "direction": "up",
        "price": 100.0,
        "target": 104.0,
        "invalidation": 97.0,
        "entry_low": 99.4,
        "entry_high": 100.3,
        "created_at": CREATED,
        "deadline": CREATED + 240 * MINUTE,
        "status": "open",
        # Kayıt güncel ölçüm kuralıyla kapanmış sayılır;
        # doğrulanmış kümeye girmesi için sürümü yazılı olmalı.
        "rule_version": journal.RULE_VERSION,
    }

    base.update(overrides)

    return base


class ZoneContainsPriceTest(unittest.TestCase):
    """Düzeltmenin dayandığı varsayım.

    Ölçüm "fiyat doğduğu anda bölgedeydi" diyorsa, bölgeyi kuran
    kod da bunu garanti etmeli. Biri değişip diğeri kalırsa karne
    sessizce yalan söyler.
    """

    def setUp(self):
        binance.request_json = fake_request_json
        binance.futures_request_json = fake_futures_request_json
        exchanges.fetch_price = fake_exchange_price
        binance._exchange_cache["expires_at"] = 0.0
        service._detail_cache._data.clear()

    def test_every_zone_contains_its_own_price(self):
        checked = 0

        for symbol in ("SOLUSDT", "BTCUSDT", "ETHUSDT", "PEPEUSDT"):
            detail = service.build_coin_detail(symbol, "15m")

            for key, horizon in detail["forecast"]["horizons"].items():
                if horizon.get("error"):
                    continue

                zone = horizon["entry_zone"]
                price = horizon["price"]

                checked += 1

                self.assertLessEqual(
                    zone["low"],
                    price,
                    f"{symbol}/{key}: bölge fiyatın üstünde kaldı",
                )
                self.assertGreaterEqual(
                    zone["high"],
                    price,
                    f"{symbol}/{key}: bölge fiyatın altında kaldı",
                )

        self.assertGreater(checked, 8, "yeterli bölge denetlenmedi")


class FastRecordIsEnterableTest(unittest.TestCase):
    def test_hit_on_the_first_candle_is_still_enterable(self):
        """Hızlı kapanan kayıt "girilemedi" sayılamaz.

        Kaydın kendi fiyatı bölgenin içinde; sinyal doğduğu anda o
        işleme girilebilirdi.
        """

        result = journal.resolve(
            record(),
            [candle(15, 104.5, 100.2)],
            CREATED + 30 * MINUTE,
        )

        self.assertEqual(result["status"], journal.HIT)
        self.assertTrue(result["entered"])

    def test_miss_on_the_first_candle_is_still_enterable(self):
        result = journal.resolve(
            record(),
            [candle(15, 100.2, 96.5)],
            CREATED + 30 * MINUTE,
        )

        self.assertEqual(result["status"], journal.MISS)
        self.assertTrue(result["entered"])

    def test_a_zone_away_from_the_price_is_not_enterable(self):
        """Düzeltme her kaydı "girildi" yapmaz.

        Bölge fiyatı içine almıyorsa (bozuk ya da elle yazılmış
        kayıt) ve hiçbir mum oraya uğramadıysa cevap yine hayır.
        """

        result = journal.resolve(
            record(entry_low=101.0, entry_high=102.0),
            [candle(15, 104.5, 103.0)],
            CREATED + 30 * MINUTE,
        )

        self.assertEqual(result["status"], journal.HIT)
        self.assertFalse(result["entered"])

    def test_record_without_a_zone_is_never_entered(self):
        result = journal.resolve(
            record(entry_low=0, entry_high=0),
            [candle(15, 104.5, 99.0)],
            CREATED + 30 * MINUTE,
        )

        self.assertFalse(result["entered"])

    def test_entered_rate_stops_reading_zero(self):
        """Karnenin şikâyet edilen hâli geri gelmemeli."""

        entries = []

        for index in range(4):
            entries.append(
                record(
                    id=f"TESTUSDT:short:{index}",
                    created_at=CREATED + index * 3600_000,
                    status="hit",
                    resolved_at=CREATED + index * 3600_000 + 30 * MINUTE,
                    outcome_price=104.0,
                    entered=journal.price_in_zone(record()),
                    rule_action="ALIM İZLENEBİLİR",
                )
            )

        summary = journal.stats(entries)["signals"]

        self.assertEqual(summary["entered"], 4)
        self.assertIsNotNone(summary["entered_rate"])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_agree(self):
        cases = [
            (record(), [candle(15, 104.5, 100.2)]),
            (record(), [candle(15, 100.2, 96.5)]),
            (record(entry_low=101.0, entry_high=102.0), [candle(15, 104.5, 103.0)]),
            (record(entry_low=0, entry_high=0), [candle(15, 104.5, 99.0)]),
            (record(), [candle(15, 100.1, 99.8), candle(30, 104.5, 101.0)]),
        ]

        for index, (entry, candles) in enumerate(cases):
            with self.subTest(case=index):
                mine = journal.resolve(
                    entry,
                    candles,
                    CREATED + 60 * MINUTE,
                )

                result = subprocess.run(
                    [NODE, str(RUNNER)],
                    input=json.dumps({
                        "mode": "journal",
                        "operation": "resolve",
                        "entry": entry,
                        "candles": candles,
                        "now": CREATED + 60 * MINUTE,
                    }),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )

                if result.returncode != 0:
                    raise AssertionError(result.stderr[:1500])

                theirs = json.loads(result.stdout)

                self.assertEqual(mine["status"], theirs["status"])
                self.assertEqual(mine["entered"], theirs["entered"])


class OldRecordsHealThemselvesTest(unittest.TestCase):
    """Düzeltmeden önce kapanmış kayıtlar da doğrulanmalı.

    `evaluate` yalnızca **açık** kayıtlara bakar; bir kayıt
    kapandıktan sonra bayrağı bir daha güncellenmez. Düzeltme
    yalnızca yeni kayıtlara uygulansaydı, ekranda duran eski
    tahmin sonsuza kadar "girilemedi" derdi — kullanıcı da
    düzeltmenin işe yaramadığını sanırdı.

    Cevap okuma anında hesaplanır: iki bilgi de kaydın kendi
    alanlarında yazılı, tahmin değil aritmetik.
    """

    def closed(self, **overrides) -> dict:
        base = record(
            status="hit",
            resolved_at=CREATED + 30 * MINUTE,
            outcome_price=104.0,
            rule_action="ALIM İZLENEBİLİR",
            # Eski sürümün deftere yazdığı hâli.
            entered=False,
        )

        base.update(overrides)

        return base

    def test_a_record_frozen_as_not_entered_is_read_correctly(self):
        entry = self.closed()

        self.assertFalse(entry["entered"], "kayıt eski hâliyle duruyor")
        self.assertTrue(journal.was_enterable(entry))

    def test_the_scoreboard_stops_saying_never(self):
        """Karnedeki "hiçbirine girilemedi" cümlesi kalkmalı."""

        entries = [
            self.closed(id=f"TESTUSDT:{name}:1", horizon=name)
            for name in ("short", "medium", "long")
        ]

        summary = journal.stats(entries)["signals"]

        self.assertEqual(summary["closed"], 1)
        self.assertEqual(summary["entered"], 1)
        self.assertEqual(summary["entered_hits"], 1)

    def test_a_genuinely_unreachable_record_stays_unreachable(self):
        """Kendi kendini onarmak, her kaydı onaylamak değildir."""

        entries = [
            self.closed(
                id=f"TESTUSDT:{name}:1",
                horizon=name,
                entry_low=120.0,
                entry_high=121.0,
            )
            for name in ("short", "medium", "long")
        ]

        summary = journal.stats(entries)["signals"]

        self.assertEqual(summary["closed"], 1)
        self.assertEqual(summary["entered"], 0)

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_heal_alike(self):
        for reachable in (True, False):
            with self.subTest(reachable=reachable):
                zone = (
                    {}
                    if reachable
                    else {"entry_low": 120.0, "entry_high": 121.0}
                )

                entries = [
                    self.closed(
                        id=f"TESTUSDT:{name}:1",
                        horizon=name,
                        **zone,
                    )
                    for name in ("short", "medium", "long")
                ]

                mine = journal.stats(entries)["signals"]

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

                theirs = json.loads(result.stdout)["signals"]

                self.assertEqual(mine["entered"], theirs["entered"])
                self.assertEqual(
                    mine["entered_hits"],
                    theirs["entered_hits"],
                )


if __name__ == "__main__":
    unittest.main()
