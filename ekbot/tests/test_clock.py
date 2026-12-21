"""Uygulamanın saati borsanın saati olmalı.

Cihaz saati dakikalarca kayabilir. Analiz mum zaman damgalarıyla
çalışır ve o damgalar borsa saatindedir. İkisi karışırsa:

- Saat ileriyse oluşmakta olan mum "kapanmış" sayılır ve analiz
  yarım mumla yapılır.
- Saat geriyse taze veri "eski" görünür, kural K1 boşuna keser.
- Defterdeki vade ve geçersizleme zamanları mum zamanlarıyla
  karşılaştırıldığı için sonuç yanlış ölçülür.

Bu testler saatin doğru ölçüldüğünü, iki motorda aynı hesabı
yaptığını ve karar veren kodun cihaz saatine düşmediğini korur.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from market import binance, clock

ROOT = Path(__file__).resolve().parents[1]

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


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


SAMPLES = [
    # Sapma yok: borsa isteğin tam ortasında yanıtlıyor.
    {"server_ms": 1_700_000_000_100, "started_ms": 1_700_000_000_000,
     "finished_ms": 1_700_000_000_200},
    # Cihaz 10 saniye geride.
    {"server_ms": 1_700_000_010_100, "started_ms": 1_700_000_000_000,
     "finished_ms": 1_700_000_000_200},
    # Cihaz 3 dakika ileride.
    {"server_ms": 1_699_999_820_100, "started_ms": 1_700_000_000_000,
     "finished_ms": 1_700_000_000_200},
    # Yavaş ağ: yol payı yarıya bölünür.
    {"server_ms": 1_700_000_000_500, "started_ms": 1_700_000_000_000,
     "finished_ms": 1_700_000_001_000},
]


class ClockMeasurementTest(unittest.TestCase):
    def setUp(self) -> None:
        clock.reset()
        self.addCleanup(clock.reset)

    def test_unmeasured_clock_is_device_time(self) -> None:
        """Ölçüm yoksa analiz durmaz, cihaz saati kullanılır."""

        self.assertFalse(clock.status()["measured"])
        self.assertLessEqual(
            abs(clock.now_ms() - clock.device_now_ms()),
            5,
        )

    def test_round_trip_is_halved(self) -> None:
        """Yol payı: borsanın anı isteğin ortasına denk gelir."""

        clock.apply(
            1_700_000_000_500,
            1_700_000_000_000,
            1_700_000_001_000,
        )

        self.assertEqual(clock.status()["skew_ms"], 0)

    def test_skew_is_applied_to_now(self) -> None:
        clock.apply(
            1_700_000_010_100,
            1_700_000_000_000,
            1_700_000_000_200,
        )

        self.assertEqual(clock.status()["skew_ms"], 10_000)

        # İki saat çağrısı arasında bir milisaniye geçebilir;
        # ölçülen sapma değil, aradaki gerçek süredir.
        self.assertAlmostEqual(
            clock.now_ms() - clock.device_now_ms(),
            10_000,
            delta=2,
        )

    def test_failure_keeps_the_previous_measurement(self) -> None:
        """Ağ koptu diye saat sıfırlanmamalı."""

        clock.apply(
            1_700_000_010_100,
            1_700_000_000_000,
            1_700_000_000_200,
        )

        clock.mark_failure("ağ yok")

        state = clock.status()

        self.assertEqual(state["skew_ms"], 10_000)
        self.assertTrue(state["measured"])
        self.assertEqual(state["error"], "ağ yok")

    def test_sync_is_cached(self) -> None:
        """Sıcak yolda çağrılması ücretsiz olmalı."""

        calls = []

        def fake(path, params=None, timeout=15):
            calls.append(path)

            return {"serverTime": clock.device_now_ms()}

        with mock.patch.object(binance, "request_json", fake):
            binance.sync_clock()
            binance.sync_clock()
            binance.sync_clock()

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], "/api/v3/time")

    def test_sync_failure_does_not_raise(self) -> None:
        """Saat ölçülemezse analiz durmaz."""

        def broken(path, params=None, timeout=15):
            raise OSError("ağ yok")

        with mock.patch.object(binance, "request_json", broken):
            state = binance.sync_clock()

        self.assertFalse(state["measured"])
        self.assertIn("ağ yok", state["error"])

        # Ölçülemedi ama zaman yine de üretilebilmeli.
        self.assertGreater(binance.exchange_now_ms(), 0)


class ClockIsUsedEverywhereTest(unittest.TestCase):
    """Karar veren kod cihaz saatine düşmemeli.

    Bu bir kaynak denetimidir: zaman damgası üreten modüllerde
    ham cihaz saati çağrısı kalmamalı. Süre ölçen yerler
    (`Date.now() - started`) muaftır.
    """

    def test_python_journal_does_not_read_the_device_clock(
        self,
    ) -> None:
        source = (ROOT / "signals/journal.py").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("time.time()", source)

    def test_js_journal_does_not_read_the_device_clock(self) -> None:
        source = (ROOT / "web/engine/journal.js").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("Date.now()", source)

    def test_service_timestamps_come_from_the_exchange(self) -> None:
        source = (ROOT / "signals/service.py").read_text(
            encoding="utf-8"
        )

        # Yanıt zaman damgaları borsa saatinden gelmeli.
        self.assertNotIn('int(time.time() * 1000)', source)

    def test_scanner_timestamps_come_from_the_exchange(self) -> None:
        source = (ROOT / "signals/scanner.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("exchange_now_ms()", source)
        self.assertNotIn("int(now * 1000)", source)

    def test_api_response_times_come_from_the_exchange(self) -> None:
        source = (ROOT / "web/engine/api.js").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("server_time: Date.now()", source)

        # Kalan cihaz saati çağrıları yalnızca süre ölçmeli.
        for line in source.splitlines():
            if "Date.now()" not in line:
                continue

            elapsed = (
                "- started" in line
                or "- analysisStart" in line
                or "- futuresStart" in line
                or "- newsStart" in line
                or "const started" in line
                or "const analysisStart" in line
                or "const futuresStart" in line
                or "const newsStart" in line
                or "Önbellek ömrü" in line
                or "return Date.now();" in line
            )

            self.assertTrue(elapsed, f"süre ölçümü değil: {line.strip()}")


@unittest.skipUnless(NODE, "node bulunamadı")
class ClockParityTest(unittest.TestCase):
    """İki motor sapmayı aynı hesaplamalı."""

    def setUp(self) -> None:
        clock.reset()
        self.addCleanup(clock.reset)

    def test_skew_math_matches(self) -> None:
        js = run({
            "mode": "clock",
            "operation": "apply",
            "samples": SAMPLES,
        })

        for sample, produced in zip(SAMPLES, js["results"]):
            clock.reset()

            state = clock.apply(
                sample["server_ms"],
                sample["started_ms"],
                sample["finished_ms"],
            )

            self.assertEqual(
                state["skew_ms"],
                produced["skew_ms"],
                sample,
            )
            self.assertTrue(produced["measured"])

    def test_unmeasured_clock_matches(self) -> None:
        js = run({
            "mode": "clock",
            "operation": "unmeasured_is_device_time",
        })

        self.assertLessEqual(abs(js["same"]), 5)


if __name__ == "__main__":
    unittest.main()
