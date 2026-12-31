"""K01 (Simülasyon V6, 5B.1): seçimin ret izi ve yeni adayların net katkısı.

Seçici değişmez: `kurgu.build` aynı yoldan (denetim, görünür tekrar, hazırlama, `select`) koşar; yalnız
`kurgu._IZ` açılır ve her kalıp/aynı cevap reddi bir kayıt olarak toplanır.

    python -m orion_core.ret_izi rapor HAVUZ... --limit 400000 --seed 11 --out rapor.json
    python -m orion_core.ret_izi net --a HAVUZ... --p YENI... --limit 400000 --seeds 11 17 23 --out net.json

`net`: Δ = |seçilen(A+P)| − |seçilen(A)|; yeni giren satır, yerinden olan eski satır, yeni karar imzası
(cesitlilik.desen) ve P'deki ikizlerin tam/eksik seçimi ayrı yazılır. Ham satır sayısı başarı sayılmaz.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from collections import Counter
from pathlib import Path

from . import kurgu
from .cesitlilik import desen


def _anahtar(r: dict) -> str:
    """Görünür içerik (kaynak işaretleri hariç): aynı konuşma aynı anahtar"""
    return json.dumps({"b": r.get("bilgi") or "", "t": [[q.strip(), a.strip()] for q, a in
                       (r.get("turns") or [[r.get("q", ""), r.get("a", "")]])]}, ensure_ascii=False)


def _imza(r: dict) -> str:
    return r["kind"] + "|" + json.dumps(desen(r), ensure_ascii=False)


def sec(havuz: list[Path], limit: int, seed: int, weights: dict | None = None) -> tuple[list[dict], list[dict], dict]:
    """Gerçek seçim yolu; (seçilen satırlar, ret izi, istatistik)"""
    with tempfile.TemporaryDirectory() as d:
        bos, out = Path(d) / "bos.jsonl", Path(d) / "sec.jsonl.gz"
        bos.write_text("", encoding="utf-8")
        kurgu._IZ = []
        try:
            st = kurgu.build(bos, out, limit, seed, rows_in=list(havuz),
                             weights=(weights or {}).get("carpan"), kind_weights=(weights or {}).get("tur_carpan"))
            iz = kurgu._IZ
        finally:
            kurgu._IZ = None
        rows = list(kurgu._lines(out))
    return rows, iz, st


def ozet(iz: list[dict], secilen: int, ust: int = 25) -> dict:
    """İlk ret nedeni, ikisi birden, tetikleyen turun yeri, en sık reddeden tür ve cevap"""
    satir = Counter()
    tur = Counter()
    yer = Counter()
    cevap = Counter()
    ikiz = set()
    ikisi = 0
    for r in iz:
        satir[r["neden"]] += r["n"]
        tur[(r["kind"], r["neden"])] += r["n"]
        ikisi += r["n"] if r["ikisi"] else 0
        for neden, son in r["yer"]:
            yer[f"{neden}-{son}"] += 1
        for c in r["ayni"]:
            cevap[c] += r["n"]
        if r["ikiz"]:
            ikiz.add(r["ikiz"])
    return {"secilen": secilen, "ret_satir": dict(satir), "ret_toplam": sum(satir.values()),
            "iki_neden_birden": ikisi, "ret_ikiz_grubu": len(ikiz), "tetik_yeri": dict(yer),
            "en_cok_ret": [{"kind": k, "neden": n, "satir": v} for (k, n), v in tur.most_common(ust)],
            "en_cok_reddeden_cevap": [{"cevap": c[:160], "satir": v} for c, v in cevap.most_common(ust)]}


def net(a: list[Path], p: list[Path], limit: int, seeds: list[int], weights: dict | None = None) -> dict:
    """Aynı seçici, aynı tavan ve tohumla P'nin net katkısı"""
    yeni = set()
    p_ikiz = Counter()
    for path in p:
        for r in kurgu._lines(path):
            yeni.add(_anahtar(r))
            if r.get("ikiz_id"):
                p_ikiz[r["ikiz_id"]] = r.get("ikiz_adet", 2)
    out = {"p_satir": len(yeni), "p_ikiz_grubu": len(p_ikiz), "tohum": []}
    for seed in seeds:
        once, _, _ = sec(a, limit, seed, weights)
        sonra, iz, _ = sec(a + p, limit, seed, weights)
        k_once = {_anahtar(r) for r in once}
        giren = [r for r in sonra if _anahtar(r) in yeni and _anahtar(r) not in k_once]
        k_sonra = {_anahtar(r) for r in sonra}
        dusen = [r for r in once if _anahtar(r) not in k_sonra]
        im_once = {_imza(r) for r in once}
        sec_ikiz = Counter(r["ikiz_id"] for r in giren if r.get("ikiz_id"))
        out["tohum"].append({
            "seed": seed, "once": len(once), "sonra": len(sonra), "net": len(sonra) - len(once),
            "yeni_secilen": len(giren), "yerinden_olan_eski": len(dusen),
            "yeni_karar_imzasi": len({_imza(r) for r in giren} - im_once),
            "yeni_tam_ikiz": sum(n == p_ikiz.get(i) for i, n in sec_ikiz.items()),
            "yeni_eksik_ikiz": sum(n != p_ikiz.get(i) for i, n in sec_ikiz.items()),
            "yeni_tur": dict(Counter(r["kind"] for r in giren).most_common(30)),
            "dusen_tur": dict(Counter(r["kind"] for r in dusen).most_common(15)),
            "ret_sonra": ozet(iz, len(sonra), 10)["ret_satir"]})
    return out


def degis(secilen: list[dict], iz: list[dict], esik: float = 0.01) -> dict:
    """E01 (5B.4E): sınırlı yer değiştirme deneyi — YALNIZ ölçer, seçici değişmez.

    Seçilmiş bir birim A iki ayrı dolu tavan anahtarı (aynı cevap ya da kalıp) tutuyorsa ve reddedilenler arasında yalnız
    birinci anahtara takılmış B ile yalnız ikinciye takılmış C varsa, A çıkarılıp B ve C alınabilirdi (+1 birim, en çok üç
    grup değişir). A'nın tür + karar imzası seçimde başka bir birimde de varsa ve tür nadir değilse aday sayılır. Her
    anahtar ve her B/C bir kez kullanılır. Öteki sınırlar (tür, aile, grup) yaklaşık tutulur: sonuç üst sınırdır.
    Net kazanç seçilenin %1'inin altındaysa öneri 'vazgeç'tir."""
    from .kurgu import _cevaplar
    birim: dict[str, list[dict]] = {}
    for r in secilen:
        birim.setdefault(str(r.get("block19") or r.get("ikiz_id") or id(r)), []).append(r)
    tek = {}  # anahtar → yalnız ona takılmış reddedilen birimler
    for x in iz:
        anahtarlar = [("ayni", a) for a in x["ayni"]] + [("kalip", k) for k in x["kalip"]]
        if len(anahtarlar) == 1:
            tek.setdefault(anahtarlar[0], []).append(x)
    imza = Counter(_imza(xs[0]) for xs in birim.values())
    tur_say = Counter(xs[0]["kind"] for xs in birim.values())
    from .cesitlilik import skel, turns
    kullanilan_anahtar, kullanilan_ret, takas = set(), set(), []
    for u, xs in birim.items():
        if imza[_imza(xs[0])] < 2 or tur_say[xs[0]["kind"]] <= 5:
            continue  # eşdeğer karar yolu yok ya da nadir tür: çıkarılamaz
        tut = {("ayni", c) for x in xs for c in _cevaplar(x)} | {("kalip", skel(a)) for x in xs for _, a in turns(x)}
        bos = [k for k in tut if k in tek and k not in kullanilan_anahtar]
        if len(bos) < 2:
            continue
        b = next((y for y in tek[bos[0]] if id(y) not in kullanilan_ret), None)
        c = next((y for y in tek[bos[1]] if id(y) not in kullanilan_ret and y is not b), None)
        if not (b and c):
            continue
        kullanilan_anahtar.update(bos[:2])
        kullanilan_ret.update({id(b), id(c)})
        takas.append({"cikan": xs[0]["kind"], "giren": [b["kind"], c["kind"]], "net_satir": b["n"] + c["n"] - len(xs)})
        imza[_imza(xs[0])] -= 1
        tur_say[xs[0]["kind"]] -= 1
    net_ = sum(t["net_satir"] for t in takas)
    return {"takas": len(takas), "net_satir_ust_sinir": net_, "secilen": len(secilen),
            "pay": round(net_ / max(len(secilen), 1), 5), "oneri": "dene" if net_ >= esik * len(secilen) else "vazgeç",
            "ornek": takas[:10], "not": "seçici değişmedi; tür/aile/grup sınırları yaklaşık, sonuç üst sınır"}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="K01: seçim ret izi ve net katkı")
    sub = ap.add_subparsers(dest="kip", required=True)
    r = sub.add_parser("rapor")
    r.add_argument("havuz", nargs="+")
    e = sub.add_parser("degis")
    e.add_argument("havuz", nargs="+")
    n = sub.add_parser("net")
    n.add_argument("--a", nargs="+", required=True)
    n.add_argument("--p", nargs="+", required=True)
    n.add_argument("--seeds", nargs="+", type=int, default=[11])
    for x in (r, e, n):
        x.add_argument("--limit", type=int, default=400000)
        x.add_argument("--seed", type=int, default=11)
        x.add_argument("--weights")
        x.add_argument("--out")
    a = ap.parse_args(argv)
    w = json.loads(Path(a.weights).read_text(encoding="utf-8")) if a.weights else None
    if a.kip == "rapor":
        rows, iz, _ = sec([Path(x) for x in a.havuz], a.limit, a.seed, w)
        res = ozet(iz, len(rows))
    elif a.kip == "degis":
        rows, iz, _ = sec([Path(x) for x in a.havuz], a.limit, a.seed, w)
        res = degis(rows, iz)
    else:
        res = net([Path(x) for x in a.a], [Path(x) for x in a.p], a.limit, a.seeds, w)
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(txt + "\n", encoding="utf-8")
    print(txt[:3000])


if __name__ == "__main__":
    main()
