"""Haber başlıklarını Türkçeleştirir.

İki katman üretir:

1. **Etiket** — başlıkta geçen coin, olay türü ve tonun Türkçe
   özeti ("SOL · kesinti · stake"). Kalıp eşleşmesine dayanır,
   bu yüzden yanılma payı düşüktür.

2. **Çeviri** — başlığın Türkçesi. Önce bilinen başlık kalıpları
   denenir (devrik cümle doğru kurulsun diye), sonra ifade ve
   sözcük sözlüğü uygulanır.

Çeviri sözlük tabanlıdır: her başlıkta kusursuz olmaz. Bu yüzden
orijinal başlık hiç atılmaz. Anlamı taşıyan asıl bilgi etikettir.

Sözlük `web/engine/lexicon.js` içindedir ve bu dosya onu okur:
iki motor için tek kaynak vardır, sapma olamaz.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

LEXICON_PATH = (
    Path(__file__).resolve().parents[1] / "web/engine/lexicon.js"
)


def _load_lexicon(path: Path = LEXICON_PATH) -> dict:
    """Sözlüğü JavaScript dosyasından okur.

    Dosya `root.SBLexicon = { ... };` biçimindedir ve süslü
    parantezler arasındaki bölüm geçerli JSON'dur. Böylece aynı
    sözlük hem tarayıcıda hem burada kullanılır; iki kopya
    tutulmadığı için biri güncellenip diğeri unutulamaz.
    """

    text = path.read_text(encoding="utf-8")

    start = text.index("{", text.index("root.SBLexicon"))

    # Parantezler sayılarak eşleşen kapanış bulunur. Metin
    # içindeki süslü parantezler (kalıplardaki "{1}" gibi)
    # sayıma girmemelidir, bu yüzden dize durumu izlenir.
    depth = 0
    in_string = False
    escaped = False
    end = start

    for index in range(start, len(text)):
        character = text[index]

        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False

            continue

        if character == '"':
            in_string = True
        elif character == "{":
            depth += 1
        elif character == "}":
            depth -= 1

            if depth == 0:
                end = index + 1
                break

    return json.loads(text[start:end])


LEXICON = _load_lexicon()


def _word_pattern(key: str) -> re.Pattern:
    return re.compile(
        r"\b" + re.escape(key) + r"\b",
        re.IGNORECASE,
    )


def detect_assets(title: str) -> list[str]:
    """Başlıkta geçen coinler."""

    found: list[str] = []
    lower = title.lower()

    for name, symbol in LEXICON["assets"].items():
        if symbol in found:
            continue

        if _word_pattern(name).search(lower):
            found.append(symbol)

    return found


def detect_events(title: str) -> list[dict]:
    """Başlıktaki olay türleri."""

    lower = " " + title.lower() + " "

    return [
        event
        for event in LEXICON["events"]
        if any(
            needle.lower() in lower
            for needle in event["any"]
        )
    ]


def label(title: str, base_tone: str = "") -> dict:
    """Etiket: coin + olay + ton."""

    assets = detect_assets(title)
    events = detect_events(title)

    # Haber akışının kendi ton okuması varsa başlangıç noktası
    # odur; olaylar onu güçlendirir ya da çevirir.
    tone = base_tone or "neutral"

    positive = len(
        [event for event in events if event["tone"] == "positive"]
    )

    danger = len(
        [event for event in events if event["tone"] == "danger"]
    )

    if danger > positive:
        tone = "danger"
    elif positive > danger:
        tone = "positive"
    elif danger > 0:
        tone = "danger"

    parts = assets[:3] + [event["tag"] for event in events[:3]]

    return {
        "assets": assets,
        "events": [event["tag"] for event in events],
        "tone": tone,
        "text": " · ".join(parts),
    }


# --------------------------------------------------------------
# Çeviri
# --------------------------------------------------------------


def _apply_table(text: str, table: dict) -> str:
    """Sözlükteki ifadeleri uzundan kısaya doğru uygular."""

    output = text

    for key in sorted(table, key=len, reverse=True):
        target = table[key]

        # Hedef metin işlev olarak verilir: içinde "\\1" gibi bir
        # dizi geçse bile özel anlam kazanmaz.
        output = _word_pattern(key).sub(lambda _match: target, output)

    return output


def gloss(text: str) -> str:
    """Sözlük geçişi.

    Sıra önemlidir: önce çok kelimeli ifadeler (parçalanmasın),
    sonra terimler, en son İngilizce artikel ve edatlar.
    """

    output = _apply_table(text, LEXICON["phrases"])
    output = _apply_table(output, LEXICON["words"])
    output = _apply_table(output, LEXICON["function_words"])

    return tidy(output)


def localize_numbers(text: str) -> str:
    """Sayı ve para birimini Türkçe yazıma çevirir."""

    output = re.sub(
        r"\$\s?([\d.,]+)\s?(billion|milyar)",
        r"\1 milyar dolar",
        text,
        flags=re.IGNORECASE,
    )

    output = re.sub(
        r"\$\s?([\d.,]+)\s?(million|milyon)",
        r"\1 milyon dolar",
        output,
        flags=re.IGNORECASE,
    )

    output = re.sub(r"\$\s?([\d.,]+)", r"\1 dolar", output)
    output = re.sub(r"([\d.,]+)\s?%", r"%\1", output)
    output = re.sub(r"%(\d+)\.(\d)", r"%\1,\2", output)

    return output


def tidy(text: str) -> str:
    output = localize_numbers(text)
    output = re.sub(r"\s+", " ", output)
    output = re.sub(r"\s+([,.;:!?])", r"\1", output)

    return output.strip()


def capitalize(text: str) -> str:
    """Türkçe baş harf: "i" harfinin büyüğü "İ"dir."""

    if not text:
        return text

    first = text[0]
    upper = "İ" if first == "i" else first.upper()

    return upper + text[1:]


def translate(title: str) -> str:
    """Başlığı Türkçeye çevirir.

    Önce bilinen başlık kalıpları denenir: İngilizce
    "X plans to Y" yapısı Türkçede "X, Y planlıyor" olur ve
    sözcük sözlüğü bunu tek başına kuramaz. Kalıp tutmazsa
    doğrudan sözlük geçişi uygulanır.
    """

    source = tidy(str(title or ""))

    if not source:
        return ""

    for rule in LEXICON["patterns"]:
        found = re.search(rule["match"], source, re.IGNORECASE)

        if not found:
            continue

        built = re.sub(
            r"\{(\d)\}",
            lambda match: gloss(found.group(int(match.group(1))) or ""),
            rule["build"],
        )

        return capitalize(tidy(built))

    return capitalize(gloss(source))


def localize(item: dict) -> dict:
    """Bir haber öğesini Türkçeleştirir; orijinali korur."""

    if not item or not item.get("title"):
        return item

    tag = label(item["title"], item.get("tone", ""))

    return {
        **item,
        "title_tr": translate(item["title"]),
        "title_original": item["title"],
        "label": tag["text"],
        "label_tone": tag["tone"],
        "assets": tag["assets"],
        "events": tag["events"],
    }
