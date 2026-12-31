"""K04 (Simülasyon V6, 5B.2): cevap öğrenim sinyali — yalnız ölçer, seçiciyi ve hazırlamayı değiştirmez.

Hazırlama girişi (`dialogs.zincir`) ve gerçek kayıp maskesi (`cevap_kaybi.kodla`, rol sınırları yapılandırılmış turlardan)
aynen kullanılır. Önce maske doğrulanır: maskeli belirteçlerin çözümü her satırda cevapların kendisi olmalı. Doğrulanmayan
satır ölçüye girmez ve ayrı sayılır. Sonra aile/tür/tur başına: cevap tokenı, ayrı karar imzası (cesitlilik.desen) ve
1.000 cevap tokenı başına yeni imza. Aktif sözlük (17.408) kullanılır; deneysel sözlük bu ölçüye girmez.

    python -m orion_core.ogrenim_sinyali SET.jsonl.gz [--out rapor.json]
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import cevap_kaybi, dialogs
from .cesitlilik import desen
from .kurgu import GRUP, _lines


def satir_olc(r: dict, bpe, say: Counter) -> dict | None:
    """Bir satırın maskeli cevap tokenları (tur başına) ya da None (hazırlamada düşer / maske doğrulanmaz)"""
    text, reason, _ = dialogs.zincir(r, bpe, say)
    if not text:
        return None
    ids, m = cevap_kaybi.kodla(bpe, text)
    if len(ids) != len(m):
        say["maske_boyu"] += 1
        return None
    # tur tur: maskeli bölümler sırayla cevaplara denk gelmeli
    turlar, cur, kosu = [], [], False
    for t, k in zip(ids, m):
        if k:
            cur.append(t)
            kosu = True
        elif kosu:
            turlar.append(cur)
            cur, kosu = [], False
    if cur:
        turlar.append(cur)
    cevaplar = [a for _, a in text.turns]
    if len(turlar) != len(cevaplar) or any(bpe.decode(x).strip() != a.strip() for x, a in zip(turlar, cevaplar)):
        say["maske_uymadi"] += 1
        return None
    say["maske_dogru"] += 1
    return {"tur_token": [len(x) for x in turlar]}


def olc(rows, bpe=None) -> dict:
    bpe = bpe or dialogs.sohbet_bpe()
    say = Counter()
    tok_aile, tok_tur = Counter(), Counter()
    imza_aile = defaultdict(set)
    tur_konum = Counter()
    satir_aile = Counter()
    for r in rows:
        o = satir_olc(r, bpe, say)
        if o is None:
            continue
        aile = r["kind"].split("-")[0]
        n = sum(o["tur_token"])
        tok_aile[aile] += n
        tok_tur[r["kind"]] += n
        satir_aile[aile] += 1
        imza_aile[aile].add(r["kind"] + "|" + json.dumps(desen(r), ensure_ascii=False))
        for i, x in enumerate(o["tur_token"]):
            tur_konum["son" if i == len(o["tur_token"]) - 1 else f"ara-{min(i + 1, 3)}"] += x
    toplam = sum(tok_aile.values())
    aile = {a: {"satir": satir_aile[a], "cevap_token": tok_aile[a], "pay": round(tok_aile[a] / max(toplam, 1), 4),
                "imza": len(imza_aile[a]), "imza_1000": round(1000 * len(imza_aile[a]) / max(tok_aile[a], 1), 2),
                "grup": GRUP.get(a, "?")}
            for a in sorted(tok_aile, key=lambda x: -tok_aile[x])}
    grup = Counter()
    for a, v in aile.items():
        grup[v["grup"]] += v["cevap_token"]
    return {"maske": {"dogru": say["maske_dogru"], "uymadi": say["maske_uymadi"], "boy": say["maske_boyu"],
                      "hazirlamada_duşen": say["satir"] - say["tam"]},
            "cevap_token": toplam, "imza": sum(len(v) for v in imza_aile.values()),
            "imza_1000": round(1000 * sum(len(v) for v in imza_aile.values()) / max(toplam, 1), 2),
            "tur_konumu": dict(tur_konum), "grup_pay": {g: round(v / max(toplam, 1), 4) for g, v in grup.items()},
            "aile": aile}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="K04: cevap öğrenim sinyali (yalnız ölçü)")
    ap.add_argument("set")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    res = olc(_lines(Path(a.set)))
    txt = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(txt + "\n", encoding="utf-8")
    m = res["maske"]
    print(f"maske: {m['dogru']} doğru, {m['uymadi']} uymadı; cevap tokenı {res['cevap_token']}, karar imzası {res['imza']} "
          f"({res['imza_1000']} / 1.000 cevap tokenı); grup payı {res['grup_pay']}")


if __name__ == "__main__":
    main()
