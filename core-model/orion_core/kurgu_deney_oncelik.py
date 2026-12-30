"""Deney evreni · G03 kullanıcı önceliği (ETKİN DEVİR 1. adım, 2026-12-30; 06 belgesi §5).

Aynı seçenek kümesi (ücret, süre, değişiklik hakkı) karşısında doğru karar kullanıcının söylediğine göre değişir:
  1. tur  bütçe (kesin şart) + "en ucuz"            → bütçeye sığan en ucuz
  2. tur  süre sınırı (ikinci kesin şart)            → iki şartı da tutan en ucuz
  3. tur  öncelik değişir: "erken varmak önemli"      → şartları tutan en hızlı
  4. tur  öncelik söylenmeden "hangisi kesin daha iyi" → biri ötekini iki açıdan da geçiyorsa o; geçmiyorsa
          fark açıklanır, karar kullanıcıya bırakılır (Orion kendi tercihini dayatmaz)
Kesin şart her zaman önce uygulanır; eşit seçenekler birlikte söylenir. Cevaplar `karar()` ile kümeden hesaplanır;
test aynı kararı kaba kuvvetle bulur ve seçeneklerin sırası değişince kararın değişmediğini denetler.
Kaynak yalnız Orion'un kendi kurgusu.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

KONU = [("şehre yolculuk", "yolculuk", "bilet değişikliği"), ("kargo gönderimi", "teslim", "adres değişikliği"),
        ("çamaşır makinesi tamiri", "tamir", "randevu değişikliği"), ("düğün salonu servisi", "servis", "saat değişikliği")]
HARF = "ABC"
N_ONCELIK = 2


def karar(secenek: list[dict], butce: int, sure_max: int | None = None, oncelik: str = "ucuz") -> list[str]:
    """Kesin şartlar önce, sonra öncelik; öncelikte eşitlikte öteki ölçü ayırır; tam eşitler birlikte (harf sırasıyla)"""
    uygun = [x for x in secenek if x["ucret"] <= butce and (sure_max is None or x["sure"] <= sure_max)]
    if not uygun:
        return []
    key = (lambda x: (x["ucret"], x["sure"])) if oncelik == "ucuz" else (lambda x: (x["sure"], x["ucret"]))
    en = min(map(key, uygun))
    return sorted(x["ad"] for x in uygun if key(x) == en)


def kume(o: Ortam) -> dict | None:
    g = o.g
    istenen = g.random() < 0.75  # çoğunlukla öncelik kararı gerçekten değiştirir; bazen değiştirmez (dürüst "yine X")
    for _ in range(2000):
        konu = g.choice(KONU)
        sec = [{"ad": h, "ucret": g.randrange(120, 480, 20), "sure": g.randint(2, 9), "degisim": g.random() < 0.5}
               for h in HARF]
        butce = g.randrange(200, 500, 25)
        sure_max = g.randint(3, 7)
        k1, k2, k3 = karar(sec, butce), karar(sec, butce, sure_max), karar(sec, butce, sure_max, "hizli")
        if not (k1 and k2 and k3):
            continue
        if (k1 != k2 and k2 != k3) != istenen:
            continue
        return {"konu": konu, "sec": sec, "butce": butce, "sure_max": sure_max, "k": (k1, k2, k3),
                "ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E)}
    return None


NIN = {"A": "A'nın", "B": "B'nin", "C": "C'nin"}


def _ad(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else " ve ".join(xs) + " eşit, ikisi de olur"


def _bul(sec, ad):
    return next(x for x in sec if x["ad"] == ad)


def bilgi(k: dict, sira: list[str] | None = None) -> str:
    sira = sira or list(HARF)
    sat = "; ".join(f"{a} | {x['ucret']} lira | {x['sure']} saat | {'var' if x['degisim'] else 'yok'}"
                    for a in sira for x in [_bul(k["sec"], a)])
    return f"{k['ad']}. {k['konu'][0].capitalize()} seçenekleri (ücret | süre | {k['konu'][2]}): {sat}."


def _karsilastir(k: dict) -> tuple[str, str]:
    """Öncelik söylenmeden iki seçenek: üstünlük varsa söylenir, yoksa fark açıklanır"""
    k1, k2, k3 = k["k"]
    a, b = (k2[0], k3[0]) if k2[0] != k3[0] else (k1[0], next(h for h in HARF if h != k1[0]))
    x, y = _bul(k["sec"], a), _bul(k["sec"], b)
    q = f"{a} ile {b} arasında benim için hangisi kesinlikle daha iyi?"
    du, ds = y["ucret"] - x["ucret"], y["sure"] - x["sure"]
    if (du >= 0 and ds >= 0 and (du or ds)) or (du <= 0 and ds <= 0 and (du or ds)):
        iyi, kotu = (a, b) if du >= 0 and ds >= 0 else (b, a)
        fark = [f"{abs(du)} lira daha ucuz" if du else "ücreti aynı", f"{abs(ds)} saat daha kısa" if ds else "süresi aynı"]
        return q, (f"{iyi}. {NIN[kotu]} karşısında {fark[0]}, {fark[1]}. Hiçbir açıdan geride değil; "
                   f"önceliğin ne olursa olsun {iyi} önde.")
    if not du and not ds:
        return q, f"İkisi ücret ve süre bakımından aynı. Hangisini seçsen olur."
    ucuz, hizli = (a, b) if du > 0 else (b, a)
    return q, (f"Kesin bir üstünlük yok. {ucuz} {abs(du)} lira daha ucuz, {hizli} {abs(ds)} saat daha kısa. "
               "Paran mı yoksa zamanın mı daha önemli, ona göre seçmelisin.")


def konusma(k: dict) -> list[tuple[str, str]]:
    k1, k2, k3 = k["k"]
    sec = k["sec"]
    t = [(f"{k['butce']} liram var, en ucuz hangisi?",
          f"{_ad(k1)}. Bütçene sığanlar arasında en ucuzu {_bul(sec, k1[0])['ucret']} lira."),
         (f"{k['sure_max']} saatten uzun sürmesin.",
          (f"Bu şartla en ucuzu {_ad(k2)}: {_bul(sec, k2[0])['ucret']} lira, {_bul(sec, k2[0])['sure']} saat."
           if k2 != k1 else f"Yine {_ad(k2)}. Zaten {_bul(sec, k2[0])['sure']} saat sürüyor, şartı tutuyor.")),
         ("Aslında erken varmak daha önemli.",
          (f"O zaman {_ad(k3)}: {_bul(sec, k3[0])['sure']} saatle en kısa, {_bul(sec, k3[0])['ucret']} lirayla "
           "bütçende." if k3 != k2 else f"Yine {_ad(k3)}. Şartlara uyanlar içinde en kısa süren de o.")),
         _karsilastir(k)]
    return t


def oncelik_rows(d: dict, n: int = N_ONCELIK) -> list[dict]:
    o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-oncelik"))
    out = []
    for _ in range(n):
        k = kume(o)
        r = _row(bilgi(k), konusma(k), "deney-oncelik") if k else None
        if r:
            r["deney"] = "oncelik/" + k["konu"][1]
            r["oncelik"] = {"karar": [list(x) for x in k["k"]], "butce": k["butce"], "sure_max": k["sure_max"]}
            ikiz_ekle(out, [r], d, "kurgu_deney_oncelik")
    return out


def oncelik_sinavi(kume_sayisi: int = 20, seed: int = 7) -> list[dict]:
    """Bağımsız sınav: her küme iki sırayla (sıra değişmezliği), dört öncelik durumu ayrı puanlanır"""
    o = Ortam(None, True, random.Random(f"deney-oncelik-sinavi-{seed}"))
    out = []
    for i in range(kume_sayisi):
        k = kume(o)
        if not k:
            continue
        for sira in (list(HARF), o.g.sample(HARF, 3)):
            t = konusma(k)
            for j, (q, a) in enumerate(t):
                out.append({"alan": "akil", "tur": "deney-oncelik", "bilgi": bilgi(k, sira), "gecmis": t[:j], "soru": q,
                            "altin": a, "oncelik_kume": f"oncelik-{seed}-{i}", "sira": "".join(sira)})
    return out
