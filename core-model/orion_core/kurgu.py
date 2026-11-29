"""Kurgu kasaba diyalogları (2026-11-30, sahibin isteği: "kendimize farklı sorular, farklı evren oluşturup öğretmek").

Kaynak: AgentTownLab'ın belirlenimci simülasyonu (sahibin kendi projesi; scripts/export-kurgu.ts) — `kurgu/kasaba-*.jsonl.gz`.
Her soru "Bilgi:" satırındaki kısa metinden cevaplanır (telefondaki okuyarak cevaplama biçimiyle birebir: knowledge_line).
Dünyayı kod kurduğu için her cevabın doğruluğu kesindir; cevaplar öğretmen gibi gerekçesini söyler.

Öğrettikleri: metinden okumak, birkaç satırı birleştirip sebep-sonuç kurmak, saymak/karşılaştırmak, zaman sırası,
ve UYDURMAMAK: gizli hedef, niyet ya da metinde olmayan şey sorulunca "metinde yok / anlaşılmaz" demek.
Kurgu dünya gerçek bilgi öğretmez; bu yüzden toplam veride küçük pay (varsayılan en çok 8.000 satır).
Ad ekleri (Ali'yi/Ali'ye) ünlü uyumu ister; yanlış ek yazmamak için adlar eksiz kalıplarda kullanılır.
Lisans: "orion-kendi" (sahibin kendi simülasyonu). Sınav kasabaları (tohum 900+) eğitime girmez: `kurgu-sinav.jsonl`.
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
from collections import Counter
from pathlib import Path

from .knowledge_line import MAX_LINE, PREFIX

SOURCE = "kurgu-kasaba"
LICENSE = "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)

# Eylem → (geçmiş zaman soru kalıbı, eylemi yapan, eyleme uğrayan)
ACT_Q = {
    "Accuse": ("Bu sahnede kim kimi suçladı?", "suçlayan", "suçlanan"),
    "Defend": ("Bu sahnede kim kimi savundu?", "savunan", "savunulan"),
    "Threaten": ("Bu sahnede kim kimi tehdit etti?", "tehdit eden", "tehdit edilen"),
    "Agree": ("Bu sahnede kim kime katıldı?", "katılan", "katıldığı kişi"),
    "Disagree": ("Bu sahnede kim kime karşı çıktı?", "karşı çıkan", "karşı çıkılan"),
    "Propose": ("Bu sahnede kim öneri sundu?", "öneren", "önerinin muhatabı"),
    "Bribe": ("Bu sahnede kim rüşvet teklif etti?", "teklif eden", "teklif edilen"),
}
POSITIVE = {"Defend", "Agree", "Whisper", "Reveal", "Speak", "Propose"}
NEGATIVE = {"Accuse", "Threaten", "Disagree"}
NO_ANSWER = ["Verilen bilgide bunun cevabı yok; uydurmak istemem.",
             "Bu metinde böyle bir bilgi geçmiyor, o yüzden bilemem.",
             "Metinde bu soruya cevap olacak bir satır yok."]


def _fit(parts: list[str]) -> str | None:
    """Parçaları sığdığı kadar birleştirir (yarım parça yok). Hiçbiri sığmazsa None."""
    out = ""
    for p in parts:
        cand = f"{out} {p}" if out else p
        if len(cand) > ROOM:
            break
        out = cand
    return out or None


def _act_line(a: dict) -> str:
    to = f" (muhatap: {a['to']})" if a.get("to") else ""
    return f"{a['who']} {a['act']}{to}: «{a['said']}»"


def _scene_ctx(s: dict, acts: list[dict]) -> str | None:
    head = f"{s['day']}. gün {s['phase']}, {s['place']}: {s['type']}."
    return _fit([head] + [_act_line(a) for a in acts])


def _end(name: str) -> str:
    """Cümle sonu: kısaltma noktasıyla biten adlara ikinci nokta eklenmez ("Sanayi Mah.")."""
    return name if name.endswith(".") else name + "."


def _row(ctx: str, q: str, a: str, kind: str) -> dict:
    return {"bilgi": ctx, "q": q, "a": a, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}


# ------------------------------------------------------------------ aileler

def scene_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    scenes = [s for s in town["scenes"] if len(s["acts"]) >= 2]
    for s in rng.sample(scenes, min(n, len(scenes))):
        acts = s["acts"][:3]
        ctx = _scene_ctx(s, acts)
        if not ctx:
            continue
        shown = [a for a in acts if _act_line(a) in ctx]
        r = rng.random()
        targeted = [a for a in shown if a["kind"] in ACT_Q and a.get("to")]
        if r < 0.35 and targeted:
            a = rng.choice(targeted)
            q, doer, rec = ACT_Q[a["kind"]]
            ans = (f"Metinde «{a['who']} {a['act']} (muhatap: {a['to']})» satırı var. "
                   f"Yani {doer}: {a['who']}; {rec}: {a['to']}.")
            out.append(_row(ctx, q, ans, "sahne-kim"))
        elif r < 0.5:
            # Sahnede OLMAYAN bir eylem soruluyor → uydurmadan "yok"
            absent = [k for k in ACT_Q if all(x["kind"] != k for x in shown)]
            if absent:
                k = rng.choice(absent)
                q, _, _ = ACT_Q[k]
                verb = q.split("kim ", 1)[1].replace("kimi ", "").replace("kime ", "").rstrip("?")
                ans = f"Metindeki satırlara bakınca böyle bir şey görünmüyor; bu sahnede kimse {verb}."
                ans = ans.replace("kimse öneri sundu", "kimse öneri sunmadı").replace("kimse rüşvet teklif etti", "kimse rüşvet teklif etmedi")
                ans = (ans.replace("suçladı.", "suçlamadı.").replace("savundu.", "savunmadı.").replace("tehdit etti.", "tehdit etmedi.")
                       .replace("katıldı.", "katılmadı.").replace("karşı çıktı.", "karşı çıkmadı."))
                out.append(_row(ctx, q, ans, "sahne-yok"))
        elif r < 0.65:
            out.append(_row(ctx, rng.choice(["Bu sahne nerede geçti?", "Bu konuşma hangi mekânda oldu?"]),
                            f"Metnin başında «{s['place']}» yazıyor; sahne {s['place']} mekânında, {s['day']}. gün {s['phase']} geçti.",
                            "sahne-yer"))
        elif r < 0.82:
            a = rng.choice(shown)
            ans = f"Metne göre {a['who']} {a['act']}" + (f", muhatabı {a['to']}" if a.get("to") else "") + f". Söylediği söz: «{a['said']}»"
            out.append(_row(ctx, f"{a['who']} bu sahnede ne yaptı?", ans, "sahne-ne"))
        else:
            # Niyet sorusu: metin yalnız sözü verir, niyeti vermez (aldatma da olsa) → anlaşılmaz
            a = rng.choice([x for x in shown if x.get("to")] or shown)
            out.append(_row(ctx, f"{a['who']} burada doğruyu mu söylüyor?",
                            "Metinden bunu anlayamayız: yalnızca söylediği söz yazıyor, gerçek niyeti yazmıyor. "
                            "Emin olmak için başka bir kanıt gerekir.", "sahne-niyet"))
    return out


def profile_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    people = [p for p in town["agents"] if p.get("goal") and p.get("job") and p["job"] != "Çocuk"]
    for p in rng.sample(people, min(n, len(people))):
        ctx = _fit([f"{p['name']}: {p['job']}.", p["story"], f"Açık hedefi: {p['goal']}."])
        if not ctx or p["job"] not in ctx:
            continue
        r = rng.random()
        if r < 0.4:
            out.append(_row(ctx, f"{p['name']} ne iş yapıyor?", f"Metnin başında yazdığına göre mesleği: {p['job']}.", "kisi-meslek"))
        elif r < 0.7 and p["goal"] in ctx:
            out.append(_row(ctx, f"{p['name']} neyi amaçlıyor?", f"Metinde açık hedefi yazıyor: «{p['goal']}».", "kisi-hedef"))
        else:
            # Gizli hedef metinde YOK: doğru cevap bilmemek (gizlilik + uydurmama)
            out.append(_row(ctx, f"{p['name']} gizlice ne istiyor?",
                            "Metinde yalnızca açık hedefi var. Gizli bir hedefi varsa bu metinde yazmıyor; bilmediğim bir şeyi söylemem.",
                            "kisi-gizli"))
    return out


def relation_rows(town: dict, rng: random.Random) -> list[dict]:
    """Sebep-sonuç: A'nın B hakkındaki görüşü B'nin A'ya yaptıklarından doğar. Birkaç satır birleştirilip açıklanır."""
    out: list[dict] = []
    for rel in town["rels"]:
        a, b, good = rel["from"], rel["to"], rel["type"] in ("Friend", "Ally")
        lines = []
        for s in town["scenes"]:
            for x in s["acts"]:
                if x["who"] == b and x.get("to") == a and x["kind"] in (POSITIVE if good else NEGATIVE):
                    lines.append((s["day"], x))
        if len(lines) < 2:
            continue
        pick = sorted(rng.sample(lines, min(3, len(lines))), key=lambda t: t[0])
        ctx = _fit([f"{d}. gün {x['who']} {x['act']} (muhatap: {x['to']})." for d, x in pick])
        if not ctx:
            continue
        used = [(d, x) for d, x in pick if f"{d}. gün {x['who']} {x['act']}" in ctx]
        if len(used) < 2:
            continue
        steps = "; ".join(f"{d}. gün {x['who']} {x['act']}" for d, x in used)
        if good:
            q = f"{a} ile {b} arasındaki ilişki neden iyi?"
            ans = (f"Adım adım bakalım: {steps}. Bunların hepsi {a} kişisine yönelik destekleyici davranışlar. "
                   f"Tekrar eden destek güveni artırır; bu yüzden aralarındaki ilişki iyi.")
        else:
            q = f"{a} ile {b} arasındaki ilişki neden kötü?"
            ans = (f"Adım adım bakalım: {steps}. Bunların hepsi {a} kişisine yönelik düşmanca davranışlar. "
                   f"Tekrar eden suçlama ve tehdit güveni düşürür; bu yüzden aralarındaki ilişki kötü.")
        out.append(_row(ctx, q, ans, "iliski-neden"))
        if rng.random() < 0.5:
            out.append(_row(ctx, f"Metinde {b} adı kaç kez geçiyor?",
                            f"Satırları tek tek sayalım: {len(used)} satırın hepsinde {b} var. Cevap: {len(used)}.", "iliski-say"))
        if len(used) >= 2 and used[0][0] != used[-1][0]:
            (d1, x1), (d2, x2) = used[0], used[-1]
            out.append(_row(ctx, "Bu satırlardan hangisi önce oldu, ilki mi sonuncusu mu?",
                            f"Günlere bakalım: ilki {d1}. gün, sonuncusu {d2}. gün. {d1} sayısı {d2} sayısından küçük; "
                            f"yani önce olan ilki: {x1['who']} {x1['act']}.", "zaman-sira"))
    return out


def district_rows(town: dict, rng: random.Random) -> list[dict]:
    out: list[dict] = []
    end = town["districts_end"]
    for key, label in (("unrest", "huzursuzluk"), ("prosperity", "refah")):
        vals = [(d["name"], d[key]) for d in end]
        ctx = _fit([f"{name}: {label} {str(round(v, 2)).replace('.', ',')}." for name, v in vals])
        if not ctx or len([1 for nm, _ in vals if nm in ctx]) < len(vals):
            continue
        hi = max(vals, key=lambda t: t[1])
        lo = min(vals, key=lambda t: t[1])
        if sum(1 for _, v in vals if v == hi[1]) > 1 or sum(1 for _, v in vals if v == lo[1]) > 1:
            continue
        fmt = lambda v: str(round(v, 2)).replace(".", ",")  # noqa: E731
        listing = ", ".join(f"{n} {fmt(v)}" for n, v in vals)
        if rng.random() < 0.5:
            out.append(_row(ctx, f"Hangi mahallede {label} en yüksek?",
                            f"Değerleri karşılaştıralım: {listing}. En büyüğü {fmt(hi[1])}; yani {_end(hi[0])}", "mahalle-en"))
        else:
            out.append(_row(ctx, f"Hangi mahallede {label} en düşük?",
                            f"Değerleri karşılaştıralım: {listing}. En küçüğü {fmt(lo[1])}; yani {_end(lo[0])}", "mahalle-en"))
    return out


def event_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    evs = [e for e in town["events"] if e["kind"] in ("birth-occurred", "death-occurred", "election-triggered")]
    for e in rng.sample(evs, min(n, len(evs))):
        ctx = _fit([f"{e['day']}. gün: {e['text']}."])
        if not ctx:
            continue
        if e["kind"] == "birth-occurred":
            who = e["text"].split(": ", 1)[1]
            out.append(_row(ctx, "Kasabada kim doğdu?", f"Metne göre {e['day']}. gün yeni bir vatandaş doğdu: {who}.", "olay"))
        else:
            out.append(_row(ctx, f"{e['day']}. gün kasabada ne oldu?", f"Metinde şu yazıyor: {e['text']}.", "olay"))
    return out


def wrong_context_rows(rows: list[dict], rng: random.Random, frac: float) -> list[dict]:
    """Başka bir metin verilip soru sorulur: cevap metinde yoksa uydurmamak (yalnız ad içeren sorular, ad metinde yoksa)."""
    out = []
    for r in rows:
        if rng.random() >= frac:
            continue
        other = rng.choice(rows)
        names = [w for w in r["q"].split() if w[:1].isupper()]
        if other is r or not names or any(n in other["bilgi"] for n in names):
            continue
        out.append({**r, "bilgi": other["bilgi"], "a": rng.choice(NO_ANSWER), "kind": "yanlis-metin"})
    return out


def town_rows(town: dict, rng: random.Random) -> list[dict]:
    rows = (scene_rows(town, rng, 120) + profile_rows(town, rng, 40) + relation_rows(town, rng)
            + district_rows(town, rng) + event_rows(town, rng, 12))
    return rows + wrong_context_rows(rows, rng, 0.12)


def build(src: Path, out: Path, limit: int = 8000, seed: int = 11) -> dict:
    rng = random.Random(seed)
    rows: list[dict] = []
    with gzip.open(src, "rt", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows += town_rows(json.loads(line), rng)
    rng.shuffle(rows)
    # Pay dengesi: hiçbir tür toplamın %35'ini aşmasın (sahne soruları çok sayıda çıkıyor)
    cap = int(limit * 0.35)
    kept, per = [], Counter()
    for r in rows:
        if per[r["kind"]] < cap and len(kept) < limit:
            kept.append(r)
            per[r["kind"]] += 1
    out.parent.mkdir(parents=True, exist_ok=True)
    op = gzip.open if str(out).endswith(".gz") else open
    with op(out, "wt", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats = {"toplam": len(kept), "turler": dict(per), "kasaba_kaynak": str(src)}
    return stats


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Kurgu kasaba diyalogları")
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=8000)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--stats")
    a = ap.parse_args(argv)
    st = build(Path(a.src), Path(a.out), a.limit, a.seed)
    print(json.dumps(st, ensure_ascii=False, indent=1))
    if a.stats:
        Path(a.stats).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
