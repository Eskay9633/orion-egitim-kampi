"""Yalnız cevaba kayıp (sahibin onayı 2026-12-30, çoklu denetim: ezber açığının kök nedeni).

Diyalog metni "Kullanıcı: …\\nOrion: …" biçimindedir; Bilgi/Hafıza satırları ve kullanıcı sözü baştadır.
Model önceden bütün belirteçleri tahmin ediyordu: kasabanın Bilgi satırını da ezberliyordu. Bundan sonra
yalnız "Orion:" sonrasındaki cevap belirteçleri (ve metni bitiren EOS) kayba girer.

Belirteçleme DEĞİŞMEZ: metin cevap sınırlarından parçalara bölünür, parçaların ön-belirteç dizisi bütün
metninkiyle aynı değilse o metin eski usulle (her belirteç kayıpta) yazılır ve sayılır.
"""
import os
import re

USER_MARK = "Kullanıcı: "
BOT_MARK = "Orion:"
_ANS = re.compile(r"(?:^|(?<=\n))Orion:")
_USR = re.compile(r"\n(?=Kullanıcı: )")


def acik() -> bool:
    return os.environ.get("ORION_CEVAP_KAYBI", "1") != "0"


def parcala(text: str) -> list[tuple[str, bool]]:
    """Metni (parça, cevap mı) dizisine böler; cevap "Orion:" işaretinden sonra başlar, bir sonraki
    "\\nKullanıcı: " satırından önce biter. Hiç "Orion:" yoksa tek parça, tamamı kayıpta (düz metin)."""
    if not _ANS.search(text):
        return [(text, True)]
    out: list[tuple[str, bool]] = []
    pos = 0
    for m in _ANS.finditer(text):
        a = m.end()
        if a <= pos:
            continue
        out.append((text[pos:a], False))
        u = _USR.search(text, a)
        b = u.start() if u else len(text)
        out.append((text[a:b], True))
        pos = b
    if pos < len(text):
        out.append((text[pos:], False))
    return [(p, c) for p, c in out if p]


def kodla(bpe, text: str, say: dict | None = None) -> tuple[list[int], list[int]]:
    """(belirteçler, kayıp maskesi 0/1). Belirteçler bpe.encode(text) ile birebir aynıdır."""
    parts = parcala(text)
    if len(parts) == 1:
        ids = bpe.encode(text)
        return ids, [1 if parts[0][1] else 0] * len(ids)
    pre = bpe._pre.findall
    if [c for p, _ in parts for c in pre(p)] != pre(text):
        if say is not None:
            say["sinir_uymadi"] = say.get("sinir_uymadi", 0) + 1
        ids = bpe.encode(text)
        return ids, [1] * len(ids)
    ids: list[int] = []
    mask: list[int] = []
    for p, c in parts:
        e = bpe.encode(p)
        ids.extend(e)
        mask.extend([1 if c else 0] * len(e))
    if say is not None:
        say["cevapli"] = say.get("cevapli", 0) + 1
    return ids, mask
