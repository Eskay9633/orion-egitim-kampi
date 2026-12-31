"""K06 (Simülasyon V6, 5B.2): soy-ağacı sızıntı kapısı — yalnız rapor, seçiciyi değiştirmez.

Bir satırın soyu, onu üreten özgün kayıtlardır: ilçe kaydı (`kayit_izi`: tohum + günlük sırası), olay kimlikleri (`olaylar`),
ikiz grubu (`ikiz_id`) ve deney dünyasının olay imzası (`deney_soy`, varsa). Aynı soydan gelen satırlar (ikizler, başka
ailedeki kardeşler) bir bileşendir: eğitim ile sınav arasında bölünürse sızıntıdır. Sözcük benzerliği bakılmaz; kimlik
bakılır. Yalnız kural birleşimini (`deney` etiketi) paylaşan satır sızıntı sayılmaz, ayrıca "aynı kural" diye yazılır
(aynı dünyada görülmemiş kural ile görülmüş olay ayrıdır).

    python -m orion_core.soy_kapisi EGITIM.jsonl.gz SINAV.jsonl[.gz]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def soy(r: dict) -> set[str]:
    out = set()
    iz = r.get("kayit_izi")
    if iz:
        out.add("kayit:" + ":".join(str(x) for x in iz[:2]))
    for e in r.get("olaylar") or ():
        out.add("olay:" + str(e))
    if r.get("ikiz_id"):
        out.add("ikiz:" + str(r["ikiz_id"]))
    if r.get("deney_soy"):
        out.add("deney:" + str(r["deney_soy"]))
    return out


class _Birlik:
    def __init__(self):
        self.p: dict[str, str] = {}

    def bul(self, x: str) -> str:
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def bir(self, a: str, b: str) -> None:
        self.p[self.bul(a)] = self.bul(b)


def denetle(egitim, sinav) -> dict:
    """Eğitim ve sınav satırlarının soy bileşenleri kesişiyor mu. Döner: sızan sınav satırı sayısı ve örnekler"""
    u = _Birlik()
    egitim_kok = set()
    kural = Counter()
    egitim_kural = set()
    for r in egitim:
        s = sorted(soy(r))
        for a, b in zip(s, s[1:]):
            u.bir(a, b)
        egitim_kok.update(s)
        if r.get("deney"):
            egitim_kural.add(r["deney"].split("/")[0] + "/" + r["deney"].split("/")[-1] if "/" in r["deney"] else r["deney"])
    egitim_kok = {u.bul(x) for x in egitim_kok}
    sizan, ornek, n = 0, [], 0
    for r in sinav:
        n += 1
        s = soy(r)
        for a, b in zip(sorted(s), sorted(s)[1:]):
            u.bir(a, b)
        if any(u.bul(x) in egitim_kok for x in s):
            sizan += 1
            if len(ornek) < 5:
                ornek.append({"kind": r.get("kind") or r.get("tur"), "soy": sorted(s)[:4]})
        elif r.get("deney") and r["deney"] in egitim_kural:
            kural["ayni_kural"] += 1
    return {"sinav": n, "sizan": sizan, "ornek": ornek, "ayni_kural_sizinti_degil": kural["ayni_kural"]}


def _oku(p: Path):
    from .kurgu import _lines
    return list(_lines(p))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="K06: soy-ağacı sızıntı kapısı (rapor)")
    ap.add_argument("egitim")
    ap.add_argument("sinav")
    a = ap.parse_args(argv)
    res = denetle(_oku(Path(a.egitim)), _oku(Path(a.sinav)))
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
