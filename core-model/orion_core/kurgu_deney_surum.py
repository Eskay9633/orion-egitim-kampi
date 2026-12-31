"""Deney evreni · D02 kısmi sürüm güncellemesi (Simülasyon V6, 5B.3; 10 belgesi D02).

M01 (`kurgu_deney_sira`) tam kaydın sıralı güncellemesidir. Burada güncelleme KISMİdir: her düzeltme yalnız yazdığı alanı
değiştirir ve hangi sürümün üstüne yazıldığını söyler. Dört kol tek ikiz grubunda:
- tam: 2. ve 3. sürüm sırayla gelir, ikisi de uygulanır, dokunulmayan alan korunur;
- tekrar: 2. sürüm 3.'ten SONRA bir kez daha gelir; eski olduğu için yeniden uygulanmaz (eski duyuru kaydı ezmez);
- eksik: 2. sürüm hiç gelmez; 3. sürümün alanı uygulanır, öteki alanlar 2.'de değişmiş olabileceği için kesin söylenmez;
- koşullu: 3. sürümdeki değişiklik bir koşula bağlıdır (yağmur); koşul Bilgi'deki hava kaydından okunur.
Motor `uygula` alınan sırayı yürütür; test Bilgi'den bağımsız yeniden yürütür. Etkinlik, yer adları kurgudur.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import saat, satirlar, sinav, yer

KOSUL = ("tam", "tekrar", "eksik", "kosullu")
YERLER = ["meydan", "okul bahçesi", "spor salonu", "kültür evi", "pazar yeri", "park"]
ETKINLIK = ["şenlik", "konser", "kermes", "fidan dağıtımı", "kitap takası", "satranç turnuvası"]
ALAN_AD = {"saat": "saat", "yer": "yer", "ucret": "giriş"}


def uygula(v1: dict, yamalar: dict[int, dict], alinan: list[int], yagmur: bool) -> dict:
    """Döner: {durum: son hâl, bilinmez: alanlar, eksik: kaçan sürümler, tekrar: yok sayılanlar, kosul: atlanan alan}"""
    durum, son, bilinmez, eksik, tekrar, atlanan = dict(v1), 1, set(), [], [], None
    for no in alinan:
        p = yamalar[no]
        if no <= son:
            tekrar.append(no)
            continue
        if p["onceki"] != son:
            eksik += list(range(son + 1, no))
            bilinmez |= set(durum) - set(p["degisim"])
        for alan, deger in p["degisim"].items():
            if p.get("kosul") == alan and not yagmur:
                atlanan = alan
                continue
            durum[alan] = deger
            bilinmez.discard(alan)
        son = no
    return {"durum": durum, "bilinmez": bilinmez, "eksik": eksik, "tekrar": tekrar, "atlanan": atlanan}


def _deger(alan, x) -> str:
    return saat(x) if alan == "saat" else (f"{x} TL" if alan == "ucret" else x)


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    et = g.choice(ETKINLIK)
    y1, y2, y3 = g.sample(YERLER, 3)
    v1 = {"saat": g.randrange(10 * 60, 16 * 60, 30), "yer": y1, "ucret": g.randrange(2, 9) * 5}
    a2, a3 = g.sample(["saat", "yer", "ucret"], 2)
    yeni = {"saat": v1["saat"] + g.choice([-60, -30, 30, 60, 90]), "yer": y2, "ucret": v1["ucret"] + g.choice([-5, 5, 10])}
    yeni3 = {"saat": yeni["saat"] + g.choice([30, 60]) if a2 == "saat" else v1["saat"] + g.choice([-30, 30, 60]),
             "yer": y3, "ucret": (yeni["ucret"] if a2 == "ucret" else v1["ucret"]) + g.choice([-5, 5])}
    yagmur = g.random() < 0.5
    out = {}
    for k in KOSUL:
        a3k = "yer" if k == "kosullu" else a3
        y = {2: {"onceki": 1, "degisim": {a2: yeni[a2]}},
             3: {"onceki": 2, "degisim": {a3k: yeni3[a3k]}, **({"kosul": "yer"} if k == "kosullu" else {})}}
        alinan = {"tam": [2, 3], "tekrar": [2, 3, 2], "eksik": [3], "kosullu": [2, 3]}[k]
        out[k] = (_bilgi(w, et, v1, y, alinan, yagmur, k == "kosullu"),
                  [(f"{et.capitalize()} son hâliyle ne zaman, nerede, giriş kaç lira?", _cevap(v1, y, alinan, yagmur))])
    return out


def _yama_metni(no, p) -> str:
    (alan, x), = p["degisim"].items()
    kos = " (yağmur yağarsa)" if p.get("kosul") else ""
    return f"{no}. sürüm ({p['onceki']}. sürümün üstüne): {ALAN_AD[alan]} {_deger(alan, x)}{kos}"


def _bilgi(w, et, v1, y, alinan, yagmur, kosullu) -> str:
    gelen = "; ".join(_yama_metni(no, y[no]) for no in alinan)
    hava = f" O gün {'yağmur var' if yagmur else 'yağmur yok'}." if kosullu else ""
    return (f"{w}. {et.capitalize()} duyurusu, 1. sürüm: saat {saat(v1['saat'])}, yer {v1['yer']}, giriş {v1['ucret']} TL. "
            f"Düzeltme yalnız yazdığı alanı değiştirir. Gelen düzeltmeler, geliş sırasıyla: {gelen}.{hava}")


def _cevap(v1, y, alinan, yagmur) -> str:
    r = uygula(v1, y, alinan, yagmur)
    d = r["durum"]
    bilinen = [a for a in ("saat", "yer", "ucret") if a not in r["bilinmez"]]
    son = ", ".join(f"{ALAN_AD[a]} {_deger(a, d[a])}" for a in bilinen)
    if r["bilinmez"]:
        kalan = " ve ".join(ALAN_AD[a] for a in ("saat", "yer", "ucret") if a in r["bilinmez"])
        return (f"Kesin olan: {son}. {r['eksik'][0]}. sürüm elime hiç ulaşmadı; {kalan} o sürümde değişmiş olabilir, "
                f"1. sürümdeki değeri son hâl diye söyleyemem. Eksik sürümü duyurandan isteyelim.")
    ek_ = ""
    if r["tekrar"]:
        ek_ = (f" {r['tekrar'][0]}. sürüm sonradan bir kez daha geldi; daha yeni sürüm uygulanmış olduğu için onu yeniden "
               "uygulamadım.")
    if r["atlanan"]:
        ek_ = f" 3. sürümdeki yer değişikliği yağmura bağlıydı; o gün yağmur yok, bu yüzden yer {d['yer']} kalıyor."
    return f"Bütün düzeltmeler işlenince son hâli şu: {son}.{ek_}"


def surum_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "surum", _kur, n)


def surum_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("surum", _kur, "akil", olay, seed)
