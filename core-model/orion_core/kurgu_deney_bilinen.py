"""Deney evreni · M06 geçmişteki gerçek ile geçmişte bilinen gerçek (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M06).

Motor dört zamanı ayrı tutar: olayın geçerli olduğu gün, kaydın yayımlandığı an, kişinin kayda baktığı an, kararın verildiği
an. Sonradan gelen düzeltme geçmişteki gerçeği değiştirir, ama kararın o an erişilebilen bilgiyle haklı olup olmadığını
değiştirmez. Kişinin düzeltmeyi gördüğüne dair erişim kaydı yoksa "görmezden geldi" denmez. Dört koşul (düzeltme karardan
sonra / önce ve görüldü / önce ama görüldüğüne dair kayıt yok / düzeltme başka günü anlatıyor) tek ikiz grubudur.
Yalnız kendi kurgumuz.
"""
from __future__ import annotations

import random

from .cesitlilik import ikiz_ekle
from .ek import ek
from .kurgu_deney import Ortam
from .kurgu_deney_eko import S_DUNYA_E, DUNYA_E, _row

GUN = ("pazartesi", "salı", "çarşamba", "perşembe")
KOSUL = ("sonra", "gordu", "gormedi", "baska_gun")
YAPI = ("dere köprüsü", "orman yolu", "baraj geçidi", "sahil yolu")
N_BILINEN = 1


def _saat(dk: int) -> str:
    return f"{dk // 60:02d}.{dk % 60:02d}"


class Defter:
    """Yayımlanan kayıtlar (yayın anı, hangi gün için, durum) ve kişinin erişim kayıtları"""

    def __init__(self):
        self.kayit: list[tuple[tuple[int, int], int, str]] = []
        self.erisim: list[tuple[int, int]] = []

    def bilinen(self, an: tuple[int, int], gun: int) -> str | None:
        """O ana kadar yayımlanmış en yeni kayda göre o günün durumu"""
        k = [x for x in self.kayit if x[0] <= an and x[1] == gun]
        return max(k)[2] if k else None

    def gercek(self, gun: int) -> str | None:
        """Bütün düzeltmeler bilindiğinde o günün durumu"""
        return self.bilinen((99, 0), gun)

    def gordugu(self, karar: tuple[int, int], gun: int) -> str | None:
        """Kişinin karar anından önceki SON erişiminde görebildiği durum"""
        e = [x for x in self.erisim if x <= karar]
        return self.bilinen(max(e), gun) if e else None


def dunya(o: Ortam, kosul: str, taban: dict) -> tuple[dict, Defter]:
    w = dict(taban, kosul=kosul)
    d = Defter()
    d.kayit.append(((0, w["ilk"]), 0, "açık"))
    if kosul == "sonra":
        w["duz"] = (2, w["duz_dk"])
        d.kayit.append((w["duz"], 0, "kapalı"))
        d.erisim.append((0, w["bakis"]))
    elif kosul == "gordu":
        w["duz"] = (0, w["ilk"] + 40)
        d.kayit.append((w["duz"], 0, "kapalı"))
        d.erisim += [(0, w["ilk"] + 20), (0, w["ilk"] + 55)]
    elif kosul == "gormedi":
        w["duz"] = (0, w["ilk"] + 40)
        d.kayit.append((w["duz"], 0, "kapalı"))
        d.erisim.append((0, w["ilk"] + 20))
    else:  # düzeltme salıyı anlatıyor, pazartesi kaydı değişmez
        w["duz"] = (2, w["duz_dk"])
        d.kayit.append((w["duz"], 1, "kapalı"))
        d.erisim.append((0, w["bakis"]))
    return w, d


def konusma(w: dict, d: Defter) -> list[tuple[str, str]]:
    y, kisi, karar = w["yapi"], w["kisi"], (0, w["cikis"])
    duz_gun = 1 if w["kosul"] == "baska_gun" else 0
    ilk = d.bilinen((0, w["ilk"]), 0)
    t = [(f"Pazartesi {y} açık mıydı?", f"Pazartesi {_saat(w['ilk'])} kaydında açık görünüyordu.")]
    yeni = d.gercek(0)
    duz = f"{GUN[w['duz'][0]]} {ek(_saat(w['duz'][1]), 'DA')} gelen düzeltmede {y} {GUN[duz_gun]} günü kapalı yazıyor"
    if w["kosul"] == "baska_gun":
        t.append((f"{duz.capitalize()}. Gerçekte pazartesi nasıldı?",
                  f"Düzeltme salıyı anlatıyor; pazartesi kaydını değiştirmiyor. Pazartesi {y} {ilk}tı."))
    else:
        t.append((f"{duz.capitalize()}. Gerçekte nasıldı?",
                  f"Düzeltilmiş kayda göre pazartesi {yeni}ydı; ilk kayıt yanlışmış."))
    gordu = d.gordugu(karar, 0)
    soru = f"Öyleyse pazartesi {ek(_saat(w['cikis']), 'DA')} yola çıkan {kisi} duyuruyu görmezden mi gelmiş?"
    son_bakis = _saat(max(d.erisim)[1])
    if w["kosul"] == "sonra":
        a3 = (f"Hayır, bunu gösteren bir kanıt yok. Düzeltme {GUN[w['duz'][0]]} günü yayımlandı, {kisi} pazartesi "
              f"{ek(son_bakis, 'DA')} baktığında kayıt açık diyordu.")
        a4 = ("O an erişebildiği bilgiye göre kararı haklıydı. Sonuç kötü çıktı, çünkü yol gerçekte kapalıydı; "
              "ama bu sonradan öğrenildi.")
    elif w["kosul"] == "gordu":
        a3 = (f"Evet, kayıt bunu gösteriyor: düzeltme pazartesi {ek(_saat(w['duz'][1]), 'DA')} yayımlandı, {kisi} "
              f"{ek(son_bakis, 'DA')} kayda bakmış, {ek(_saat(w['cikis']), 'DA')} çıkmış. Gördüğü kayıt "
              f"\"{gordu}\" diyordu.")
        a4 = "O an bilinene göre de kararı yanlıştı; düzeltmeyi görmüştü."
    elif w["kosul"] == "gormedi":
        a3 = (f"Bunu söyleyemem. Düzeltme pazartesi {ek(_saat(w['duz'][1]), 'DA')} yayımlanmıştı, ama {e_bakis(kisi)} "
              f"son erişim kaydı {son_bakis}; o sırada kayıt hâlâ açık diyordu. Düzeltmeyi gördüğüne dair kanıt yok.")
        a4 = (f"Gördüğü kayda göre kararı tutarlıydı. Düzeltme çıkıştan önce yayındaydı; çıkmadan yeniden bakmak "
              f"daha iyi olurdu, ama bu bir suçlama değil.")
    else:
        a3 = (f"Hayır. Pazartesi {y} gerçekten açıktı; {e_bakis(kisi)} kararı hem o günkü kayda hem gerçeğe uyuyor.")
        a4 = "Hem o an bilinene göre hem de sonuç olarak kararı doğruydu."
    t.append((soru, a3))
    t.append(("Kararı o an haklı mıydı, sonuç olarak doğru muydu?", a4))
    return t


def e_bakis(kisi: str) -> str:
    return ek(kisi, "(n)In")


def bilgi(w: dict, d: Defter) -> str:
    bak = ", ".join(_saat(x[1]) for x in d.erisim)
    return (f"{w['ad']}. {w['kasaba']} yol kayıtları. Pazartesi {_saat(w['ilk'])}: \"{w['yapi'].capitalize()} bugün açık.\" "
            f"Görevli {w['kisi']} kayda pazartesi {bak} saatlerinde baktı, {_saat(w['cikis'])} yola çıktı. "
            f"Kayıtların her biri yayımlandığı andan sonra görülebilir.")


def bilinen_ikiz(o: Ortam) -> list[dict]:
    g = o.g
    ilk = g.randrange(6 * 60, 8 * 60, 10)
    taban = {"ad": g.choice(S_DUNYA_E if o.sinav else DUNYA_E), "kasaba": g.choice([x["name"] for x in o.towns]),
             "kisi": o.kisi(), "yapi": g.choice(YAPI), "ilk": ilk, "bakis": ilk + g.randrange(10, 50, 10),
             "cikis": ilk + 70 + g.randrange(0, 40, 10), "duz_dk": g.randrange(9 * 60, 17 * 60, 10)}
    rows = []
    for k in KOSUL:
        w, d = dunya(o, k, taban)
        r = _row(bilgi(w, d), konusma(w, d), "deney-bilinen")
        if not r:
            return []
        r["deney"] = f"bilinen/{k}"
        rows.append(r)
    return rows


def bilinen_rows(dd: dict, n: int = N_BILINEN) -> list[dict]:
    o = Ortam(dd, False, random.Random(f"{dd.get('seed', 0)}-deney-bilinen"))
    out = []
    for _ in range(n):
        c = bilinen_ikiz(o)
        if c:
            ikiz_ekle(out, c, dd, "kurgu_deney_bilinen")
    return out


def bilinen_sinavi(olay_sayisi: int = 15, seed: int = 7) -> list[dict]:
    o = Ortam(None, True, random.Random(f"deney-bilinen-sinavi-{seed}"))
    out = []
    for _ in range(olay_sayisi):
        for r in bilinen_ikiz(o):
            for j, (q, a) in enumerate(r["turns"]):
                out.append({"alan": "akil", "tur": "deney-bilinen", "bilgi": r["bilgi"], "gecmis": r["turns"][:j],
                            "soru": q, "altin": a, "deney": r["deney"]})
    return out
