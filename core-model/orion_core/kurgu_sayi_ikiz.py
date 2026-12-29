"""Sayı ikizi (2026-12-28, O11 öncesi; O10 karnesinde dürüst ölçünün ikiz açığı için).

Öz sınavın dürüst ölçüsü (`durust.ikiz`) asıl soruyu Bilgi'deki sayıyı değiştirerek tekrar sorar; okumayan beyin eski sayıyı
söyler. Ders aynı kuralı eğitimde de kurar: cevabı yalnız Bilgi'deki bir sayıyı OKUMAKLA çıkan tek turlu satırların bir
kısmına ikiz yazılır. İkizde Bilgi'deki o sayı ve cevaptaki aynı sayı birlikte değişir; başka hiçbir şey değişmez. İkisi
aynı seçim birimidir (`ikiz_id`), biri girerse öteki de girer. Hesaplanan sayı içeren cevap ikize çevrilmez (hesap değişir);
saat, tarih, soruda geçen sayı ve Bilgi'de birden çok geçen sayı değiştirilmez (`durust` ile aynı kural).
"""
from __future__ import annotations

import random

import re

from .durust import _aday_mi, _degistir, _sayilar, _yeni_sayi
from .sinav_salonu import NUM

PAY = 0.15  # uygun satırların ikiz alan payı
# Karşılaştırma ya da eşik içeren soru/cevap: sayı değişince karar da değişebilir (en çok, tutuyor, yeter, geç kalır...);
# bunlara ikiz yazılmaz, yanlış etiket ikizsizlikten pahalıdır.
KIYAS = re.compile(r"\b(en |daha|tutuyor|tutmuyor|tutar|fark|yet|geç|erken|fazla|eksik|çok|az\b|büyük|küçük|yüksek|düşük|üst|alt|aş|"
                   r"kadar|sınır|eşik|kontrast|zirve|lider|sıra|ilk|son |ucuz|pahalı|kazan|kaybet|önde|geride|hangisi|hangi|mi\?|mı\?|mu\?|mü\?|doğru|yanlış)",
                   re.IGNORECASE)
# Bilgi'deki sayılar birbirine bağlıysa (toplam, ortalama, oran) tek sayı değişince belge kendi içinde tutarsızlaşır
TOPLU = re.compile(r"toplam|ortalama|yüzde|oran|%|kalan|bakiye|net ", re.IGNORECASE)
# Atlanan aileler: sayıları bir motorun hesabına ya da zincirine bağlı olanlar (motor, damar, ilişki, lig...) ve zaten ikiz
# kurulanlar (kendi üreticisi ters Bilgi/ters cevapla çift yazar; ikizin ikizi yazılmaz)
ATLA = ("pazar-", "belge-ilac", "motor-", "damar-", "iliski-", "tas-", "hataavi-", "adliye-", "takvim-", "lig-", "siparis-", "olay-",
        "arsiv-", "ters-", "arac-", "sayfa-", "madde-", "kayit-", "akil-", "oz-", "basamak-", "dunya-", "deney-")


def ikiz_satiri(r: dict, g: random.Random) -> dict | None:
    b, t = r.get("bilgi"), r.get("turns") or []
    if not b or len(t) != 1 or "ikiz_id" in r or r.get("block19") or not r.get("training_allowed") \
            or (r.get("kind") or "").startswith(ATLA):
        return None
    q, a = t[0]
    if "İş:" in a or any(op in a for op in "×÷=+−%") or " - " in a:  # hesap/doğrulama: tek sayı değişince sonuç bozulur
        return None
    if KIYAS.search(f"{q} {a}") or TOPLU.search(b):
        return None
    gn, bn = list(dict.fromkeys(_sayilar(a))), _sayilar(b)
    if not gn or any(n not in bn for n in gn):
        return None
    sorulan = set(NUM.findall(q or ""))
    sorulan |= {x.replace(".", "") for x in sorulan}  # "15500" sorulduysa Bilgi'deki "15.500" de sorulmuştur
    aday = [n for n in gn if n not in sorulan and n.replace(".", "") not in sorulan and bn.count(n) == 1 and _aday_mi(n, b)
            and not re.search(rf"[#\w]{re.escape(n)}|{re.escape(n)}[^\W\d]", b)  # kod/renk/ad içindeki sayı değil ("#492DEC", "7A")
            # 2026-12-29 denetim: ekli sayı ("8'de") değişince ek uymuyordu ("12'da", "6'de"); ekli sayıya ikiz yazılmaz
            and not re.search(rf"(?<![\d.]){re.escape(n)}['’]", f"{b} {a}")]
    if not aday:
        return None
    n = g.choice(aday)
    m = _yeni_sayi(n, g, set(NUM.findall(f"{b} {a} {q}")))
    if not m:
        return None
    b2, a2 = _degistir(b, n, m), _degistir(a, n, m)
    if b2 == b or a2 == a or n in _sayilar(a2):
        return None
    es = {**r, "bilgi": b2, "turns": [[q, a2]]}
    for k in ("isaret", "biri"):
        if k in r:
            es[k] = [_degistir(x, n, m) for x in r[k]]
    es["yasakli"] = list(dict.fromkeys(list(r.get("yasakli", [])) + [n]))
    return es


def sayi_ikiz_rows(rows: list[dict], seed: str, pay: float = PAY) -> list[dict]:
    """Uygun satırlardan `pay` kadarına ikiz; asıl satıra da `ikiz_id` yazılır (birlikte seçilsinler)"""
    g = random.Random(f"{seed}-sayi-ikiz")
    out = []
    for i, r in enumerate(rows):
        if g.random() >= pay:
            continue
        es = ikiz_satiri(r, g)
        if es is None:
            continue
        r["ikiz_id"] = es["ikiz_id"] = f"sayi:{seed}:{i}"
        r["ikiz_adet"] = es["ikiz_adet"] = 2
        out.append(es)
    return out
