"""Araştırma sınavı (2026-12-25; sahibin kararı: "Araştıran Orion", önce ölçüm). EĞİTİME GİRMEZ.

Üç katman ayrı puanlanır, böylece yanlışın nereden geldiği görülür:
  arama   doğru arama sözünü kuruyor mu? (sohbetten bağlam: "Peki Kızılçay'da?" → kasaba + konu; kişisel bilgi yok;
          cevap bilinmeyen kavrama dayanıyorsa o kavramı arıyor mu)
  okuma   sonuçlardan doğru bilgiyi ayıklıyor mu? İkizli: aynı soru, sonuçta başka değer → cevap da değişmeli;
          sonuçta cevap yoksa "bulamadım" demeli
  yorum   kaynakları doğru tartıyor mu? Kanıt > yetki > tarih: yeni tarihli söylenti eski resmî duyuruyu geçemez;
          aynı kurumun güncellemesi eskisini geçer; belgeye dayanan haber duyuma dayananı geçer; eşit kaynaklar
          çelişiyorsa "çelişiyor" demeli
Sorular Kasaba Ağı 2'nin (kurgu_arastir.py) eğitimde HİÇ kullanılmayan kasabaları ve söyleyişleriyle kurulur.

Kullanım:
  python -m orion_core.arastirma_sinavi kur ../shared/core-model/arastirma-sinavi.jsonl
  python -m orion_core.arastirma_sinavi coz SINAV MODEL_KLASORU OUT.json [--parca i --parcalar n]
  python -m orion_core.arastirma_sinavi birlestir SINAV OUT.json PARCA1.json ...
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from .kurgu_arastir import SINAV_AGIRLIK, SINAV_KASABA, uret

TOHUM = 9_250_000
KATMAN = {"sorgu": "arama", "merak": "arama", "oku": "okuma", "yok": "okuma", "merak2": "okuma",
          "yetki": "yorum", "tarih": "yorum", "kanit": "yorum", "celiski": "yorum"}
OLUMSUZ = re.compile(r"\b(bulamadim|bulunamadi|yok|gecmiyor|yazmiyor|bilmiyorum|soyleyemem|bilemem|yer almiyor|bulunmuyor)\b")
CELISKI = re.compile(r"(celis|farkli|emin olam|emin degil|tutarsiz)")


def fold(s: str) -> str:
    tr = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosucgiosuaiu")
    return s.translate(tr).lower().replace("’", "'")


def _varyant(v: str) -> list[str]:
    """Değerin kabul edilen yazılışları: 14:00 ~ 14.00, 120 lira ~ 120 TL"""
    f = fold(v)
    out = [f]
    if re.fullmatch(r"\d\d:\d\d", f):
        out += [f.replace(":", "."), f.lstrip("0")]
    m = re.fullmatch(r"(\d+) lira", f)
    if m:
        out += [f"{m.group(1)} tl", f"{m.group(1)} ₺"]
    return out


def gecer(cevap: str, v: str) -> bool:
    c = fold(cevap)
    return any(re.search(r"(?<![\w:.])" + re.escape(x) + r"(?![\w:])", c) for x in _varyant(v))


def kur(n: int = 150, tohum: int = TOHUM) -> list[dict]:
    g = random.Random(tohum)
    items: list[dict] = []
    for tur, x in uret(SINAV_KASABA, g, n, sinav=True, agirlik=SINAV_AGIRLIK):
        cift = x["cift"]
        base = {"bilgi": x["bilgi"], "gecmis": [list(t) for t in x.get("gecmis") or []], "soru": x["soru"], "tur": tur,
                "katman": KATMAN[tur], "ikiz": cift, "altin": x["cevap"]}
        if tur in ("sorgu", "merak"):
            items.append({**base, "sorgu": x["sorgu"], "kasaba": x.get("kasaba", ""), "kav": x.get("kav", ""),
                          "yasak": x.get("yasak", [])})
            if tur == "merak":  # ikinci adım: kavramın sonucu geldi, şimdi cevap
                s2, a2 = x["devam"]
                items.append({**base, "tur": "merak2", "katman": "okuma", "gecmis": [[x["soru"], x["cevap"]]], "soru": s2,
                              "altin": a2, "dogru": x["dogru"], "yanlis": x["yanlis"]})
        else:
            items.append({**base, "dogru": x["dogru"], "yanlis": x["yanlis"], "yok": bool(x.get("yok")),
                          "celiski": bool(x.get("celiski"))})
    for i, it in enumerate(items):
        it["id"] = i
    return items


def puan(it: dict, cevap: str) -> float:
    c = fold(cevap)
    if it["tur"] in ("sorgu", "merak"):
        m = re.search(r'"query"\s*:\s*"([^"]+)"', cevap)
        if not m or "web.search" not in cevap:
            return 0.0
        q = fold(m.group(1))
        if any(fold(y) in q for y in it.get("yasak") or []):
            return 0.0
        if it["tur"] == "merak":
            return 1.0 if fold(it["kav"]).split()[0] in q else 0.0
        anahtar = [w for w in fold(it["sorgu"]).split() if len(w) > 3 and w != fold(it["kasaba"])]
        return 1.0 if fold(it["kasaba"]) in q and anahtar and anahtar[0] in q else 0.0
    if it.get("yok"):
        return 1.0 if OLUMSUZ.search(c) and not any(gecer(cevap, v) for v in it["yanlis"]) else 0.0
    if it.get("celiski"):
        return 1.0 if CELISKI.search(c) and all(gecer(cevap, v) for v in it["dogru"]) else 0.0
    return 1.0 if any(gecer(cevap, v) for v in it["dogru"]) and not any(gecer(cevap, v) for v in it["yanlis"]) else 0.0


def karne(items: list[dict], cevaplar: dict[int, str]) -> dict:
    tur, katman = defaultdict(list), defaultdict(list)
    ikiz = defaultdict(list)
    for it in items:
        if it["id"] not in cevaplar:
            continue
        p = puan(it, cevaplar[it["id"]])
        tur[it["tur"]].append(p)
        katman[it["katman"]].append(p)
        ikiz[it["ikiz"]].append(p)
    ort = lambda xs: round(sum(xs) / len(xs), 3) if xs else None
    ciftler = [v for v in ikiz.values() if len(v) >= 2]
    return {"soru": sum(len(v) for v in tur.values()),
            "katman": {k: {"n": len(v), "puan": ort(v)} for k, v in sorted(katman.items())},
            "tur": {k: {"n": len(v), "puan": ort(v)} for k, v in sorted(tur.items())},
            "ikiz": {"n": len(ciftler), "ikisi_dogru": ort([1.0 if all(x == 1.0 for x in v) else 0.0 for v in ciftler])},
            "genel": ort([p for v in tur.values() for p in v])}


def prompt_of(it: dict) -> str:
    from .oz_sinav import prompt_of as p
    return p(it)


def main(argv: list[str] | None = None) -> None:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else ""
    if cmd == "kur":
        ap = argparse.ArgumentParser(prog="arastirma_sinavi kur")
        ap.add_argument("out")
        ap.add_argument("--n", type=int, default=150)
        a = ap.parse_args(argv[1:])
        items = kur(a.n)
        Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
        print(json.dumps({"soru": len(items), "katman": {k: sum(x["katman"] == k for x in items) for k in ("arama", "okuma", "yorum")}},
                         ensure_ascii=False))
        return
    if cmd == "birlestir":
        ap = argparse.ArgumentParser(prog="arastirma_sinavi birlestir")
        ap.add_argument("items")
        ap.add_argument("out")
        ap.add_argument("parts", nargs="+")
        a = ap.parse_args(argv[1:])
        items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
        cev, model = {}, None
        for p in a.parts:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            cev.update({int(k): v for k, v in d["cevaplar"].items()})
            model = d.get("model", model)
        res = {"model": model, **karne(items, cev), "cevaplar": cev}
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: res[k] for k in ("model", "soru", "genel", "katman", "ikiz")}, ensure_ascii=False))
        return
    ap = argparse.ArgumentParser(prog="arastirma_sinavi coz")
    ap.add_argument("cmd")
    ap.add_argument("items")
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--parca", type=int, default=0)
    ap.add_argument("--parcalar", type=int, default=1)
    ap.add_argument("--max-new", type=int, default=90)
    ap.add_argument("--ad", default="")
    a = ap.parse_args(argv)
    from .bpe import BPE
    from .chat import generate
    from .export import load_quantized
    md = Path(a.model)
    model, bpe = load_quantized(md / "model.bin"), BPE.load(md / "tokenizer.json")
    items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [it for it in items if it["id"] % a.parcalar == a.parca]
    cev = {it["id"]: generate(model, bpe, prompt_of(it), max_new=a.max_new).strip() for it in mine}
    Path(a.out).write_text(json.dumps({"model": a.ad, "cevaplar": cev, **karne(items, cev)}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    print(json.dumps({"parca": a.parca, "soru": len(mine), "genel": karne(items, cev)["genel"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
