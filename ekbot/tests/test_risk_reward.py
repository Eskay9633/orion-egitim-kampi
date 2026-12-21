"""Risk / ödül şeridi.

Senaryo şeridi fiyatın nerede olduğunu gösterir; oranın kendisini
göstermez. Aynı tahmin doğduğu anda 2,4:1 olabilir, fiyat hedefe
yaklaştığında 0,6:1'e düşer — tahmin hâlâ "geçerli" görünürken
artık alınmaya değmez.

Bu testler oranın doğru hesaplandığını, fiyat senaryonun dışına
çıktığında bunun anlaşıldığını ve iki motorun aynı sayıyı
verdiğini sabitler.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from signals.forecast import risk_reward

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

NODE = shutil.which("node") or shutil.which("nodejs")


def run_js(rows: list[dict]) -> list[dict]:
    result = subprocess.run(
        [NODE, str(RUNNER)],
        input=json.dumps({"mode": "risk_reward", "rows": rows}),
        capture_output=True,
        text=True,
        timeout=60,
    )

    if result.returncode != 0:
        raise AssertionError(result.stderr[:1500])

    return json.loads(result.stdout)["rows"]


class RiskRewardTest(unittest.TestCase):
    def test_reward_and_risk_are_measured_from_the_price(self):
        measure = risk_reward(
            price=0.02391,
            target=0.02429,
            invalidation=0.02326,
        )

        self.assertAlmostEqual(measure["risk_percent"], 2.719, places=2)
        self.assertAlmostEqual(measure["reward_percent"], 1.589, places=2)
        self.assertAlmostEqual(measure["ratio"], 0.58, places=2)
        self.assertEqual(measure["tone"], "danger")

    def test_same_prediction_worsens_as_price_climbs(self):
        """Tahmin aynı; fiyat hedefe yaklaştıkça oran bozulur.

        Şeridin varlık sebebi bu: "geçerli" bir tahmin belli bir
        andan sonra alınmaya değmez.
        """

        target = 0.02429
        stop = 0.02326

        early = risk_reward(price=0.02340, target=target, invalidation=stop)
        late = risk_reward(price=0.02420, target=target, invalidation=stop)

        self.assertGreater(early["ratio"], 3.0)
        self.assertLess(late["ratio"], 0.2)
        self.assertEqual(early["tone"], "positive")
        self.assertEqual(late["tone"], "danger")

    def test_position_leaves_the_band_when_the_scenario_breaks(self):
        """Fiyat sınırların dışına çıkarsa konum kırpılmaz.

        Kırpılsaydı bozulmuş bir senaryo şeridin ucunda hâlâ
        "geçerli" görünürdü; arayüz durumu ancak taşmayı görerek
        anlıyor.
        """

        broken = risk_reward(
            price=0.02300,
            target=0.02429,
            invalidation=0.02326,
        )

        reached = risk_reward(
            price=0.02500,
            target=0.02429,
            invalidation=0.02326,
        )

        self.assertLess(broken["position"], 0)
        self.assertGreater(reached["position"], 1)

    def test_downward_scenario_is_measured_the_same_way(self):
        measure = risk_reward(
            price=100.0,
            target=90.0,
            invalidation=104.0,
        )

        self.assertAlmostEqual(measure["risk_percent"], 4.0, places=3)
        self.assertAlmostEqual(measure["reward_percent"], 10.0, places=3)
        self.assertAlmostEqual(measure["ratio"], 2.5, places=2)

        # Aşağı senaryoda da fiyat sınırların arasında.
        self.assertGreater(measure["position"], 0)
        self.assertLess(measure["position"], 1)

    def test_missing_levels_produce_no_ratio(self):
        for case in (
            {"price": 0, "target": 1, "invalidation": 0.9},
            {"price": 1, "target": 0, "invalidation": 0.9},
            {"price": 1, "target": 1, "invalidation": 1},
        ):
            with self.subTest(case=case):
                self.assertIsNone(risk_reward(**case)["ratio"])

    @unittest.skipUnless(NODE, "node bulunamadı")
    def test_both_engines_agree(self):
        rows = [
            {"price": 0.02391, "target": 0.02429, "invalidation": 0.02326},
            {"price": 0.02340, "target": 0.02429, "invalidation": 0.02326},
            {"price": 0.02300, "target": 0.02429, "invalidation": 0.02326},
            {"price": 0.02500, "target": 0.02429, "invalidation": 0.02326},
            {"price": 100.0, "target": 90.0, "invalidation": 104.0},
            {"price": 0, "target": 1, "invalidation": 0.9},
        ]

        mine = [risk_reward(**row) for row in rows]
        theirs = run_js(rows)

        self.assertEqual(len(mine), len(theirs))

        for index, (left, right) in enumerate(zip(mine, theirs)):
            with self.subTest(row=index):
                self.assertEqual(left["tone"], right["tone"])
                self.assertEqual(left["ratio"], right["ratio"])
                self.assertEqual(left["position"], right["position"])
                self.assertEqual(
                    left["risk_percent"], right["risk_percent"]
                )
                self.assertEqual(
                    left["reward_percent"], right["reward_percent"]
                )


if __name__ == "__main__":
    unittest.main()
