"""Arka plan taramasının kararı motorla aynı olmalı.

Uygulama kapalıyken tarama Java tarafında çalışır ve motorun
kendisine erişemez; hedef/geçersizleme kuralı bu yüzden
`android/src/com/signalbot/app/SignalLevels.java` içinde bir kez
daha yazılmıştır.

Bu test iki uygulamayı aynı girdilerle çalıştırıp karşılaştırır.
Biri değişip diğeri unutulursa kırılır. Ağ gerektirmez; yalnızca
JDK bulunmalıdır.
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

from signals import journal

ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "android/src/com/signalbot/app/SignalLevels.java"

JAVAC = shutil.which("javac")
JAVA = shutil.which("java")

MINUTE = 60_000
NOW = 1_700_000_000_000
DEADLINE = NOW + 240 * MINUTE

# (yön, fiyat, hedef, geçersizleme, vade)
CASES = [
    ("up", 104.2, 104.0, 97.0, DEADLINE),
    ("up", 103.9, 104.0, 97.0, DEADLINE),
    ("up", 104.0, 104.0, 97.0, DEADLINE),
    ("up", 96.4, 104.0, 97.0, DEADLINE),
    ("up", 97.0, 104.0, 97.0, DEADLINE),
    ("up", 100.0, 104.0, 97.0, DEADLINE),
    # Seviyeler çakışıyor: temkinli taraf kazanmalı.
    ("up", 104.5, 104.0, 105.0, DEADLINE),
    ("down", 95.5, 96.0, 103.0, DEADLINE),
    ("down", 96.0, 96.0, 103.0, DEADLINE),
    ("down", 103.5, 96.0, 103.0, DEADLINE),
    ("down", 100.0, 96.0, 103.0, DEADLINE),
    ("down", 95.5, 96.0, 95.0, DEADLINE),
    # Vadesi dolmuş kayıt sessiz.
    ("up", 104.2, 104.0, 97.0, NOW - MINUTE),
    ("down", 95.5, 96.0, 103.0, NOW - MINUTE),
    # Vade sınırsız.
    ("up", 104.2, 104.0, 97.0, 0),
    # Fiyat okunamadı.
    ("up", 0.0, 104.0, 97.0, DEADLINE),
    ("up", -1.0, 104.0, 97.0, DEADLINE),
    # Küçük fiyatlı coin.
    ("up", 0.00001240, 0.00001235, 0.00001100, DEADLINE),
    ("down", 0.00001090, 0.00001100, 0.00001235, DEADLINE),
]

DRIVER = """
public final class Surucu {
    public static void main(String[] args) {
        StringBuilder out = new StringBuilder("[");

        for (String arg : args) {
            String[] parts = arg.split(",");

            String verdict = com.signalbot.app.SignalLevels.verdict(
                "up".equals(parts[0]),
                Double.parseDouble(parts[1]),
                Double.parseDouble(parts[2]),
                Double.parseDouble(parts[3]),
                %dL,
                Long.parseLong(parts[4])
            );

            if (out.length() > 1) out.append(",");

            out.append("\\"").append(verdict).append("\\"");
        }

        System.out.println(out.append("]").toString());
    }
}
""" % NOW


def python_verdict(direction, price, target, invalidation, deadline):
    """Motorun aynı girdilere verdiği karar."""

    level = {
        "id": "TESTUSDT:short:1",
        "symbol": "TESTUSDT",
        "base_asset": "TEST",
        "horizon": "short",
        "horizon_title": "Kısa vade",
        "direction": direction,
        "target": target,
        "invalidation": invalidation,
        "deadline": deadline,
    }

    alerts = journal.level_alerts([level], {"TESTUSDT": price}, NOW)

    return alerts[0]["type"] if alerts else ""


@unittest.skipUnless(JAVAC and JAVA, "JDK bulunamadı")
class SignalLevelParityTest(unittest.TestCase):
    def test_background_scanner_matches_engine(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)

            (work / "Surucu.java").write_text(DRIVER, encoding="utf-8")

            build = subprocess.run(
                [
                    JAVAC,
                    "-nowarn",
                    "-encoding",
                    "UTF-8",
                    "-d",
                    str(work),
                    str(SOURCE),
                    str(work / "Surucu.java"),
                ],
                capture_output=True,
                text=True,
                timeout=180,
            )

            self.assertEqual(
                build.returncode,
                0,
                f"derlenemedi:\n{build.stderr[:1500]}",
            )

            arguments = [
                f"{direction},{price!r},{target!r},"
                f"{invalidation!r},{deadline}"
                for direction, price, target, invalidation, deadline
                in CASES
            ]

            run = subprocess.run(
                [JAVA, "-cp", str(work), "Surucu", *arguments],
                capture_output=True,
                text=True,
                timeout=180,
                env={"JAVA_TOOL_OPTIONS": ""},
            )

            self.assertEqual(
                run.returncode,
                0,
                f"çalıştırılamadı:\n{run.stderr[:1500]}",
            )

            java_verdicts = json.loads(run.stdout.strip().splitlines()[-1])

        expected = [python_verdict(*case) for case in CASES]

        self.assertEqual(len(java_verdicts), len(CASES))

        for case, produced, wanted in zip(
            CASES,
            java_verdicts,
            expected,
        ):
            self.assertEqual(produced, wanted, f"ayrışan durum: {case}")

        # Test tablosu her sonucu görmeli; yoksa boş yere geçer.
        self.assertIn("target", expected)
        self.assertIn("invalidation", expected)
        self.assertIn("", expected)


if __name__ == "__main__":
    unittest.main()


class WatchScopeTest(unittest.TestCase):
    """Arka plan taraması neyi izliyor.

    Ekranda görülen sorun: bir coini analiz edip sinyal
    üretildiğinde, coin favori değilse hedefine ulaştığında
    hiçbir bildirim gelmiyordu. Favori yoksa tarama hiç
    çalışmıyordu bile.
    """

    SCANNER = (
        ROOT / "android/src/com/signalbot/app/WatchScanner.java"
    )

    API = ROOT / "web/engine/api.js"

    def test_open_signals_are_watched_too(self) -> None:
        source = self.SCANNER.read_text(encoding="utf-8")

        # İzlenecek liste favorilerle sınırlı olmamalı.
        self.assertIn("readLevels(preferences)", source)
        self.assertIn("symbols.add(symbol)", source)

        # Favori listesi boş diye erken çıkılmamalı.
        self.assertNotIn(
            'if (watchlist == null || watchlist.trim().isEmpty()) {',
            source,
        )

        self.assertIn("if (symbols.isEmpty())", source)

    def test_mirror_sends_every_open_signal(self) -> None:
        source = self.API.read_text(encoding="utf-8")

        # Aynalama favori filtresiyle daraltılmamalı.
        self.assertIn(
            "JSON.stringify(journal.openLevels())",
            source,
        )
