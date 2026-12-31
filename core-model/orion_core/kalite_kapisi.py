"""Yayın öncesi kalite kapısı (2026-12-28, sahibin onayı): seçilmiş kurgu seti bozuksa yayımlanmaz, önceki set yerinde kalır.

Neden: 27 Aralık setinde iki kusur ancak elle bakınca görüldü: üç alan zincirinin satırlarının yarısından çoğu aynı ilk
cevapla başladığı için seçimde sessizce elenmişti (263 → 118), iade sorusunun cevabı da her satırda "14" idi.

DURDURUR (yayın yok):
  bozuk       cevapta ya da Bilgi'de program artığı: None, undefined, NaN, {yer_tutucu}, boş cevap
  ezber       Bilgi'nin sayıları değişirken cevabın sayısı hiç değişmeyen soru kalıbı (cesitlilik.ezber_suphesi)
  tekrar      aynı cevap (kelimesi kelimesine) sınırın üstünde
  grup        dört grubun payı hedeften 5 puandan çok sapıyor
  azaldi      bol tutulmak istenen tür (kurgu.BOL) setin binde birinin altında kaldı (yalnız ≥50 000 satırlık sette)
  (2026-12-31, sahibin kararı: "kalite kapısı gerçek veri hatalarını engellesin"; önce bağımsız denetimde yalnız rapordu)
  dogrulama   içerik alanı satırı üreticiden ayrı yeniden hesaplanınca tutmuyor (bagimsiz_denetim.satir_dogrula)
  celiski     aynı görünür bağlamda (Bilgi + önceki turlar + soru) anlamca farklı cevap: sayı, yön, kişi, birim, iş komutu
  atif        cevaptaki "Kaynak: [n] site (tarih)" o ana kadar görülmemiş (uydurma atıf)
  kucuk_dunya motorun kuralı küçük dünyalarda bağımsız hesaptan sapıyor
UYARIR (yayımlanır, raporda görünür; "3 × 5 = 15" gibi kısa hesapta kalıp doğaldır, bu yüzden durdurmaz):
  tek_kalip   bir türde (≥200 satır) cevapların %60'ından çoğu sayı ve ad dışında birebir aynı
  eriyen      havuzda bol, sette az tür: satırları birbirini tekrar ettiği için seçimde eleniyor
  tek_acilis  bir türde (≥100 satır) cevapların %80'inden çoğu aynı dört sözcükle başlıyor

Kullanım: python -m orion_core.kalite_kapisi kurgu.jsonl.gz [--havuz parça.jsonl.gz ...] [--rapor kalite.json]
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .cesitlilik import ezber_suphesi, skel

BOZUK = re.compile(r"\b(None|undefined|NaN|nan|NoneType)\b|\[object Object\]|(?<!\")\{[a-zçğıöşü_]\w*\}")
TEK_KALIP, TEK_KALIP_N = 0.60, 200
TEK_ACILIS, TEK_ACILIS_N = 0.80, 100
GRUP_SAPMA = 0.05
ERIYEN_HAVUZ, ERIYEN_PAY = 150, 0.5


def _turns(r: dict) -> list:
    return r.get("turns") or [[r.get("q", ""), r.get("a", "")]]


def _oku(p: str):
    op = gzip.open if str(p).endswith(".gz") else open
    with op(p, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def _bozuk(r: dict) -> bool:
    if any(not (t[1] or "").strip() for t in _turns(r)):
        return True
    return any(BOZUK.search(x) for t in _turns(r) for x in t if x and "İş:" not in x) or bool(BOZUK.search(r.get("bilgi") or ""))


def denetle(rows: list[dict], havuz: Counter | None = None) -> dict:
    from .kurgu import AYNI_CEVAP_SINIR, BOL, GRUP_PAY, _cevaplar, grup_paylari
    dur, uyar = {}, {}
    bozuk = [r for r in rows if _bozuk(r)]
    if bozuk:
        dur["bozuk"] = {"n": len(bozuk), "ornek": [(r["kind"], _turns(r)[-1][1][:160]) for r in bozuk[:3]]}
    from .ek import denetle as ek_denetle  # 2026-12-29: uyumsuz ek ("13'da", "Ağustos'da") seti durdurur
    ekli = [(r["kind"], b[:3]) for r in rows for b in [ek_denetle(json.dumps(r, ensure_ascii=False))] if b]
    if ekli:
        dur["ek"] = {"n": len(ekli), "ornek": ekli[:5]}
    ez = ezber_suphesi(rows)
    if ez:
        dur["ezber"] = ez
    ayni = Counter(c for r in rows for c in _cevaplar(r))
    cok = [(c[:120], n) for c, n in ayni.most_common(5) if n > AYNI_CEVAP_SINIR] if AYNI_CEVAP_SINIR > 0 else []
    if cok:
        dur["tekrar"] = cok
    by: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        a = _turns(r)[-1][1]
        if "İş:" not in a and len(a) >= 20:  # komut satırının cevabı sabittir
            by[r["kind"]].append(a)
    kalip, acilis = {}, {}
    for k, xs in sorted(by.items()):
        n = len(xs)
        if n >= TEK_KALIP_N:
            (sk, m), = Counter((" ".join(skel(x).split()[:6]), skel(x)) for x in xs).most_common(1)
            if m / n > TEK_KALIP and len(sk[1].replace("«T»", "").strip()) >= 20:
                kalip[k] = {"n": n, "pay": round(m / n, 2), "kalip": sk[1][:120]}
        if n >= TEK_ACILIS_N:
            (b, m), = Counter(" ".join(skel(x).split()[:4]) for x in xs).most_common(1)
            if m / n > TEK_ACILIS:
                acilis[k] = {"n": n, "pay": round(m / n, 2), "acilis": b}
    if kalip:
        uyar["tek_kalip"] = kalip
    if acilis:
        uyar["tek_acilis"] = acilis
    pay = grup_paylari(Counter(r["kind"].split("-")[0] for r in rows))
    sapan = {g: {"pay": pay.get(g, 0), "hedef": h} for g, h in GRUP_PAY.items() if abs(pay.get(g, 0) - h) > GRUP_SAPMA}
    if sapan:
        dur["grup"] = sapan
    per = Counter(r["kind"] for r in rows)
    az = {k: per[k] for k in BOL if len(rows) >= 50_000 and per[k] < len(rows) / 1000}
    if az:
        dur["azaldi"] = az
    if havuz:
        # Türün adil payı: aynı ailede havuzu bol kardeş türlerin sette aldığı satırların ortancası
        fam = defaultdict(list)
        for k, n in havuz.items():
            if n >= ERIYEN_HAVUZ and not k.endswith("-dayan"):  # dayanıklılık kopyası bilerek az tutulur
                fam[k.split("-")[0]].append(k)
        er = {}
        for f, ks in fam.items():
            if len(ks) < 3:
                continue
            orta = sorted(per[k] for k in ks)[len(ks) // 2]
            for k in ks:
                if per[k] < ERIYEN_PAY * min(orta, havuz[k]):
                    er[k] = {"havuz": havuz[k], "set": per[k], "kardes_ortanca": orta}
        if er:
            uyar["eriyen"] = er
    dur.update(gercek_hatalar(rows))
    return {"gecti": not dur, "satir": len(rows), "durdurur": dur, "uyari": uyar}


def gercek_hatalar(rows: list[dict]) -> dict:
    """Bağımsız denetimin gerçek veri hatası bulguları: biri bile varsa set yayımlanmaz."""
    from .bagimsiz_denetim import ayni_gorunur, kaynak_denetim, kucuk_dunyalar, satir_dogrula
    dur = {}
    sd = {k: v for k, v in satir_dogrula(rows).items() if v["hata"]}
    if sd:
        dur["dogrulama"] = {k: {"hata": v["hata"], "n": v["n"], "ornek": v["ornek"][:2]} for k, v in sd.items()}
    ag = ayni_gorunur(rows, 2)
    if ag:
        dur["celiski"] = {k: {"sayi": v["sayi"], "ornek": v["ornek"]} for k, v in list(ag.items())[:10]}
    kd = kaynak_denetim(rows)
    if kd["hata"]:
        dur["atif"] = kd
    kh = {k: v[:3] for k, v in kucuk_dunyalar().items() if v}
    if kh:
        dur["kucuk_dunya"] = kh
    return dur


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("--havuz", nargs="*", default=[])
    ap.add_argument("--rapor")
    a = ap.parse_args()
    hv = Counter(r["kind"] for p in a.havuz for r in _oku(p)) if a.havuz else None
    r = denetle(list(_oku(a.set)), hv)
    if a.rapor:
        Path(a.rapor).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    for tur, d in (("error", r["durdurur"]), ("warning", r["uyari"])):
        for k, v in d.items():
            print(f"::{tur}::kalite kapısı · {k}: {json.dumps(v, ensure_ascii=False)[:900]}")
    print("Kalite kapısı: " + ("GEÇTİ" if r["gecti"] else "KALDI, set yayımlanmaz") + f" ({r['satir']} satır)")
    sys.exit(0 if r["gecti"] else 1)


if __name__ == "__main__":
    main()
