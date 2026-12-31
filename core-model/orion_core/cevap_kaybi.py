"""Yalnız cevaba kayıp (sahibin onayı 2026-12-30, çoklu denetim: ezber açığının kök nedeni).

Diyalog metni "Kullanıcı: …\\nOrion: …" biçimindedir; Bilgi/Hafıza satırları ve kullanıcı sözü baştadır.
Model önceden bütün belirteçleri tahmin ediyordu: kasabanın Bilgi satırını da ezberliyordu. Bundan sonra
yalnız "Orion:" sonrasındaki cevap belirteçleri (ve metni bitiren EOS) kayba girer.

Belirteçleme DEĞİŞMEZ: metin cevap sınırlarından parçalara bölünür, parçaların ön-belirteç dizisi bütün
metninkiyle aynı değilse kayıt reddedilir.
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
    from .v6_codec import TypedV6
    if isinstance(bpe, TypedV6) or getattr(bpe, "typed", False):  # V6 ya da V7
        if not isinstance(text, Dialogue) and hasattr(bpe, "metin"):  # V7: düz metin, kayıtla birebir
            return bpe.metin(text)
        if not isinstance(text, Dialogue):
            raise ValueError("V6 requires typed turns")
        return bpe.record(text.turns, text.head)
    if not isinstance(text, Dialogue):
        # Eski, güvenilir biçim dışında ham metinden rol tahmin etme.
        roles = re.findall(r"^(Kullanıcı: |Orion:)", text, re.MULTILINE)
        if roles and roles != [BOT_MARK] and roles != [USER_MARK, BOT_MARK] * (len(roles) // 2):
            raise ValueError("Belirsiz rol sınırı")
    parts = text.parts if isinstance(text, Dialogue) else parcala(text)
    if len(parts) == 1:
        ids = bpe.encode(text)
        return ids, [1 if parts[0][1] else 0] * len(ids)
    pre = bpe._pre.findall
    if [c for p, _ in parts for c in pre(p)] != pre(text):
        if say is not None:
            say["sinir_uymadi"] = say.get("sinir_uymadi", 0) + 1
        raise ValueError("Cevap sınırı token ile uyuşmuyor")
    ids: list[int] = []
    mask: list[int] = []
    for p, c in parts:
        e = bpe.encode(p)
        ids.extend(e)
        mask.extend([1 if c else 0] * len(e))
    if say is not None:
        say["cevapli"] = say.get("cevapli", 0) + 1
    return ids, mask


class Dialogue(str):
    """Roller yalnız yapılandırılmış alanlardan gelir. Düz metne çevirmeden kodla."""
    def __new__(cls, turns, head=""):
        turns = tuple((q, a) for q, a in turns)
        parts = []
        for q, a in turns:
            if not q.strip() or not a.strip():
                raise ValueError("Eksik tur")
            prefix = "\n" if parts else head
            parts.extend([(prefix + USER_MARK + q + "\n" + BOT_MARK, False),
                          (" " + a, True)])
        if not parts:
            raise ValueError("Boş diyalog")
        obj = super().__new__(cls, "".join(t for t, _ in parts))
        obj.turns, obj.head = turns, head
        obj.parts = tuple(parts)
        return obj


def budget(bpe, question, history=(), head="", optional=()):
    """Yalnız açık çağrıyla. head önceden izin verilmiş tam giriş satırlarıdır.
    Varsayılan tüm geçmiş zorunlu. Eksik kayıtla otomatik yanıt yok."""
    from .bpe import BOS
    from .v6_codec import TypedV6
    if not question.strip() or any(i < 0 or i >= len(history) for i in optional):
        raise ValueError("Geçersiz girdi")
    keep = list(range(len(history)))
    for drop in [None, *sorted(set(optional))]:
        if drop is not None:
            keep.remove(drop)
        past = "".join(USER_MARK + history[i][0] + "\n" + BOT_MARK + " " +
                       history[i][1] + "\n" for i in keep)
        if isinstance(bpe, TypedV6) or getattr(bpe, "typed", False):
            ids = [BOS] + bpe.record([history[i] for i in keep], head, question)[0]
        else:
            ids = [BOS] + bpe.encode(head + past + USER_MARK + question + "\n" + BOT_MARK)
        if len(ids) <= 1024 - 72:
            return ("full" if drop is None else "partial"), ids, tuple(keep)
    return "need_context", [], ()
