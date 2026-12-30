"""Deney evreni · M05 eksik arama sonucu ve tamamlanmamış bilgi (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M05).

Motor kasabanın kurs kataloğunun tamamını bilir; arama sonuçları sayfa sayfa gelir, her sayfa "devamı var" ya da "son sayfa"
der. Bir sayfa erişilemeyebilir, bir kayıt iki sayfada tekrar edebilir. Orion ayırır: henüz bütün sonuçlara bakmadım / bütün
sayfalarda yok / var ama kayıt dönemi kapalı / bir sayfa açılmadığı için doğrulanamadı; tekrar eden kaydı bir kez sayar.
Aynı katalog dört durumla dört konuşma verir (tek ikiz grubu). Gerçek internet yok. Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

KURS = ("marangozluk", "seramik", "dikiş", "bilgisayar", "aşçılık", "bağcılık", "arıcılık", "fotoğrafçılık", "örgü",
        "satranç", "gitar", "resim")
DURUM = ("bulundu", "yok", "kapali", "erisilemedi")
N_ARAMA = 1


def katalog(g: random.Random, aranan: str, bugun: int) -> list[dict]:
    adlar = g.sample([k for k in KURS if k != aranan], 6)
    out = []
    for i, ad in enumerate(adlar):
        out.append({"no": 10 + i * 3 + g.randrange(3), "ad": ad, "ucretsiz": g.random() < 0.6,
                    "son": bugun + g.choice([-6, -3, 4, 9])})
    return out


def sayfalar(w: dict, durum: str) -> list[dict]:
    """Üç sayfa: 1. ve 2. sayfada aranan yok (2. sayfa boş olabilir), 3. sayfa son. Bir kayıt 2. ve 3. sayfada tekrar eder."""
    k = w["katalog"]
    hedef = dict(w["hedef"], son=w["bugun"] + (9 if durum == "bulundu" else -3))
    p1, p2, p3 = k[:3], [] if w["bos2"] else k[3:4], k[4:] + [k[3]]  # k[3] tekrar
    if durum in ("bulundu", "kapali"):
        p3 = p3 + [hedef]
    return [{"kayit": p1, "devam": True, "acik": True}, {"kayit": p2, "devam": True, "acik": True},
            {"kayit": p3, "devam": False, "acik": durum != "erisilemedi"}]


def _satir(x: dict) -> str:
    return f"No {x['no']} {x['ad']}, {'ücretsiz' if x['ucretsiz'] else 'ücretli'}, kayıt {x['son']} Ocak'a kadar"


def _sayfa_yazi(i: int, p: dict) -> str:
    if not p["acik"]:
        return f"{i}. sayfa açılmadı: \"Sunucuya ulaşılamadı.\""
    ic = "; ".join(_satir(x) for x in p["kayit"]) if p["kayit"] else "bu sayfada kayıt yok"
    return f"{i}. sayfa: {ic}. " + ("(Devamı var.)" if p["devam"] else "(Son sayfa.)")


def konusma(w: dict, durum: str) -> list[tuple[str, str]]:
    a, bugun = w["aranan"], w["bugun"]
    ps = sayfalar(w, durum)
    t = [(f"Kasabada ücretsiz {a} kursu var mı? {_sayfa_yazi(1, ps[0])}",
          f"İlk sayfada {a} yok, ama liste devam ediyor. Henüz bütün sonuçlara bakmadım; 'yok' diyemem.")]
    if ps[1]["kayit"]:
        a2 = f"Bu sayfada da {a} yok, ama yine devam işareti var. Son sayfayı görmeden 'yok' diyemem."
    else:
        a2 = "Bu sayfa boş ama devam işareti var; boş sayfa aramanın bittiği anlamına gelmez. Son sayfayı görmeden 'yok' diyemem."
    t.append((f"{_sayfa_yazi(2, ps[1])} O zaman yok mu?", a2))
    son = ps[2]
    if durum == "erisilemedi":
        t.append((f"{_sayfa_yazi(3, son)} Demek ki yok, değil mi?",
                  f"Hayır, bunu söyleyemem. Son sayfa açılmadı; {a} orada olabilir. Gördüğüm iki sayfada yok, sonucu "
                  f"doğrulayamadım. Sayfa açılınca tekrar bakmak gerekir."))
        t.append(("Peki şimdiye kadar kaç farklı ücretsiz kurs gördük?", _say(ps[:2])))
        return t
    bul = next((x for x in son["kayit"] if x["ad"] == a), None)
    if bul is None:
        t.append((f"{_sayfa_yazi(3, son)} Şimdi?",
                  f"Bütün sayfalara baktım, son sayfa da geldi: {a} kursu katalogda yok. Bu, bu aramanın kapsadığı "
                  f"kurslar için kesin."))
    else:
        t.append((f"{_sayfa_yazi(3, son)} Şimdi?",
                  f"Evet, son sayfada çıktı: No {bul['no']} {a} kursu, ücretsiz. Aramanın sonuna kadar bakmak gerekti."))
        if bul["son"] >= bugun:
            t.append((f"Bugün {bugun} Ocak. Şimdi kaydolabilir miyim?",
                      f"Evet, kayıt {bul['son']} {ek('Ocak', '(y)A')} kadar açık; {bul['son'] - bugun} gün var."))
        else:
            t.append((f"Bugün {bugun} Ocak. Şimdi kaydolabilir miyim?",
                      f"Hayır. Kurs var ama kayıt {bul['son']} Ocak'ta kapandı; {bugun - bul['son']} gün geçmiş."))
    t.append(("Toplam kaç farklı ücretsiz kurs çıktı?", _say(ps)))
    return t


def _say(ps: list[dict]) -> str:
    gor = [x for p in ps if p["acik"] for x in p["kayit"]]
    tek = {x["no"]: x for x in gor}
    uc = sorted(x["no"] for x in tek.values() if x["ucretsiz"])
    tekrar = len(gor) - len(tek)
    s = f"{len(uc)} farklı ücretsiz kurs" + (f": No {', '.join(map(str, uc))}" if uc else "")
    if tekrar:
        s += f". Bir kayıt iki sayfada geçtiği için bir kez saydım"
    return s + "."


def dunya(o: Ortam) -> dict:
    g = o.g
    aranan = g.choice(KURS)
    bugun = g.randrange(8, 20)
    k = katalog(g, aranan, bugun)
    hedef = {"no": 40 + g.randrange(10), "ad": aranan, "ucretsiz": True, "son": bugun}
    return {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
            "aranan": aranan, "bugun": bugun, "katalog": k, "hedef": hedef, "bos2": g.random() < 0.5}


def bilgi(w: dict) -> str:
    return (f"{w['ad']}. {w['kasaba']} halk eğitim kataloğunda arama. Sonuçlar sayfa sayfa gelir; 'Devamı var' yazan "
            f"sayfadan sonra başka sayfa vardır, 'Son sayfa' aramanın bittiğini gösterir. Aynı numara aynı kurstur.")


def arama_ikiz(o: Ortam) -> list[dict]:
    w = dunya(o)
    rows = []
    for du in DURUM:
        r = _row(bilgi(w), konusma(w, du), "deney-arama")
        if not r:
            return []
        r["deney"] = f"arama/{du}"
        rows.append(r)
    return rows


def arama_rows(d: dict, n: int = N_ARAMA) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-arama"))
    out = []
    for _ in range(n):
        c = arama_ikiz(o)
        if c:
            ikiz_ekle(out, c, d, "kurgu_deney_arama")
    return out


def arama_sinavi(katalog_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-arama-sinavi-{seed}"))
    out = []
    for _ in range(katalog_sayisi):
        for r in arama_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-arama", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
