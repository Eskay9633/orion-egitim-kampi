"""Deney evreni · M01 gecikmiş ve sırası bozulmuş olaylar (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M01).

Motor bir olayın sürüm günlüğünü sırayla kurar: güncelleme 1 ilk duyuru, sonrakiler saat/gün değişikliği, iptal ya da iptalin
kaldırılması. Her mesaj olayın o sürümdeki TAM durumunu taşır. Mesajlar telefona karışık sırayla, bazen kopya olarak ulaşır.
Orion geçerli durumu ulaşma sırasından değil sürüm numarasından kurar: eski numaralı mesaj (içinde "iptal" yazsa da) yeni
durumu değiştirmez; eksik ara sürüm varsa en yenisi geçerlidir; aynı numaralı iki farklı mesajda kesin cevap zorlanmaz.
Aynı günlük dört teslim sırasıyla dört konuşma verir (tek ikiz grubu); nihai durum sıradan bağımsızdır. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek, ek_yaz
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

GUN = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma")
OLAY = (("meclis toplantısı", "belediye"), ("veli toplantısı", "okul"), ("kooperatif genel kurulu", "kooperatif"),
        ("aşı günü", "sağlık ocağı"), ("su kesintisi bilgilendirmesi", "su idaresi"))
GORUNUM = ("sirali", "karisik", "gecikmeli", "celiski")
N_SIRA = 1  # ilçe başına olay (× 4 görünüm)


def _saat(s: int) -> str:
    return f"{s:02d}.00"


def durum_yazi(d: dict) -> str:
    if d["iptal"]:
        return "iptal"
    return f"{d['gun']} {ek(_saat(d['saat']), 'DA')}"


def gunluk(g: random.Random) -> list[dict]:
    """Sürüm günlüğü: her kayıt tam durum (gün, saat, iptal) ve ne değiştiği"""
    d = {"gun": g.choice(GUN), "saat": g.choice([9, 10, 11, 14, 15]), "iptal": False, "ne": "ilk duyuru"}
    out = [dict(d, v=1)]
    turler = g.choice([["saat", "iptal", "geri"], ["gun", "saat", "iptal"], ["iptal", "geri", "saat"],
                       ["saat", "gun", "iptal"]])
    for i, t in enumerate(turler, 2):
        d = dict(d)
        if t == "saat":
            d["saat"] = g.choice([s for s in (9, 10, 11, 13, 14, 15, 16) if s != d["saat"]])
            d["ne"] = "saat değişti"
        elif t == "gun":
            d["gun"] = g.choice([x for x in GUN if x != d["gun"]])
            d["ne"] = "gün değişti"
        elif t == "iptal":
            d["iptal"], d["ne"] = True, "iptal edildi"
        else:  # geri: iptal kaldırıldı, yeni saatle
            d["iptal"], d["saat"], d["ne"] = False, g.choice([s for s in (10, 13, 16) if s != d["saat"]]), "iptal kaldırıldı"
        out.append(dict(d, v=i))
    return out


def mesaj(e: dict, olay: str) -> str:
    if e["iptal"]:
        return f"Güncelleme {e['v']}: {olay} iptal edildi."
    if e["ne"] == "iptal kaldırıldı":
        return f"Güncelleme {e['v']}: iptal kaldırıldı, {olay} {e['gun']} {ek(_saat(e['saat']), 'DA')} yapılacak."
    return f"Güncelleme {e['v']}: {olay} {e['gun']} {ek(_saat(e['saat']), 'DA')}."


def sira(g: random.Random, n: int, gorunum: str) -> list[int]:
    idx = list(range(n))
    if gorunum == "sirali":
        return idx
    if gorunum == "gecikmeli":  # bir eski mesaj en sona kalır (en yeniden sonra gelir)
        geri = g.randrange(1, n - 1)
        return [i for i in idx if i != geri] + [geri]
    while True:
        g.shuffle(idx)
        if idx != sorted(idx) and idx[0] != n - 1:
            return idx


def kur(seen: list[dict]) -> dict | None:
    """Görülen mesajlardan geçerli durum: en büyük sürüm; o sürümde iki farklı içerik varsa None (çelişki)"""
    top = max(e["v"] for e in seen)
    adaylar = {durum_yazi(e) for e in seen if e["v"] == top}
    return None if len(adaylar) > 1 else next(e for e in seen if e["v"] == top)


def konusma(w: dict, gorunum: str) -> list[tuple[str, str]]:
    g = random.Random(f"{w['tohum']}-{gorunum}")
    kayit = w["kayit"]
    order = [kayit[i] for i in sira(g, len(kayit), gorunum)]
    if gorunum == "celiski":  # en yeni sürümün yanında aynı numarayla farklı bir mesaj
        son = kayit[-1]
        sahte = dict(son, iptal=not son["iptal"], ne="iptal edildi" if not son["iptal"] else "saat değişti")
        order = order + [sahte]
    seen, turns = [], []
    for j, e in enumerate(order):
        seen.append(e)
        q = f"Yeni mesaj: \"{mesaj(e, w['olay'])}\" " + ("Ajandama ne yazayım?" if j == 0 else "Şimdi hangisi geçerli?")
        top = kur(seen)
        en_yeni = max(x["v"] for x in seen)
        if top is None:
            a = (f"Aynı güncelleme {en_yeni} numarasıyla iki farklı mesaj var: biri \"{durum_yazi(kayit[-1])}\", öteki "
                 f"\"{durum_yazi(e)}\" diyor. Hangisinin doğru olduğu belli değil; {w['kurum']}{ek_yaz(w['kurum'], '(y)A')} sorup teyit "
                 f"etmek gerekir.")
        elif e["v"] < en_yeni:
            a = (f"Bu mesaj güncelleme {e['v']}; elimdeki en yeni güncelleme {en_yeni}. Eski mesaj geç geldi, durumu "
                 f"değiştirmiyor. Geçerli: {durum_yazi(top)}.")
        else:
            eksik = [v for v in range(1, en_yeni) if v not in {x["v"] for x in seen}]
            a = f"Geçerli olan güncelleme {en_yeni}: {durum_yazi(top)}."
            if top["iptal"]:
                a += " Ajandada iptal olarak işaretle."
            if eksik:
                a += f" Güncelleme {', '.join(map(str, eksik))} henüz gelmedi, ama daha yeni olan bu."
        turns.append((q, a))
    return turns


def dunya(o: Ortam) -> dict:
    g = o.g
    olay, kurum = g.choice(OLAY)
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
            "olay": olay, "kurum": kurum, "kayit": gunluk(g), "tohum": g.random()}


def bilgi(w: dict) -> str:
    return (f"{w['ad']}. {w['kasaba']} {w['kurum']}: {w['olay']}. Mesajlarda güncelleme numarası var, büyük numara daha "
            f"yenidir; her mesaj o anki durumu baştan yazar. Mesajlar telefona karışık sırayla gelebilir.")


def sira_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for gr in GORUNUM:
        r = _row(bilgi(w), konusma(w, gr), "deney-sira")
        if not r:
            return []
        r["deney"] = f"sira/{gr}"
        r["sira"] = {"nihai": durum_yazi(w["kayit"][-1]), "gorunum": gr}
        rows.append(r)
    return rows


def sira_rows(d: dict, n: int = N_SIRA) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-sira"))
    out = []
    for _ in range(n):
        c = sira_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_sira")
    return out


def sira_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-sira-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in sira_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-sira", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
