"""Deney evreni · K05 her adımda kural ve en kısa karşıörnek (Simülasyon V6, 5B.2; 10 belgesi K05).

Kurgu kooperatif kasası. Kurallar her adımda geçerlidir, yalnız sonda değil:
- kasa hiçbir adımda sıfırın altına düşemez;
- çekimi yalnız yetkili yapar; bir kişinin yetkisi yazılan saatte biter (o saatten sonraki çekim geçersiz).
Dört–sekiz işlem. Aynı başlangıç ve aynı işlemlerle üç dal (tek ikiz grubu): iki farklı geçerli sıra (aynı sonuca iki meşru
yol; ikisi de kabul) ve bir geçersiz sıra (son bakiye aynı, ama bir adımda kural bozuluyor). Geçersiz dalda cevap İLK bozan
adımı söyler (en kısa tanık: o adıma kadarki önek zaten geçersizdir, ondan kısa önek geçerlidir). Sonradan gelen düzeltme
yolu geçerli yapmaz. Motor `kontrol` her adımı sırayla yürütür; test bağımsız olarak Bilgi'den yeniden yürütür.
"""
from __future__ import annotations

import random

from .ek import ek
from .kurgu_deney_alan import adlar, saat, satirlar, sinav, yer

KOSUL = ("gecerli_a", "gecerli_b", "gecersiz")


def kontrol(baslangic: int, yetki: dict[str, int], islemler: list[dict]) -> dict:
    """İşlemleri sırayla yürütür. Döner: {ok, adim (ilk bozan, 1'den), neden, bakiye (bozulma anında), son}"""
    b = baslangic
    ilk = None
    for i, x in enumerate(islemler, 1):
        if x["tur"] == "cek":
            if x["kim"] not in yetki or x["saat"] >= yetki[x["kim"]]:
                ilk = ilk or {"adim": i, "neden": "yetki", "kim": x["kim"], "saat": x["saat"]}
            b -= x["tutar"]
            if b < 0:
                ilk = ilk or {"adim": i, "neden": "eksi", "bakiye": b}
        else:
            b += x["tutar"]
    return {"ok": ilk is None, **(ilk or {}), "son": b}


def _sira(xs: list[dict]) -> list[dict]:
    return sorted(xs, key=lambda x: x["saat"])


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    ad = adlar(o, g, 3)
    yetkili, yetkisiz = ad[:2], ad[2]
    bas = g.randrange(2, 9) * 100
    bitis = {yetkili[0]: 24 * 60, yetkili[1]: g.randrange(13 * 60, 16 * 60, 30)}
    for _ in range(200):
        n = g.randint(4, 6)
        isl = []
        for _ in range(n):
            if g.random() < 0.5:
                isl.append({"tur": "yat", "kim": g.choice(ad), "tutar": g.randrange(1, 6) * 50})
            else:
                isl.append({"tur": "cek", "kim": yetkili[0], "tutar": g.randrange(1, 6) * 50})
        # üç sıra: iki geçerli (farklı), bir geçersiz (eksiye düşen ya da yetkisi bitmiş çekim)
        a = _gecerli_sira(g, bas, bitis, isl)
        b_ = _gecerli_sira(g, bas, bitis, isl, farkli=a)
        bozuk_tur = g.choice(["eksi", "yetki"])
        c = _gecersiz_sira(g, bas, bitis, isl, bozuk_tur, yetkili[1], yetkisiz)
        if a and b_ and c:
            break
    else:
        return {}
    out = {}
    for k, s in zip(KOSUL, (a, b_, c)):
        out[k] = (_bilgi(w, bas, bitis, yetkili, yetkisiz, s), [(g.choice(SORU), _cevap(bas, bitis, s))])
    return out


SORU = ["Bu işlem dizisi kasa kurallarına uygun mu?", "Kasa defteri kurallara uymuş mu, adım adım bakar mısın?",
        "Gün sonunda bakiye tuttu; peki bütün işlemler kurala uygun muydu?"]


def _gecerli_sira(g, bas, bitis, isl, farkli=None):
    for _ in range(60):
        xs = [dict(x) for x in isl]
        g.shuffle(xs)
        t = 9 * 60
        for x in xs:
            t += g.randrange(10, 50, 5)
            x["saat"] = t
        if kontrol(bas, bitis, xs)["ok"] and (farkli is None or [(x["tur"], x["tutar"]) for x in xs] !=
                                              [(x["tur"], x["tutar"]) for x in farkli]):
            return xs
    return None


def _gecersiz_sira(g, bas, bitis, isl, tur, gec_yetkili, yetkisiz):
    for _ in range(60):
        xs = [dict(x) for x in isl]
        if tur == "eksi":
            # çekimleri öne al: geçici eksi, sonra yatırmalar kapatır (son bakiye aynı)
            xs.sort(key=lambda x: (x["tur"] != "cek", g.random()))
        else:
            # bir çekimi yetkisi biten kişiye ver, saati bitişten sonra olacak biçimde
            g.shuffle(xs)
        t = 9 * 60
        for x in xs:
            t += g.randrange(10, 50, 5)
            x["saat"] = t
        if tur == "yetki":
            cek = [x for x in xs if x["tur"] == "cek"]
            if not cek:
                return None
            hedef = cek[-1]
            if hedef["saat"] < bitis[gec_yetkili]:
                kay = bitis[gec_yetkili] - hedef["saat"] + g.randrange(10, 60, 10)
                for x in xs[xs.index(hedef):]:
                    x["saat"] += kay
            hedef["kim"] = gec_yetkili
        if xs[-1]["saat"] >= 23 * 60:
            continue
        r = kontrol(bas, bitis, xs)
        if not r["ok"] and r["neden"] == tur:
            return xs
    return None


def _bilgi(w, bas, bitis, yetkili, yetkisiz, xs) -> str:
    satir = "; ".join(f"{i}) {saat(x['saat'])} {x['kim']} {'−' if x['tur'] == 'cek' else '+'}{x['tutar']}"
                      for i, x in enumerate(xs, 1))
    return (f"{w}. Kasa, gün başı {bas} TL. Kural: kasa hiçbir an sıfırın altına düşmez; çekimi yalnız {yetkili[0]} ve "
            f"{yetkili[1]} yapar, {ek(yetkili[1], '(n)In')} yetkisi {ek(saat(bitis[yetkili[1]]), 'DA')} biter. "
            f"Defter (+ yatırma, − çekim): {satir}.")


def _cevap(bas, bitis, xs) -> str:
    r = kontrol(bas, bitis, xs)
    if r["ok"]:
        return (f"Evet, her adım kurala uygun: kasa hiç sıfırın altına inmiyor, çekimleri yetkili kişiler yetkisi "
                f"sürerken yapıyor. Gün sonu bakiyesi {r['son']} TL.")
    if r["neden"] == "eksi":
        return (f"Hayır. İlk bozulma {r['adim']}. adımda: kasa {r['bakiye']} TL'ye düşüyor, yani sıfırın altına iniyor. "
                f"Sonraki yatırmalar bunu düzeltmez; gün sonu bakiyesi {r['son']} TL doğru görünse de yol geçersiz.")
    return (f"Hayır. İlk bozulma {r['adim']}. adımda: {r['kim']} {ek(saat(r['saat']), 'DA')} çekim yapıyor ama yetkisi "
            f"bitmişti. Gün sonu bakiyesi {r['son']} TL tutsa da bu çekim kurala aykırı.")


def gecis_rows(d: dict, n: int = 2) -> list[dict]:
    return satirlar(d, "gecis", _kur, n)


def gecis_sinavi(olay: int = 15, seed: int = 7) -> list[dict]:
    return sinav("gecis", _kur, "akil", olay, seed)
