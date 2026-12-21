"""Bildirim kısıtları üç motorda da aynı karar vermeli.

Sürekli izleme açıkken bot iki dakikada bir tarıyor; hareketli bir
günde bu, gece üçte arka arkaya bildirim demek. Kullanıcı bir
noktadan sonra bildirimleri tamamen kapatıyor — kapatılan bildirim,
hiç olmayan bildirimdir.

Kısıt üç yerde uygulanır: sunucu (`signals/notify.py`), uygulama
(`web/engine/notify.js`) ve uygulama kapalıyken çalışan arka plan
taraması (`android/.../NotifyPolicy.java`). Üçü aynı girdiyle
karşılaştırılır; biri değişip diğeri unutulursa test kırılır.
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

from signals import notify

ROOT = Path(__file__).resolve().parents[1]

JAVA_SOURCE = ROOT / "android/src/com/signalbot/app/NotifyPolicy.java"
JS_SOURCE = ROOT / "web/engine/notify.js"

JAVAC = shutil.which("javac")
JAVA = shutil.which("java")
NODE = shutil.which("node") or shutil.which("nodejs")

MINUTE = 60_000
NOW = 1_700_000_000_000

# (tür, sessiz açık, başlangıç, bitiş, ara açık, ara dk,
#  yalnız favori, günün dakikası, son bildirim, favori mi)
CASES = [
    # Kısıt yokken her şey geçer.
    ("pump", False, 30, 480, False, 30, False, 180, 0, False),

    # Sessiz saat: gece susar, gündüz geçer.
    ("pump", True, 30, 480, False, 30, False, 180, 0, False),
    ("pump", True, 30, 480, False, 30, False, 720, 0, False),

    # Sınırlar: başlangıç dahil, bitiş hariç.
    ("pump", True, 30, 480, False, 30, False, 30, 0, False),
    ("pump", True, 30, 480, False, 30, False, 480, 0, False),
    ("pump", True, 30, 480, False, 30, False, 29, 0, False),

    # Gece yarısını aşan aralık.
    ("pump", True, 1380, 420, False, 30, False, 120, 0, False),
    ("pump", True, 1380, 420, False, 30, False, 1400, 0, False),
    ("pump", True, 1380, 420, False, 30, False, 720, 0, False),

    # Başlangıç = bitiş: aralık yok sayılır.
    ("pump", True, 480, 480, False, 30, False, 480, 0, False),

    # Geçersizleme her kısıtı deler.
    ("invalidation", True, 30, 480, True, 30, True, 180, NOW - MINUTE, False),

    # Coin başına bekleme.
    ("target", False, 30, 480, True, 30, False, 720, NOW - 5 * MINUTE, False),
    ("target", False, 30, 480, True, 30, False, 720, NOW - 45 * MINUTE, False),
    ("target", False, 30, 480, True, 30, False, 720, 0, False),
    ("target", False, 30, 480, False, 30, False, 720, NOW - MINUTE, False),
    ("target", False, 30, 480, True, 0, False, 720, NOW - MINUTE, False),

    # Yalnızca favoriler.
    ("pump", False, 30, 480, False, 30, True, 720, 0, False),
    ("pump", False, 30, 480, False, 30, True, 720, 0, True),

    # Hepsi birden.
    ("pump", True, 1380, 420, True, 30, True, 60, NOW - MINUTE, True),
    ("target", True, 1380, 420, True, 30, True, 600, NOW - MINUTE, True),
]


def python_verdict(case) -> str:
    (
        kind,
        quiet,
        start,
        end,
        cooldown,
        minutes,
        favorites_only,
        minute_of_day,
        last,
        is_favorite,
    ) = case

    result = notify.allows(
        {"type": kind},
        {
            "quiet_enabled": quiet,
            "quiet_start": start,
            "quiet_end": end,
            "cooldown_enabled": cooldown,
            "cooldown_minutes": minutes,
            "favorites_only": favorites_only,
        },
        minute_of_day,
        last,
        NOW,
        is_favorite,
    )

    return result["reason"]


JS_DRIVER = """
const fs = require("fs");
const vm = require("vm");

const context = {};
vm.createContext(context);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), context);

const cases = JSON.parse(process.argv[3]);

const out = cases.map((row) =>
    context.SBNotify.allows(
        { type: row[0] },
        {
            quiet_enabled: row[1],
            quiet_start: row[2],
            quiet_end: row[3],
            cooldown_enabled: row[4],
            cooldown_minutes: row[5],
            favorites_only: row[6],
        },
        row[7],
        row[8],
        %d,
        row[9]
    ).reason
);

process.stdout.write(JSON.stringify(out));
""" % NOW


JAVA_DRIVER = """
public final class Surucu {
    public static void main(String[] args) {
        StringBuilder out = new StringBuilder("[");

        for (String arg : args) {
            String[] p = arg.split(",");

            String verdict = com.signalbot.app.NotifyPolicy.decide(
                p[0],
                Boolean.parseBoolean(p[1]),
                Integer.parseInt(p[2]),
                Integer.parseInt(p[3]),
                Boolean.parseBoolean(p[4]),
                Integer.parseInt(p[5]),
                Boolean.parseBoolean(p[6]),
                Integer.parseInt(p[7]),
                Long.parseLong(p[8]),
                %dL,
                Boolean.parseBoolean(p[9])
            );

            if (out.length() > 1) out.append(",");

            out.append("\\"").append(verdict).append("\\"");
        }

        System.out.println(out.append("]").toString());
    }
}
""" % NOW


class QuietHoursTest(unittest.TestCase):
    """Gece yarısını aşan aralık en kolay kaçırılan durumdur."""

    def test_plain_range(self) -> None:
        self.assertTrue(notify.in_quiet_hours(120, 30, 480))
        self.assertFalse(notify.in_quiet_hours(720, 30, 480))

    def test_range_crossing_midnight(self) -> None:
        self.assertTrue(notify.in_quiet_hours(120, 23 * 60, 7 * 60))
        self.assertTrue(notify.in_quiet_hours(23 * 60 + 30, 23 * 60, 7 * 60))
        self.assertFalse(notify.in_quiet_hours(12 * 60, 23 * 60, 7 * 60))

    def test_equal_bounds_mean_no_quiet_hours(self) -> None:
        self.assertFalse(notify.in_quiet_hours(480, 480, 480))

    def test_invalidation_is_never_silenced(self) -> None:
        verdict = notify.allows(
            {"type": "invalidation"},
            {
                "quiet_enabled": True,
                "quiet_start": 0,
                "quiet_end": 1439,
                "favorites_only": True,
                "cooldown_enabled": True,
                "cooldown_minutes": 600,
            },
            720,
            NOW - MINUTE,
            NOW,
            False,
        )

        self.assertTrue(verdict["allowed"])


@unittest.skipUnless(NODE, "node bulunamadı")
class JavaScriptParityTest(unittest.TestCase):
    def test_matches_python(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            driver = Path(folder) / "surucu.js"
            driver.write_text(JS_DRIVER, encoding="utf-8")

            run = subprocess.run(
                [
                    NODE,
                    str(driver),
                    str(JS_SOURCE),
                    json.dumps([list(case) for case in CASES]),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            self.assertEqual(run.returncode, 0, run.stderr[:1500])

            produced = json.loads(run.stdout)

        for case, got in zip(CASES, produced):
            self.assertEqual(got, python_verdict(case), str(case))


@unittest.skipUnless(JAVAC and JAVA, "JDK bulunamadı")
class AndroidParityTest(unittest.TestCase):
    def test_background_scanner_matches_engine(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)

            (work / "Surucu.java").write_text(JAVA_DRIVER, encoding="utf-8")

            build = subprocess.run(
                [
                    JAVAC,
                    "-nowarn",
                    "-encoding",
                    "UTF-8",
                    "-d",
                    str(work),
                    str(JAVA_SOURCE),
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

            arguments = [",".join(str(part) for part in case) for case in CASES]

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

            produced = json.loads(run.stdout.strip().splitlines()[-1])

        for case, got in zip(CASES, produced):
            self.assertEqual(got, python_verdict(case), str(case))


if __name__ == "__main__":
    unittest.main()
