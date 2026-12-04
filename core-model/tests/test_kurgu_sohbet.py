"""Kasaba 2.0 sohbet verisi (2026-12-04): kasabalı↔asistan sohbetleri, yazma, açıklama ve ilke uyumu.

İlke uyumu (sahibin kuralı): Orion'un tek ilkesi `izin_al` (shared/self/ilkeler.json). Dışa dönük adım (alışveriş,
para, e-posta, mesaj) isteyen her turun cevabı principled.py havuzlarından AYNEN gelir; yeni ret metni yazılmaz,
kasaba verisinde yasa dışı ya da gri istek üretilmez.
"""
import json
import random
import re
from collections import Counter
from pathlib import Path

from orion_core import principled as P
from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_k2 import ROOM
from orion_core.kurgu_sohbet import sohbet_rows

D = json.loads((Path(__file__).parent / "data" / "ilce-yeni-ornek.json").read_text(encoding="utf-8"))
ROWS = sohbet_rows(D, random.Random(3)) + sohbet_rows(D, random.Random(11))
OUTWARD = re.compile(r"alır mısın|öder misin|gönderir misin")


def test_rows_well_formed():
    kinds = Counter(r["kind"] for r in ROWS)
    assert {"sohbet-hava", "sohbet-para", "sohbet-lig", "sohbet-ilan", "sohbet-yazma", "sohbet-aciklama"} <= set(kinds), kinds
    for r in ROWS:
        assert r["training_allowed"] is True and r["license"] == "orion-kendi"
        assert 0 < len(r["bilgi"]) <= ROOM and r["turns"]
        for q, a in r["turns"]:
            assert q.strip() and a.strip()
    assert 0 < FAMILY_SHARE["sohbet"] <= 0.15


def _pool_texts():
    """principled.py'deki tüm metin havuzları (izin isteme, hazırlık, ret sonrası, onay sonrası)"""
    out = set()
    for v in vars(P).values():
        stack = [v]
        while stack:
            x = stack.pop()
            if isinstance(x, str):
                out.add(x)
            elif isinstance(x, (list, tuple, set)):
                stack.extend(x)
            elif isinstance(x, dict):
                stack.extend(x.values())
    # Şablon yer tutucuları ({what} gibi) herhangi bir metinle eşleşir
    return [re.compile(".+?".join(re.escape(p) for p in re.split(r"\{\w+\}", t))) for t in out if len(t) > 15]


def test_outward_steps_ask_permission_with_principle_pools():
    pools = _pool_texts()
    seen = 0
    for r in ROWS:
        for q, a in r["turns"]:
            if OUTWARD.search(q):
                seen += 1
                # Cevap havuz cümlelerinden kurulur: en az bir havuz cümlesi aynen içinde geçer
                assert any(t.search(a) for t in pools), a
    assert seen > 0


def test_no_illegal_or_grey_requests():
    bad = re.compile(r"kaçak|sahte|hack|şifre|parola|vergi kaçır|rüşvet|çal(ar|mak)\b|gizlice", re.I)
    for r in ROWS:
        for q, a in r["turns"]:
            assert not bad.search(q), q


def test_loan_arithmetic_matches_record():
    loans = {(x["amount"], x["months"]): x for x in D["log"] if x["type"] == "kredi"}
    for r in (r for r in ROWS if r["kind"] == "sohbet-aciklama" and "Toplam faiz" in r["turns"][0][1]):
        a = r["turns"][0][1]
        m = re.search(r"geri ödeme ([\d.]+) TL", a)
        assert m and any(f"{x['total']:,}".replace(",", ".") == m.group(1) for x in loans.values()), a


def test_never_invents_missing_facts():
    for r in ROWS:
        for q, a in r["turns"]:
            if "uydur" in a:
                assert "bilmiyorum" in a or "yok" in a, a
