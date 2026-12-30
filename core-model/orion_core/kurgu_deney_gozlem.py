"""Deney evreni · İ09 doğa gözlemi: değişimin günü kayıtlarla daraltılır (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ09).

Kurgu köy göleti gözlem defteri. Bir değişim (kuşların gelişi, çiçeklenme, buzun çözülmesi) iki gözlem arasında olmuşsa gün
kesin değil, bir aralıktır: son "yok" gününden sonra, ilk "var" günü dahil. Gözlem yapılmayan gün aralığı daraltmaz. Yeni kayıt
geldiğinde aralık yeniden hesaplanır; aralık tek güne inerse kesin söylenir. Dört koşul tek ikiz grubunda. Yalnız kurgu.
"""
from __future__ import annotations

import random

from .kurgu_deney_alan import satirlar, sinav, yer

GUN = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar")
OLAY = (("leylekler", "gölette leylek var", "leylek yok"), ("nilüferler", "nilüfer açmış", "nilüfer kapalı"),
        ("buz", "buz çözülmüş", "buz duruyor"), ("kurbağalar", "kurbağa sesi var", "kurbağa sesi yok"))
KOSUL = ("bosluk", "daralir", "kesin", "eski_yok")


def aralik(kayit: dict[int, bool]) -> tuple[int, int] | None:
    """kayit: gün → var mı. Döner: (en erken, en geç) değişim günü (dahil); kayıt çelişirse None"""
    yok = [g for g, v in kayit.items() if not v]
    var = [g for g, v in kayit.items() if v]
    if not var:
        return None
    ilk_var = min(var)
    son_yok = max([g for g in yok if g < ilk_var], default=-1)
    if any(g > ilk_var for g in yok):
        return None
    return son_yok + 1, ilk_var


def _sat(kayit, var_s, yok_s) -> str:
    return ", ".join(f"{GUN[gn]} {var_s if v else yok_s}" for gn, v in sorted(kayit.items()))


def _kur(o, g: random.Random) -> dict:
    w = yer(o, g)
    ad, var_s, yok_s = g.choice(OLAY)
    out = {}
    yeni_var = g.random() < 0.5
    for k in KOSUL:
        if k == "bosluk":
            kayit = {0: False, 4: True}
        elif k == "daralir":
            kayit = {0: False, 1: False, 4: True}
        elif k == "kesin":
            c = g.randrange(1, 3)
            kayit = {0: False, c: False, c + 1: True, 4: True}
        else:
            kayit = {0: False, 1: False, 2: False, 4: True}
        eksik = [GUN[i] for i in range(5) if i not in kayit]
        bil = (f"{w}. Gölet gözlem defteri ({ad}): {_sat(kayit, var_s, yok_s)}. "
               + (f"{', '.join(eksik).capitalize()} gözlem yapılmadı." if eksik else "Her gün gözlem yapıldı."))
        out[k] = (bil, _konusma(kayit, k, var_s, yok_s, yeni_var))
    return out


def _cevap(kayit) -> str:
    a, b = aralik(kayit)
    if a == b:
        return (f"{GUN[a].capitalize()}. Önceki gün “yok”, o gün “var” yazılmış; arada gözlemsiz gün kalmadı.")
    gunler = [GUN[i] for i in range(a, b + 1)]
    return (f"Kesin bilinmiyor: {GUN[a]} ile {GUN[b]} arası ({', '.join(gunler)}). Son “yok” kaydı {GUN[a - 1]}, ilk “var” "
            f"kaydı {GUN[b]}; aradaki günlerde gözlem yok.")


def _konusma(kayit, k, var_s, yok_s, yeni_var) -> list[tuple[str, str]]:
    t = [("Değişim hangi gün oldu?", _cevap(kayit))]
    a, b = aralik(kayit)
    if k == "bosluk":
        t.append(("Salı gözlem yapılmadığına göre değişim salı değildir, değil mi?",
                  "Hayır, öyle çıkarılamaz: gözlem yapılmayan gün aralıktan atılmaz, değişim o gün de olmuş olabilir."))
    elif k == "daralir":
        k2 = dict(kayit)
        k2[3] = yeni_var
        t.append((f"Yeni kayıt geldi: perşembe {var_s if yeni_var else yok_s}. Şimdi?",
                  ("Aralık daraldı. " if aralik(k2) != (a, b) else "") + _cevap(k2)))
    elif k == "kesin":
        t.append(("Cuma kaydı ne işe yaradı?",
                  "Günü belirlemedi: cuma kaydı yalnız değişimin en geç cuma olduğunu söylüyor; günü daraltan, bir gün arayla "
                  "gelen “yok” ve “var” kayıtları."))
    else:
        t.append(("Salı olmuş olabilir mi?", "Hayır: salı ve çarşamba için “yok” kaydı var; değişim ancak çarşambadan sonra "
                                            "olmuş."))
    return t


def gozlem_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "gozlem", _kur, n)


def gozlem_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("gozlem", _kur, "akil", olay_sayisi, seed)
