"""Deney evreni · İ04 kurumsal başvuru: bekleme sırası, açılan kontenjan, vazgeçen kişi, geçici belge (ETKİN DEVİR 3. adım,
2026-12-30; 02 belgesi İ04).

Kurgu kasaba kursu. Kontenjan dolu; bekleme listesi sıralı. Olaylar gün gün işler: vazgeçen kayıtlı kişinin yeri sıradaki
uygun kişiye geçer; belgesi eksik kişi atlanır ama yalnız "geçici belge hakkı" varsa (belge son günü geçmemişse) yer alır;
listeden çekilen kişi sırayı bir öne kaydırır; ek kontenjan açılırsa sıradan o kadar kişi girer. Motor sırayı ve yerleşenleri
olay olay hesaplar; Orion kullanıcının sırasını ve neden değiştiğini söyler, kesinleşmeyen yeri "kesin" demez.
Göreli zaman: "yarından sonra" gibi sözler Bilgi'deki bugüne göre çözülür. Dört koşul tek ikiz grubunda. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

KURS = ("yüzme kursu", "bilgisayar kursu", "resim atölyesi", "arıcılık kursu", "ilk yardım kursu")
GUN = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma")
KOSUL = ("vazgecen", "belge_eksik", "gecici_hak", "ek_kontenjan")
N_BASVURU = 1


def isle(liste: list[str], belge: dict, olaylar: list[tuple]) -> tuple[list[str], list[str], list[str]]:
    """Bekleme listesini olay olay işler → (yer alanlar, kalan sıra, atlananlar).
    Olaylar: ("vazgec", n) kayıtlıdan n kişi çıkar = n yer açılır; ("cekil", ad) listeden çıkar; ("ek", n) n yer açılır.
    Yer açılınca sıradaki ilk UYGUN kişi alınır: belge[ad] in {"tam", "gecici"}; eksik olan atlanır ama sırasını kaybetmez."""
    sira, yer, atla = list(liste), [], []
    for tur, x in olaylar:
        if tur == "cekil":
            sira.remove(x)
            continue
        for _ in range(x):
            aday = next((k for k in sira if belge.get(k) in ("tam", "gecici")), None)
            if aday is None:
                break
            for k in sira[:sira.index(aday)]:
                if k not in atla:
                    atla.append(k)
            sira.remove(aday)
            yer.append(aday)
    return yer, sira, atla


YEDEK = ("Defne", "Kaan", "Sevgi", "Umut", "Yaren", "Barış")  # ilçede yeterli kişi yoksa


def farkli_adlar(o: Ortam, g: random.Random, n: int) -> list[str]:
    havuz = list(dict.fromkeys(k.split()[0] for k in o.kisiler))
    havuz += [y for y in YEDEK if y not in havuz]
    return g.sample(havuz, n)


def dunya(o: Ortam, g: random.Random) -> dict:
    adlar = farkli_adlar(o, g, 5)
    sen = adlar[2]  # kullanıcı listede 3. sırada
    return {"kurs": g.choice(KURS), "liste": adlar, "sen": sen, "bugun": g.randrange(0, 2),
            "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E)}


def kosullu(w: dict, k: str) -> dict:
    L = w["liste"]
    belge = {a: "tam" for a in L}
    if k == "vazgecen":
        ol = [("vazgec", 1), ("cekil", L[1])]
    elif k == "belge_eksik":
        belge[L[0]] = "eksik"
        ol = [("vazgec", 1)]
    elif k == "gecici_hak":
        belge[L[0]] = "eksik"
        belge[w["sen"]] = "gecici"
        belge[L[1]] = "eksik"
        ol = [("vazgec", 1)]
    else:
        ol = [("ek", 3)]
    return dict(w, kosul=k, belge=belge, olaylar=ol)


def _sira(w: dict, sira: list[str]) -> int:
    return sira.index(w["sen"]) + 1


def bilgi(w: dict) -> str:
    b = w["bugun"]
    gun = lambda i: GUN[min(i, 4)]
    eks = [a for a in w["liste"] if w["belge"][a] == "eksik"]
    gec = [a for a in w["liste"] if w["belge"][a] == "gecici"]
    bel = " ".join(x for x in [f"Belgesi eksik: {', '.join(eks)}." if eks else "",
                               f"Geçici belge hakkı: {', '.join(gec)}." if gec else "",
                               "Öbürlerinin belgesi tam." if eks or gec else "Herkesin belgesi tam."] if x)
    ol = []
    for tur, x in w["olaylar"]:
        if tur == "vazgec":
            ol.append(f"{gun(b + 1)} kayıtlı {x} kişi ayrılacak")
        elif tur == "cekil":
            ol.append(f"{gun(b + 2)} {x} listeden çekilecek")
        else:
            ol.append(f"{gun(b + 1)} {x} ek kontenjan açılacak")
    return (f"{w['ad']}. {w['kurs'].capitalize()} dolu. Bugün {gun(b)}. Bekleme listesi sırayla: {', '.join(w['liste'])}. "
            f"Sen {w['sen']}. {bel} Eksik belgeli atlanır, sırası korunur. Bildirilen: {'; '.join(ol)}.")


def konusma(w: dict) -> list[tuple[str, str]]:
    b = w["bugun"]
    t = [("Bekleme listesinde kaçıncıyım?", f"Şu an listede {_sira(w, w['liste'])}. kişisin; önünde "
          f"{w['liste'][0]} ve {w['liste'][1]} var.")]
    ilk = w["olaylar"][:1]
    yer1, sira1, atla1 = isle(w["liste"], w["belge"], ilk)
    yarin = "Yarın" if True else ""
    tur, x = ilk[0]
    acilan = f"kayıtlı {x} kişi ayrılıyor, {x} yer açılıyor" if tur == "vazgec" else f"{x} ek kontenjan açılıyor"
    if w["sen"] in yer1:
        neden = ""
        if atla1:
            cok = len(atla1) > 1
            neden = (f" {' ve '.join(atla1)} önünde ama {'belgeleri' if cok else 'belgesi'} eksik olduğu için atlanıyor; "
                     f"{'sıraları' if cok else 'sırası'} korunuyor. Senin "
                     f"{'geçici belge hakkın' if w['belge'][w['sen']] == 'gecici' else 'belgen'} olduğu için yer sana geçiyor.")
        elif len(yer1) > 1:
            neden = f" Önündeki {', '.join(k for k in yer1 if k != w['sen'])} ve sen yer alıyorsunuz."
        t.append((f"{yarin} ne değişiyor?", f"{GUN[b + 1].capitalize()} {acilan}. Yer sana da çıkıyor.{neden}" if len(yer1) > 1 else f"{GUN[b + 1].capitalize()} {acilan}. Yer sana çıkıyor.{neden}"))
        if w["belge"][w["sen"]] == "gecici":
            t.append(("Yani kaydım kesin mi?",
                      "Geçici belge hakkıyla yer aldın; asıl belgeyi verene kadar kayıt kesinleşmiş sayılmaz."))
        else:
            t.append(("Yani kaydım kesin mi?", "Evet, belgen tam ve yer sana geçti; kaydın kesinleşti."))
        return t
    alan = ", ".join(yer1)
    atl = (f" {' ve '.join(atla1)} belgesi eksik olduğu için atlanıyor ama sırası korunuyor." if atla1 else "")
    t.append((f"{yarin} ne değişiyor?",
              f"{GUN[b + 1].capitalize()} {acilan}; yer {ek(alan, '(y)A')} geçiyor.{atl} Sen listede {_sira(w, sira1)}. kişi oluyorsun, "
              f"henüz yer yok."))
    cek = next((x for tur, x in w["olaylar"] if tur == "cekil"), None)
    if cek is None:
        a0 = atla1[0]
        belge2 = dict(w["belge"], **{a0: "tam"})
        yer2, _, _ = isle(sira1, belge2, [("vazgec", 1)])
        t.append((f"{a0} belgesini tamamlarsa ve bir yer daha açılırsa kime çıkar?",
                  f"{ek(yer2[-1], '(y)A')} çıkar: {a0} atlanınca sırasını kaybetmedi, belgesi tamamlanınca senin önünde yine o var. "
                  f"Sen ondan sonra açılan yeri beklersin."))
        return t
    yer2, sira2, _ = isle(w["liste"], w["belge"], w["olaylar"])
    t.append((f"Yarından sonra {cek} listeden çekiliyor. Ne olur?",
              f"{GUN[b + 2].capitalize()} {cek} çekilince sıran bir öne geçer: listede {_sira(w, sira2)}. kişi olursun. Çekilme "
              f"yer açmaz; yer ancak kayıtlı biri vazgeçerse ya da kontenjan artarsa açılır."))
    return t


def basvuru_ikiz(o: Ortam) -> list[dict]:
    taban = dunya(o, o.g)
    rows = []
    for k in KOSUL:
        w = kosullu(taban, k)
        r = _row(bilgi(w), konusma(w), "deney-basvuru")
        if not r:
            return []
        r["deney"] = f"basvuru/{k}"
        rows.append(r)
    return rows


def basvuru_rows(d: dict, n: int = N_BASVURU) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-basvuru"))
    out = []
    for _ in range(n):
        c = basvuru_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_basvuru")
    return out


def basvuru_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-basvuru-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in basvuru_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-basvuru", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
