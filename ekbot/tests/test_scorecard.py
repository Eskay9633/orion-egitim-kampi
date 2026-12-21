"""Karne özeti: Orion'un okuduğu özet doğru mu, iki motor aynı mı?"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from signals import journal, scorecard
from tests.test_paper import MIN, NODE, RUNNER, T0, rec


def book() -> list[dict]:
    rows = []
    for i in range(18):
        win = i % 3 != 0
        for horizon in ("short", "medium", "long"):
            rows.append(rec(
                symbol=f"C{i % 5}USDT", t=i * 9, closes=12, horizon=horizon,
                status="hit" if win else "miss", exit_price=110.0 if win else 95.0,
                probability=80.0, id=f"C{i}:{horizon}",
            ))
    rows.append(rec(symbol="OPENUSDT", t=500, status=journal.OPEN, resolved_at=0, outcome_price=0))
    return rows


class ScorecardTest(unittest.TestCase):
    def test_fields_and_overdue(self) -> None:
        rows = book()
        late = T0 + 10_000 * MIN
        card = scorecard.scorecard(rows, late)

        self.assertEqual(card["v"], scorecard.VERSION)
        self.assertEqual(card["records"], len(rows))
        self.assertEqual(card["predictions"]["closed"], 18)
        self.assertEqual(card["predictions"]["hits"], 12)
        self.assertEqual(card["overdue"], 1)  # açık kaydın vadesi geçti
        self.assertEqual(scorecard.scorecard(rows, T0)["overdue"], 0)
        self.assertGreater(card["paper"]["closed_count"], 0)
        self.assertIsNotNone(card["expectancy"]["average"])

    def test_overclaiming_bucket_found(self) -> None:
        # %80 diyor, üçte ikisi tutuyor: 18 tahminle aralık 80'i dışarıda bırakmayabilir;
        # hepsi tutmazsa kesin iddialı
        rows = [dict(r, status="miss", outcome_price=95.0) if r["status"] == "hit" and r["symbol"] != "C0USDT" else r
                for r in book()]
        card = scorecard.scorecard(rows, T0)
        cal = card["calibration"]
        self.assertIsNotNone(cal)
        self.assertGreater(cal["gap"], 0)

    def test_empty_book(self) -> None:
        card = scorecard.scorecard([], T0)
        self.assertEqual(card["predictions"]["closed"], 0)
        self.assertIsNone(card["calibration"])
        self.assertEqual(card["overdue"], 0)


@unittest.skipIf(NODE is None, "node yok")
class ScorecardParityTest(unittest.TestCase):
    def test_same_card(self) -> None:
        rows = book()
        now = T0 + 10_000 * MIN
        result = subprocess.run([NODE, str(RUNNER)], input=json.dumps({"mode": "scorecard", "entries": rows, "now": now}),
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr[:1500])
        js = json.loads(result.stdout)
        py = json.loads(json.dumps(scorecard.scorecard(rows, now)))

        def close(a, b, where=""):
            if isinstance(a, dict):
                self.assertEqual(sorted(a), sorted(b), where)
                for k in a:
                    close(a[k], b[k], f"{where}.{k}")
            elif isinstance(a, list):
                self.assertEqual(len(a), len(b), where)
                for x, y in zip(a, b):
                    close(x, y, where)
            elif isinstance(a, float) or isinstance(b, float):
                self.assertAlmostEqual(float(a), float(b), places=6, msg=where)
            else:
                self.assertEqual(a, b, where)

        close(py, js)


if __name__ == "__main__":
    unittest.main()
