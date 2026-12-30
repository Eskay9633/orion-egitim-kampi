"""Deney evreni · İ08 bina içi erişim (ETKİN DEVİR 3. adım, 2026-12-30; 02 belgesi İ08).

Kurgu kültür merkezi. Odalar ve aralarındaki geçitler (kapı, merdiven, asansör, rampa) bir çizge; yan yana olmak geçit demek
değildir (aralarında kapı yoksa geçilmez). Tekerlekli sandalyeyle merdiven kullanılmaz. Arızalı asansör ve kapalı rampa çizgeden
düşer. Motor en kısa geçit sayılı yolu bulur (BFS); yol yoksa "ulaşılamaz" der, uydurma geçit açmaz. Dört koşul tek ikiz grubunda.
"""
from __future__ import annotations

import random
from collections import deque

from .ek import ek_yaz
from .kurgu_deney_alan import adlar, satirlar, sinav, yer

KOSUL = ("acik", "asansor_ariza", "ikisi_kapali", "yuruyen")
# (a, b, tür) geçitler; Giriş, Salon, Bahçe zemin; üst oda (UST) birinci kat, yan oda (YAN) rampayla yükseltilmiş
UST = ("Atölye", "Arşiv", "Stüdyo", "Depo")
YAN = ("Kitaplık", "Galeri", "Kafeterya", "Oyunevi")


def gecitler(h: str, k: str) -> tuple:
    return (("Giriş", "Salon", "kapı"), ("Giriş", "Sahanlık", "kapı"), ("Sahanlık", h, "merdiven"),
            ("Salon", h, "asansör"), ("Giriş", "Bahçe", "kapı"), ("Bahçe", k, "rampa"), (k, h, "kapı"))


def yol(gecit, bas: str, hedef: str, sandalye: bool, kapali: set[str]) -> list[tuple[str, str]] | None:
    """[(oda, gelinen geçit türü)] ya da None"""
    kom = {}
    for a, b, t in gecit:
        if t in kapali or (sandalye and t == "merdiven"):
            continue
        kom.setdefault(a, []).append((b, t))
        kom.setdefault(b, []).append((a, t))
    once = {bas: None}
    q = deque([bas])
    while q:
        x = q.popleft()
        if x == hedef:
            break
        for y, t in sorted(kom.get(x, [])):
            if y not in once:
                once[y] = (x, t)
                q.append(y)
    if hedef not in once:
        return None
    out, x = [], hedef
    while once[x]:
        p, t = once[x]
        out.append((x, t))
        x = p
    return list(reversed(out))


def _kur(o, g: random.Random) -> dict:
    a, = adlar(o, g, 1)
    w = yer(o, g)
    h, kt = g.choice(UST), g.choice(YAN)
    GECIT = gecitler(h, kt)
    out = {}
    for k in KOSUL:
        kapali = {"asansor_ariza": {"asansör"}, "ikisi_kapali": {"asansör", "rampa"}}.get(k, set())
        sandalye = k != "yuruyen"
        dur = []
        if "asansör" in kapali:
            dur.append("asansör arızalı")
        if "rampa" in kapali:
            dur.append("rampa kapalı")
        if k == "yuruyen":
            dur.append("asansör arızalı")
            kapali = {"asansör"}
        gec = ", ".join(f"{x}–{y} {t}" for x, y, t in GECIT)
        bil = (f"{w}. Merkezin geçitleri: {gec}. Salon ile {kt} bitişik, arada kapı yok. "
               f"Bugün: {', '.join(dur) if dur else 'hepsi açık'}. {a} " +
               ("tekerlekli sandalyeyle geliyor." if sandalye else "yürüyerek geliyor."))
        out[k] = (bil, _konusma(a, sandalye, kapali, GECIT, h, kt))
    return out


def _yaz(y) -> str:
    return " → ".join(f"{t} ile {x}" for x, t in y)


def _konusma(a, sandalye, kapali, GECIT, h, kt) -> list[tuple[str, str]]:
    y = yol(GECIT, "Giriş", h, sandalye, kapali)
    ha, kda = h + ek_yaz(h, "(y)A"), kt + ek_yaz(kt, "(y)A")
    q = f"{a} Girişten {ha} nasıl gider?"
    t = []
    if y is None:
        t.append((q, f"Bugün ulaşamaz. Merdiven sandalyeyle olmaz, asansör arızalı, {kt} yolundaki rampa da kapalı; {ha} "
                     f"giden başka geçit yok."))
        t.append((f"Salondan {kda} geçip oradan gitse?", f"Olmaz: Salon ile {kt} yan yana ama arada kapı yok, yan yana "
                                                    f"olmak geçit demek değil. Oradaki işi zemin kata almak gerekir."))
        return t
    t.append((q, f"Girişten {_yaz(y)}. Toplam {len(y)} geçit."))
    if sandalye and "asansör" in kapali:
        t.append(("Neden merdivenden değil?", "Tekerlekli sandalyeyle merdiven kullanılmaz; asansör de arızalı olduğu için "
                                              f"bahçedeki rampa ve {kt} üzerinden dolaşmak gerekiyor."))
    elif sandalye:
        t.append((f"{kt} üzerinden gitse daha mı iyi?", f"Hayır, o yol daha uzun: bahçe, rampa, {kt}. Asansör açıkken "
                                                 f"Salondan asansörle çıkmak en kısası."))
    else:
        t.append(("Asansör arızalıyken sorun olur mu?", f"Olmaz: {a} yürüyerek geldiği için merdiveni kullanabilir; asansöre "
                                                       f"gerek yok."))
    return t


def bina_rows(d: dict, n: int = 1) -> list[dict]:
    return satirlar(d, "bina", _kur, n)


def bina_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    return sinav("bina", _kur, "akil", olay_sayisi, seed)
