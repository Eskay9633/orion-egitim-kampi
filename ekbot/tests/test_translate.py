"""Haber başlıklarının Türkçeleştirilmesi.

Arayüzün tamamı Türkçe olmalıdır; haber başlıkları İngilizce
kaynaklardan gelir. Bu testler iki şeyi korur:

1. Çıktıda İngilizce artık kalmaması (en azından sözlükte
   bulunan sözcükler için).
2. Etiketin doğru olması — çeviri sözlük tabanlı olduğu için
   kusurlu olabilir, ama coin ve olay okuması güvenilir olmalıdır.

Sözlük tek dosyadadır (`web/engine/lexicon.js`) ve iki motor da
onu okur; eşlik testi ikisinin aynı sonucu verdiğini doğrular.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from news import translate

RUNNER = Path(__file__).resolve().parent / "parity_runner.js"

# Gerçek haber başlıkları (2026-12-22, dört kripto haber sitesinin
# RSS akışından): yeni kalıplarda iki motorun ayrışmadığını bağlar.
REAL_HEADLINES = json.loads(
    (Path(__file__).resolve().parent / "haber_basliklari.json").read_text(
        encoding="utf-8"
    )
)

NODE = shutil.which("node") or shutil.which("nodejs")

# Ekranda görülmüş gerçek başlıklar.
HEADLINES = [
    "Users warned to pull funds immediately as EU sanctions force "
    "crypto platform into withdrawal-only mode",
    "Gemini plans to distribute crypto prediction markets through "
    "Apex brokerages",
    "Solana stakers face yield cuts as a treasury firm fights to "
    "protect 99.4% of its revenue",
    "Why the Bitcoin Rally Looks Like a Vote Against the Dollar",
    "Bernstein sees new USDC growth cycle, sets $140 Circle price target",
    "Bitcoin ETF inflows hit record high as institutional demand surges",
    "Ethereum upgrade launches on mainnet",
    "Exchange halts withdrawals after hack",
]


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


class LexiconTest(unittest.TestCase):
    """Sözlük tek kaynaktır ve okunabilir olmalıdır."""

    def test_lexicon_is_shared_with_the_app(self) -> None:
        self.assertTrue(translate.LEXICON_PATH.exists())
        self.assertIn("assets", translate.LEXICON)
        self.assertIn("events", translate.LEXICON)
        self.assertIn("patterns", translate.LEXICON)

    def test_patterns_are_valid_expressions(self) -> None:
        for rule in translate.LEXICON["patterns"]:
            re.compile(rule["match"])

            # Her yer tutucunun kalıpta bir karşılığı olmalı.
            groups = re.compile(rule["match"]).groups

            # {n} sözlükten, {n:biçim} fiil tablosundan, <n> yan cümle.
            for slot in re.findall(r"\{(\d)(?::\w+)?\}|<(\d)>", rule["build"]):
                number = slot[0] or slot[1]
                self.assertLessEqual(int(number), groups, rule["match"])

    def test_table_keys_have_word_edges(self) -> None:
        """Anahtar harf/rakamla başlar ve biter.

        "now what?" gibi noktalamayla biten anahtarda Python'un
        \\b sınırı ile JS'in harf bakışı farklı karar verir; iki
        motor aynı başlığı farklı çevirirdi.
        """

        for table in ("words", "phrases", "function_words"):
            for key in translate.LEXICON[table]:
                self.assertRegex(key, r"^\w(.*\w)?$", table + " " + key)

    def test_verb_forms_are_complete(self) -> None:
        """Kalıbın istediği fiil biçimi tabloda bulunmalı."""

        forms = ("past", "fut", "abil", "vn", "acc", "dat")

        for verb, table in translate.LEXICON["verbs"].items():
            for form in forms:
                self.assertTrue(table.get(form), verb + " " + form)

        for rule in translate.LEXICON["patterns"]:
            for form in re.findall(r"\{\d:(\w+)\}", rule["build"]):
                self.assertIn(form, forms, rule["match"])

    def test_event_tags_are_turkish_and_toned(self) -> None:
        for event in translate.LEXICON["events"]:
            self.assertTrue(event["tag"])
            self.assertIn(
                event["tone"],
                ("positive", "danger", "neutral"),
            )
            self.assertTrue(event["any"])


class LabelTest(unittest.TestCase):
    """Etiket çeviriden daha güvenilir olmalı."""

    def test_asset_is_detected(self) -> None:
        self.assertEqual(
            translate.detect_assets("Solana stakers face yield cuts"),
            ["SOL"],
        )

        self.assertEqual(
            translate.detect_assets(
                "Why the Bitcoin Rally Looks Like a Vote"
            ),
            ["BTC"],
        )

    def test_unrelated_words_are_not_assets(self) -> None:
        self.assertEqual(
            translate.detect_assets("A new report on market structure"),
            [],
        )

    def test_negative_story_is_not_marked_positive(self) -> None:
        """Ekranda görülen hata: kesinti haberi olumlu sayılıyordu."""

        tag = translate.label(
            "Solana stakers face yield cuts as a treasury firm "
            "fights to protect 99.4% of its revenue"
        )

        self.assertEqual(tag["tone"], "danger")
        self.assertIn("SOL", tag["assets"])

    def test_sanctions_story_is_danger(self) -> None:
        tag = translate.label(
            "Users warned to pull funds immediately as EU sanctions "
            "force crypto platform into withdrawal-only mode"
        )

        self.assertEqual(tag["tone"], "danger")
        self.assertIn("yaptırım", tag["events"])

    def test_rally_story_is_positive(self) -> None:
        tag = translate.label(
            "Bitcoin ETF inflows hit record high as institutional "
            "demand surges"
        )

        self.assertEqual(tag["tone"], "positive")


class TranslationTest(unittest.TestCase):
    """Çıktı Türkçe olmalı."""

    # Çıktıda görülmemesi gereken İngilizce sözcükler.
    LEFTOVERS = (
        "the", "of", "as", "to", "into", "with", "its",
        "warned", "plans", "sees", "sets", "face", "hit",
        "crypto", "market", "price", "high", "new",
    )

    def test_no_english_leftovers(self) -> None:
        for headline in HEADLINES:
            produced = translate.translate(headline).lower()

            words = re.findall(r"[a-zçğıöşü]+", produced)

            for leftover in self.LEFTOVERS:
                self.assertNotIn(
                    leftover,
                    words,
                    f"{leftover!r} çevrilmedi: {produced}",
                )

    def test_numbers_use_turkish_writing(self) -> None:
        self.assertIn(
            "%99,4",
            translate.translate("Firm protects 99.4% of its revenue"),
        )

        self.assertIn(
            "140 dolar",
            translate.translate("Analyst sets $140 price target"),
        )

    def test_money_suffixes_are_spelled_out(self) -> None:
        """$45K, $1.2B: kısaltma Türkçe yazılır, ayırıcı Türkçedir."""

        self.assertIn("45 bin dolar", translate.localize_numbers("$45K"))
        self.assertIn("1,2 milyar dolar", translate.localize_numbers("$1.2B"))
        self.assertIn("300 milyon dolar", translate.localize_numbers("$300M"))
        self.assertIn("45.000 dolar", translate.localize_numbers("$45,000"))
        # Sözcük ortasındaki harf birim sayılmaz.
        self.assertIn("5 dolar mark", translate.localize_numbers("$5 mark"))

    def test_clause_after_puts_cause_first(self) -> None:
        """"X after Y": yan cümle de kendi kalıbıyla kurulur."""

        produced = translate.translate(
            "Bitcoin slips below $46k after $900M in weekly ETF outflows"
        )

        self.assertTrue(produced.startswith("900 milyon dolar"), produced)
        self.assertIn("46 bin dolar seviyesinin altına geriledi", produced)

    def test_verb_goes_to_the_end(self) -> None:
        produced = translate.translate(
            "South Korea's top Bitcoin treasury firm plans to sell all its Bitcoin"
        )

        self.assertTrue(produced.endswith("satmayı planlıyor"), produced)
        self.assertTrue(produced.startswith("Güney Kore"), produced)

    def test_headline_pattern_builds_turkish_order(self) -> None:
        """Devrik cümle: "X plans to Y" -> "X, Y planlıyor"."""

        produced = translate.translate(
            "Gemini plans to distribute prediction markets"
        )

        self.assertTrue(produced.endswith("planlıyor"), produced)
        self.assertTrue(produced.startswith("Gemini"), produced)

    def test_empty_title_is_safe(self) -> None:
        self.assertEqual(translate.translate(""), "")
        self.assertEqual(translate.translate(None), "")

    def test_original_is_never_lost(self) -> None:
        item = {"title": HEADLINES[0], "tone": "negative", "link": "x"}

        localized = translate.localize(item)

        self.assertEqual(localized["title_original"], HEADLINES[0])
        self.assertEqual(localized["link"], "x")
        self.assertTrue(localized["title_tr"])
        self.assertTrue(localized["label"])

    def test_turkish_capital_i(self) -> None:
        self.assertEqual(translate.capitalize("inflows"), "İnflows")


@unittest.skipUnless(NODE, "node bulunamadı")
class TranslateParityTest(unittest.TestCase):
    """İki motor aynı başlığı aynı çevirmeli."""

    def test_all_headlines_match(self) -> None:
        titles = HEADLINES + REAL_HEADLINES
        js = run({
            "mode": "translate",
            "titles": titles,
            "tone": "",
        })

        self.assertEqual(len(js["results"]), len(titles))

        for headline, produced in zip(titles, js["results"]):
            tag = translate.label(headline)

            self.assertEqual(tag["text"], produced["label"], headline)
            self.assertEqual(tag["tone"], produced["tone"], headline)
            self.assertEqual(
                tag["assets"],
                produced["assets"],
                headline,
            )
            self.assertEqual(
                translate.translate(headline),
                produced["translated"],
                headline,
            )
            self.assertEqual(
                translate.gloss(headline),
                produced["glossed"],
                headline,
            )


if __name__ == "__main__":
    unittest.main()
