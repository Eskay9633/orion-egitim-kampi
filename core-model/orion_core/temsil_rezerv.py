"""M07 — düşük temsil rezervini ölç (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M07).

Seçiciyi DEĞİŞTİRMEZ; eşiklere dokunmaz. Havuz ile seçilmiş seti tür tür karşılaştırır: kaç aday vardı, kaçı seçildi,
seçilmeyenlerin kaçı seçilenlerde olmayan başka bir biçim taşıyor. İki ölçü:
  iskelet  (ÜST SINIR) sayılar → #, adlar → Ad (cesitlilik.desen); içerik kelimesi değişen her cevap ayrı sayılır
  duzen    (SIKI) bütün kelimeler atılır, yalnız tur sayısı, noktalama dizisi ve cümle uzunluk sınıfı kalır
Anlamca özgünlük ikisiyle de KANITLANMAZ; gerçek yeni dünya durumu ancak türün kendi motor alanlarıyla (deney, yol, mod)
ve elle örnek okumayla gösterilir. Sıkı ölçüde rezervi olmayan tür büyütülmez, üretici geliştirilir.
Token sayısı yaklaşık (karakter / 4).

Kullanım: python -m orion_core.temsil_rezerv havuz.jsonl.gz secilen.jsonl.gz [--rapor rezerv.json] [--en-az 20]
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import defaultdict

from .cesitlilik import desen, turns

KELIME = re.compile(r"[^\W\d_]+|\d+")


def duzen(r: dict) -> tuple:
    """Kelimesiz cümle düzeni: her tur için cevabın noktalama dizisi ve kelime sayısı sınıfı (≤5, ≤15, ≤40, fazla)"""
    out = []
    for _, a in turns(r):
        n = len(KELIME.findall(a))
        out.append((re.sub(r"[^.,;:!?()\"'\n-]", "", a), min(n // 5, 1) + (n > 15) + (n > 40)))
    return tuple(out)


def _oku(p: str) -> list[dict]:
    op = gzip.open if str(p).endswith(".gz") else open
    with op(p, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def _kimlik(r: dict) -> str:
    return json.dumps([r.get("bilgi") or "", turns(r)], ensure_ascii=False)


def olc(havuz: list[dict], secilen: list[dict]) -> dict:
    sec_id = {_kimlik(r) for r in secilen}
    sec_desen: dict[str, set] = defaultdict(set)
    sec_duzen: dict[str, set] = defaultdict(set)
    sec_n: dict[str, int] = defaultdict(int)
    for r in secilen:
        sec_desen[r.get("kind", "?")].add(desen(r))
        sec_duzen[r.get("kind", "?")].add(duzen(r))
        sec_n[r.get("kind", "?")] += 1
    havuz_n: dict[str, int] = defaultdict(int)
    rezerv: dict[str, list] = defaultdict(list)
    for r in havuz:
        k = r.get("kind", "?")
        havuz_n[k] += 1
        if _kimlik(r) not in sec_id:
            rezerv[k].append(r)
    out = {}
    for k in havuz_n:
        yeni, siki, tok = set(), set(), 0
        for r in rezerv[k]:
            d, z = desen(r), duzen(r)
            if d not in sec_desen[k] and d not in yeni:
                yeni.add(d)
            if z not in sec_duzen[k] and z not in siki:
                siki.add(z)
                tok += sum(len(q) + len(a) for q, a in turns(r)) // 4
        out[k] = {"havuz": havuz_n[k], "secilen": sec_n[k], "rezerv": len(rezerv[k]), "iskelet_ust": len(yeni),
                  "duzen_siki": len(siki), "duzen_token": tok}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Düşük temsil rezervi (M07)")
    ap.add_argument("havuz")
    ap.add_argument("secilen")
    ap.add_argument("--rapor")
    ap.add_argument("--en-az", type=int, default=20, help="özgün rezervi bundan az tür 'üretici geliştirilmeli' sayılır")
    a = ap.parse_args()
    o = olc(_oku(a.havuz), _oku(a.secilen))
    if a.rapor:
        with open(a.rapor, "w", encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, indent=2)
    dusuk = sorted(((k, v) for k, v in o.items() if v["rezerv"] > v["secilen"]), key=lambda x: -x[1]["rezerv"])
    print(f"Tür {len(o)}; seçilenden büyük rezervi olan {len(dusuk)}; "
          f"farklı iskelet (üst sınır) {sum(v['iskelet_ust'] for v in o.values())}, "
          f"farklı düzen (sıkı) {sum(v['duzen_siki'] for v in o.values())} konuşma "
          f"~{sum(v['duzen_token'] for v in o.values())} token; anlamca özgünlük ayrıca kanıtlanmalı")
    for k, v in dusuk[:25]:
        not_ = "üretici geliştirilmeli" if v["duzen_siki"] < a.en_az else "sıkı ölçüde rezerv var"
        print(f"  {k}: havuz {v['havuz']}, seçilen {v['secilen']}, rezerv {v['rezerv']}, "
              f"iskelet {v['iskelet_ust']}, düzen {v['duzen_siki']} — {not_}")


if __name__ == "__main__":
    main()
