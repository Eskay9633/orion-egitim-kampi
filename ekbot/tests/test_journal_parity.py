"""Sinyal defteri: iki motor aynı sonucu vermeli.

`signals/journal.py` ile `web/engine/journal.js` aynı defteri
tutar. Bu testler ikisini aynı girdiyle çalıştırıp sonuçları
karşılaştırır; biri değişip diğeri unutulursa test kırılır.

Ayrıca yalnızca sunucuda bulunan dosya deposu (kayıt tekrarı,
ölçüm turu, temizleme) burada sınanır.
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

from signals import journal as py_journal

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
CREATED = 1_700_000_000_000
DEADLINE = CREATED + 16 * 15 * MINUTE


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


def entry(direction: str = "up", **overrides) -> dict:
    base = {
        "id": "TESTUSDT:short:1",
        "symbol": "TESTUSDT",
        "base_asset": "TEST",
        "horizon": "short",
        "horizon_title": "Kısa vade",
        "interval": "15m",
        "direction": direction,
        "price": 100.0,
        "target": 104.0 if direction == "up" else 96.0,
        "target_zone_low": 103.5 if direction == "up" else 95.5,
        "target_zone_high": 104.5 if direction == "up" else 96.5,
        "invalidation": 97.0 if direction == "up" else 103.0,
        "probability": 70.0,
        "confidence": 75,
        "rule_action": "watch",
        "rule_score": 60,
        "created_at": CREATED,
        "deadline": DEADLINE,
        "status": "open",
        "resolved_at": 0,
        "outcome_price": 0,
        # Kayıt güncel ölçüm kuralıyla kapanmış sayılır;
        # doğrulanmış kümeye girmesi için sürümü yazılı olmalı.
        "rule_version": py_journal.RULE_VERSION,
    }

    base.update(overrides)

    return base


def candle(offset_minutes: int, high: float, low: float) -> dict:
    open_time = CREATED + offset_minutes * MINUTE

    return {
        "open_time": open_time,
        "close_time": open_time + 15 * MINUTE - 1,
        "open": 100.0,
        "high": high,
        "low": low,
        "close": (high + low) / 2,
        "volume": 10.0,
    }


def detail() -> dict:
    """İki motorun da deftere yazacağı örnek analiz sonucu."""

    def horizon(key: str, title: str, interval: str, candles: int):
        return {
            "key": key,
            "title": title,
            "interval": interval,
            "horizon_candles": candles,
            "price": 100.0,
            "confidence": 72,
            "primary_direction": "up",
            "primary_targets": [
                {
                    "price": 104.0,
                    "zone_low": 103.5,
                    "zone_high": 104.5,
                    "probability": 68.0,
                },
                {
                    "price": 108.0,
                    "zone_low": 107.5,
                    "zone_high": 108.5,
                    "probability": 41.0,
                },
            ],
            "invalidation": {"price": 97.0},
        }

    return {
        "symbol": "TESTUSDT",
        "base_asset": "TEST",
        "rules": {"verdict": {"action": "watch"}, "score": 61},
        "forecast": {
            "horizons": {
                "short": horizon("short", "Kısa vade", "15m", 16),
                "medium": horizon("medium", "Orta vade", "4h", 12),
                "long": horizon("long", "Uzun vade", "1d", 10),
            }
        },
    }


@unittest.skipUnless(NODE, "node bulunamadı")
class ResolveParityTest(unittest.TestCase):
    """Sonucun okunması iki motorda aynı olmalı."""

    def check(self, entry_data, candles, now=CREATED + 60 * MINUTE):
        js = run({
            "mode": "journal",
            "operation": "resolve",
            "entry": entry_data,
            "candles": candles,
            "now": now,
        })

        py = py_journal.resolve(entry_data, candles, now)

        self.assertEqual(py, js)

        return py

    def test_target_hit(self) -> None:
        outcome = self.check(entry(), [candle(15, 104.5, 99.0)])

        self.assertEqual(outcome["status"], "hit")

    def test_invalidation_first(self) -> None:
        outcome = self.check(entry(), [candle(15, 101.0, 96.5)])

        self.assertEqual(outcome["status"], "miss")

    def test_same_candle_counts_as_miss(self) -> None:
        outcome = self.check(entry(), [candle(15, 105.0, 96.0)])

        self.assertEqual(outcome["status"], "miss")

    def test_downward_signal(self) -> None:
        outcome = self.check(
            entry("down"),
            [candle(15, 101.0, 95.5)],
        )

        self.assertEqual(outcome["status"], "hit")

    def test_expired(self) -> None:
        outcome = self.check(
            entry(),
            [candle(15, 101.0, 99.0)],
            now=DEADLINE + MINUTE,
        )

        self.assertEqual(outcome["status"], "expired")

    def test_still_open(self) -> None:
        outcome = self.check(entry(), [candle(15, 101.0, 99.0)])

        self.assertEqual(outcome["status"], "open")

    def test_candles_before_signal_ignored(self) -> None:
        stale = candle(-30, 200.0, 50.0)

        outcome = self.check(entry(), [stale, candle(15, 101.0, 99.0)])

        self.assertEqual(outcome["status"], "open")


@unittest.skipUnless(NODE, "node bulunamadı")
class StatsParityTest(unittest.TestCase):
    """Karne sayıları ve kalibrasyon iki motorda aynı olmalı."""

    def check(self, entries):
        js = run({
            "mode": "journal",
            "operation": "stats",
            "entries": entries,
        })

        py = py_journal.stats(entries)

        self.assertEqual(json.loads(json.dumps(py)), js)

        return py

    def test_empty_journal(self) -> None:
        summary = self.check([])

        self.assertEqual(summary["total"], 0)
        self.assertIsNone(summary["hit_rate"])

    def test_mixed_outcomes(self) -> None:
        entries = [
            entry(id="a", status="hit", probability=82.0),
            entry(id="b", status="miss", probability=78.0),
            entry(id="c", status="expired", probability=52.0),
            entry(
                id="d",
                status="hit",
                probability=66.0,
                horizon="medium",
                interval="4h",
            ),
            entry(id="e", status="open", probability=30.0),
        ]

        summary = self.check(entries)

        self.assertEqual(summary["closed"], 4)
        self.assertEqual(summary["hits"], 2)
        self.assertEqual(summary["open"], 1)
        self.assertEqual(summary["hit_rate"], 50.0)

    def test_probability_buckets(self) -> None:
        values = [95.0, 80.0, 79.9, 65.0, 64.9, 50.0, 49.9, 35.0, 0.0]

        js = run({
            "mode": "journal",
            "operation": "bucket",
            "values": values,
        })

        self.assertEqual(
            [py_journal.bucket_of(value) for value in values],
            js["buckets"],
        )


@unittest.skipUnless(NODE, "node bulunamadı")
class RecordParityTest(unittest.TestCase):
    """Aynı analizden iki motor aynı kayıtları çıkarmalı."""

    def test_entries_match_and_are_written_once(self) -> None:
        js = run({
            "mode": "journal",
            "operation": "record",
            "detail": detail(),
            "now": CREATED,
        })

        # Açık kayıt varken ikinci çağrı yeni kayıt yazmaz.
        self.assertEqual(js["first"], 3)
        self.assertEqual(js["second"], 0)

        with tempfile.TemporaryDirectory() as folder:
            store = py_journal.Journal(Path(folder) / "journal.json")

            first = store.record(detail(), CREATED)
            second = store.record(detail(), CREATED)

        self.assertEqual(len(first), 3)
        self.assertEqual(second, [])

        written = js["entries"]

        self.assertEqual(len(written), 3)

        for produced, expected in zip(first, written):
            self.assertEqual(produced, expected)

    def test_horizon_without_target_is_skipped(self) -> None:
        broken = detail()
        broken["forecast"]["horizons"]["medium"]["primary_targets"] = []
        broken["forecast"]["horizons"]["long"]["error"] = "veri yok"

        js = run({
            "mode": "journal",
            "operation": "record",
            "detail": broken,
            "now": CREATED,
        })

        produced = py_journal.build_entries(broken, CREATED)

        self.assertEqual(len(produced), 1)
        self.assertEqual(js["first"], 1)


@unittest.skipUnless(NODE, "node bulunamadı")
class LevelAlertParityTest(unittest.TestCase):
    """Hedef ve geçersizleme bildirimi iki motorda aynı olmalı."""

    def levels(self, entries):
        js = run({
            "mode": "journal",
            "operation": "levels",
            "entries": entries,
        })

        py = py_journal.open_levels(entries)

        self.assertEqual(json.loads(json.dumps(py)), js["levels"])

        return py

    def check(self, levels, prices, now=CREATED + MINUTE, notified=()):
        js = run({
            "mode": "journal",
            "operation": "level_alerts",
            "levels": levels,
            "prices": prices,
            "now": now,
            "notified": list(notified),
        })

        py = py_journal.level_alerts(levels, prices, now, set(notified))

        # Uyarı metni her motorun kendi biçimlendirmesini kullanır;
        # karar veren alanlar birebir aynı olmalı.
        def decision(alerts):
            return [
                {
                    key: alert[key]
                    for key in (
                        "type",
                        "symbol",
                        "base_asset",
                        "tone",
                        "entry_id",
                        "title",
                        "value",
                        "watched",
                    )
                }
                for alert in alerts
            ]

        self.assertEqual(decision(py), decision(js["alerts"]))

        return py

    def test_only_open_entries_are_watched(self) -> None:
        levels = self.levels([
            entry(id="acik"),
            entry(id="kapali", status="hit"),
        ])

        self.assertEqual(len(levels), 1)
        self.assertEqual(levels[0]["id"], "acik")

    def test_target_touched(self) -> None:
        levels = self.levels([entry()])

        alerts = self.check(levels, {"TESTUSDT": 104.2})

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["type"], "target")
        self.assertEqual(alerts[0]["tone"], "positive")

    def test_invalidation_broken(self) -> None:
        levels = self.levels([entry()])

        alerts = self.check(levels, {"TESTUSDT": 96.4})

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["type"], "invalidation")
        self.assertEqual(alerts[0]["tone"], "danger")

    def test_price_between_levels_is_quiet(self) -> None:
        levels = self.levels([entry()])

        self.assertEqual(self.check(levels, {"TESTUSDT": 100.5}), [])

    def test_downward_signal_uses_mirrored_levels(self) -> None:
        levels = self.levels([entry("down")])

        alerts = self.check(levels, {"TESTUSDT": 95.5})

        self.assertEqual(alerts[0]["type"], "target")

        alerts = self.check(levels, {"TESTUSDT": 103.5})

        self.assertEqual(alerts[0]["type"], "invalidation")

    def test_recorded_notification_is_silent(self) -> None:
        """Bildirim izi kaydın üstünde tutulur.

        Uygulama ya da sunucu yeniden başlasa da aynı uyarı
        ikinci kez üretilmemeli.
        """

        levels = self.levels([entry(notified_at=CREATED)])

        self.assertEqual(levels[0]["notified_at"], CREATED)
        self.assertEqual(self.check(levels, {"TESTUSDT": 104.2}), [])

    def test_already_notified_is_silent(self) -> None:
        levels = self.levels([entry()])

        self.assertEqual(
            self.check(
                levels,
                {"TESTUSDT": 104.2},
                notified=["TESTUSDT:short:1"],
            ),
            [],
        )

    def test_expired_signal_is_silent(self) -> None:
        levels = self.levels([entry()])

        self.assertEqual(
            self.check(
                levels,
                {"TESTUSDT": 104.2},
                now=DEADLINE + MINUTE,
            ),
            [],
        )

    def test_missing_price_is_silent(self) -> None:
        levels = self.levels([entry()])

        self.assertEqual(self.check(levels, {}), [])
        self.assertEqual(self.check(levels, {"TESTUSDT": 0}), [])

    def test_invalidation_wins_when_both_touched(self) -> None:
        # Seviyeler çakışacak biçimde kurulursa tek fiyat ikisine
        # birden değebilir; hangisinin önce olduğu bilinemediği
        # için temkinli taraf kazanır.
        levels = self.levels([
            entry(target=104.0, invalidation=105.0),
        ])

        alerts = self.check(levels, {"TESTUSDT": 104.5})

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["type"], "invalidation")


class JournalStoreTest(unittest.TestCase):
    """Sunucudaki dosya deposu — uygulamada karşılığı tarayıcı deposu."""

    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

        self.store = py_journal.Journal(
            Path(self.folder.name) / "journal.json"
        )

    def test_missing_file_is_empty(self) -> None:
        self.assertEqual(self.store.entries(), [])
        self.assertEqual(self.store.stats()["total"], 0)

    def test_record_survives_reload(self) -> None:
        self.store.record(detail(), CREATED)

        yeniden = py_journal.Journal(self.store.path)

        self.assertEqual(len(yeniden.entries()), 3)

    def test_bozuk_dosya_defteri_bosaltir(self) -> None:
        self.store.path.parent.mkdir(parents=True, exist_ok=True)
        self.store.path.write_text("{bozuk", encoding="utf-8")

        self.assertEqual(self.store.entries(), [])

    def test_evaluate_closes_reached_signals(self) -> None:
        self.store.record(detail(), CREATED)

        now = CREATED + 40 * MINUTE

        def candles(symbol, interval, limit):
            return [candle(15, 104.5, 99.0)]

        outcome = self.store.evaluate(candles, now)

        # Yalnızca 15 dakikalık kısa vade ölçülebilir durumda.
        self.assertEqual(outcome["evaluated"], 1)
        self.assertEqual(outcome["closed"], 1)

        closed = [
            item
            for item in self.store.entries()
            if item["status"] == "hit"
        ]

        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0]["horizon"], "short")

    def test_open_entry_is_not_rechecked_before_a_candle_closes(
        self,
    ) -> None:
        """Ölçüm mum kapanışına bağlıdır, saate değil.

        Yeni bir mum kapanmadan sonuç değişemez; aynı kaydı her
        tarama turunda indirmek boşuna veri ve pil harcar.
        """

        self.store.record(detail(), CREATED)

        istekler: list[tuple] = []

        def candles(symbol, interval, limit):
            istekler.append((symbol, interval))

            # Henüz ne hedefe ne geçersizlemeye değildi.
            return [candle(15, 101.0, 99.0)]

        # 15 dakikalık mum kapandı: kısa vade bir kez ölçülür.
        self.store.evaluate(candles, CREATED + 20 * MINUTE)

        self.assertEqual(len(istekler), 1)

        # Bir dakika sonra yeni mum yok; yeniden sorulmamalı.
        outcome = self.store.evaluate(candles, CREATED + 21 * MINUTE)

        self.assertEqual(len(istekler), 1)
        self.assertEqual(outcome["evaluated"], 0)

        # Bir mum daha kapandı: yeniden bakılır.
        self.store.evaluate(candles, CREATED + 36 * MINUTE)

        self.assertEqual(len(istekler), 2)

    def test_failed_check_is_retried(self) -> None:
        """Ağ koptuysa kayıt "bakıldı" sayılmamalı."""

        self.store.record(detail(), CREATED)

        denemeler = []

        def kopuk(symbol, interval, limit):
            denemeler.append(symbol)

            raise OSError("ağ yok")

        self.store.evaluate(kopuk, CREATED + 20 * MINUTE)
        self.store.evaluate(kopuk, CREATED + 21 * MINUTE)

        self.assertEqual(len(denemeler), 2)

    def test_evaluate_survives_network_error(self) -> None:
        self.store.record(detail(), CREATED)

        def candles(symbol, interval, limit):
            raise OSError("ağ yok")

        outcome = self.store.evaluate(candles, CREATED + 40 * MINUTE)

        self.assertEqual(outcome["closed"], 0)
        self.assertEqual(len(self.store.entries()), 3)

    def test_alerts_fire_once_per_signal(self) -> None:
        self.store.record(detail(), CREATED)

        now = CREATED + MINUTE
        prices = {"TESTUSDT": 104.2}

        first = self.store.alerts(prices, now)

        # Üç vadenin hedefi de aynı; hepsi bir kez haber verir.
        self.assertEqual(len(first), 3)
        self.assertEqual(
            sorted(alert["type"] for alert in first),
            ["target", "target", "target"],
        )
        self.assertEqual(self.store.alerts(prices, now), [])

        # Bildirim izi diskte: süreç yeniden başlasa da susar.
        yeniden = py_journal.Journal(self.store.path)

        self.assertEqual(yeniden.alerts(prices, now), [])

        for item in yeniden.entries():
            self.assertEqual(item["notified_at"], now)

    def test_clear_empties_journal(self) -> None:
        self.store.record(detail(), CREATED)
        self.store.clear()

        self.assertEqual(self.store.entries(), [])


if __name__ == "__main__":
    unittest.main()
