"""Öz sınav (2026-12-05; sahibin isteği: "İkisini de yap", B: "ajanlar Sınav Salonu'nda sınansın, en zayıfın alanı
bir sonraki eğitimde ağırlık alsın").

Akış: sınav ilçeleri (tohum >= sinav_salonu.EXAM_SEED_MIN; eğitim havuzu bu tohumları kullanmaz) → kurgu satırları →
Sınav Salonu soruları → sohbet modeli (Release'teki model.bin, telefondakiyle aynı ağırlık) cevaplar → alan karnesi →
ajan karnesi (her alan bir ajanın işidir, ALAN_AJAN) → aile çarpanları (carpan.json).

Çarpan: zayıf alan daha çok, güçlü alan biraz daha az pay alır: m = 1 + K × (ortalama − puan), [0,75; 1,5] aralığına
kırpılır; ayrıca EN ZAYIF AJANIN alanları ×1,2 (yine en çok 1,5). Az soruyla (n < MIN_N) ölçülen alan değişmez (1,0):
bot kendi verisinden emin olamaz. kurgu.select bu çarpanı FAMILY_SHARE sınırına uygular (--weights); eşikler, kapı ve
ilke verisi bundan etkilenmez. Model kendi eşiğini değiştirmez; yalnız gelecek verinin karışımına öneri olur.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from collections import defaultdict
from pathlib import Path

from .sinav_salonu import karne, score

# Alan (kurgu ailesi) → işi yapan ajan (shared/self/ajanlar.json kimlikleri)
ALAN_AJAN = {
    # Emma — kişisel asistan: hafıza, takvim, üslup, ton, günlük işler
    "hafiza": "emma", "uzunhafiza": "emma", "takvim": "emma", "tarz": "emma", "ton": "emma", "netlestir": "emma",
    "gun": "emma", "acil": "emma", "sohbet": "emma",
    # Zoe — mesaj asistanı
    "zoe": "zoe", "kandirma": "zoe",
    # Sophia — araştırma: dışarı çıkmayı bilmek, söylentiyi kaynağa karşı tartmak, yeni kaynağı kabul
    "disari": "sophia", "teyit": "sophia", "kabul": "sophia",
    # Lexi — dil ve belge
    "kavanoz": "lexi", "metin": "lexi", "kutuphane": "lexi", "odev": "lexi",
    # Chloe — veri ve hesap
    "hesap": "chloe", "oyun": "chloe", "ilce": "chloe", "hava": "chloe", "is": "chloe", "kredi": "chloe", "siparis": "chloe",
    # EK BOT — kripto ve borsa dili
    "borsa": "ekbot",
    # Mike — takım lideri: kurala sadakat, ısrara boyun eğmeme, yönetim
    "kural": "mike", "itiraz": "mike", "yonetim": "mike", "lig": "mike",
    # Luna — tasarım ve hikâye: kurgu evrenler
    "evren": "luna",
    # Jack — mühendis: oyun atölyesi (denge, labirent, olasılık)
    "atolye": "jack",
    # Chloe — kasabanın görünmeyen damarları: neden zinciri, gecikme, karşı olgu (veri ve benzetim)
    "damar": "chloe",
    # Kasaba 1/2 aileleri
    "matematik": "chloe", "yarisma": "lexi", "tv": "lexi", "arsiv": "lexi", "turizm": "sophia", "adliye": "mike",
    # Kasaba 2.6 (2026-12-06)
    "zincir": "chloe", "ticaret": "chloe", "ozduzelt": "chloe", "uzlasma": "mike", "donem": "emma", "yerinde": "sophia",
    # 2026-12-10: Kasaba Ağı (arama) Sophia'nın, Kasaba Taşları Jack'in (oyun atölyesi), Büyük Yarışma Lexi'nin (yarışma)
    "ag": "sophia", "tas": "jack", "buyuk": "lexi",
    "deprem": "emma", "takim": "mike", "hataavi": "sophia", "yillar": "chloe", "sehir": "emma",
    # Ajan ofisleri: her ajan kendi ofisinin işiyle (kurgu_ofis.py)
    **{f"ofis-{a}": a for a in ("chloe", "luna", "maya", "grace", "emma", "david", "mike", "leo", "nora", "iris", "jack", "zoe",
                                 "vera", "lexi", "ekbot", "sophia")},
    "iliski": "emma", "zaman": "chloe", "yanlis": "sophia", "sahne": "lexi", "kisi": "emma", "baglam": "lexi", "olay": "lexi",
}
DEFAULT_AJAN = "emma"
K, LO, HI, WEAK_BONUS, MIN_N = 1.5, 0.75, 1.5, 1.2, 5


def prompt_of(item: dict) -> str:
    """Eğitim biçimiyle aynı: Bilgi satırı + geçmiş turlar + 'Kullanıcı: soru\\nOrion:'"""
    from .chat import PROMPT_BOT, USER
    from .dialogs import format_dialog
    from .knowledge_line import knowledge_line
    kl = knowledge_line(item["bilgi"]) if item.get("bilgi") else None
    hist = "".join(format_dialog(q, a) + "\n" for q, a in item.get("gecmis") or [])
    return (kl + "\n" if kl else "") + hist + f"{USER}{item['soru']}\n{PROMPT_BOT}"


def interleave(items: list[dict], rng: random.Random) -> list[dict]:
    """Alanları sırayla dizer: süre biterse bile her alandan benzer sayıda soru sorulmuş olur"""
    by: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        by[it["alan"]].append(it)
    for v in by.values():
        rng.shuffle(v)
    out, i = [], 0
    while any(i < len(v) for v in by.values()):
        out += [v[i] for _, v in sorted(by.items()) if i < len(v)]
        i += 1
    return out


def ajan_karnesi(alan: dict[str, dict]) -> dict[str, dict]:
    by: dict[str, list[tuple[int, float, float]]] = defaultdict(list)
    for a, r in alan.items():
        by[ALAN_AJAN.get(a, DEFAULT_AJAN)].append((r["n"], r["puan"], r["tam"]))
    out = {}
    for ag, xs in sorted(by.items()):
        n = sum(x[0] for x in xs)
        out[ag] = {"n": n, "puan": round(sum(x[0] * x[1] for x in xs) / n, 3), "tam": round(sum(x[0] * x[2] for x in xs) / n, 3),
                   "alanlar": sorted(a for a in alan if ALAN_AJAN.get(a, DEFAULT_AJAN) == ag)}
    return out


def carpanlar(alan: dict[str, dict], ajan: dict[str, dict]) -> tuple[dict[str, float], str | None]:
    ok = {a: r for a, r in alan.items() if r["n"] >= MIN_N}
    if not ok:
        return {}, None
    n = sum(r["n"] for r in ok.values())
    mean = sum(r["n"] * r["puan"] for r in ok.values()) / n
    sure = {g: r for g, r in ajan.items() if r["n"] >= MIN_N}
    weak = min(sure, key=lambda g: (sure[g]["puan"], g)) if sure else None
    out = {}
    for a, r in sorted(alan.items()):
        if r["n"] < MIN_N:
            out[a] = 1.0
            continue
        m = min(HI, max(LO, 1 + K * (mean - r["puan"])))
        if weak and ALAN_AJAN.get(a, DEFAULT_AJAN) == weak:
            m = min(HI, m * WEAK_BONUS)
        out[a] = round(m, 3)
    return out, weak


def run(items: list[dict], answer, minutes: float, seed: int = 7) -> dict:
    """answer(prompt) → cevap. Süre biterse sorulanlarla karne çıkar."""
    order = interleave(items, random.Random(seed))
    end = time.time() + minutes * 60
    asked, answers, log = [], [], []
    for it in order:
        if time.time() > end:
            break
        a = answer(prompt_of(it))
        asked.append(it)
        answers.append(a)
        log.append({"tur": it["tur"], "soru": it["soru"], "cevap": a, "altin": it["altin"], "puan": round(score(it, a), 3)})
    alan = karne(asked, answers)
    ajan = ajan_karnesi(alan)
    carp, weak = carpanlar(alan, ajan)
    return {"soru": len(asked), "toplam": len(items), "alan": alan, "ajan": ajan, "en_zayif": weak, "carpan": carp,
            "cevaplar": log}


def main() -> None:
    ap = argparse.ArgumentParser(description="Öz sınav: sohbet modeli Sınav Salonu'nda; alan/ajan karnesi ve aile çarpanı")
    ap.add_argument("items", help="sinav_salonu çıktısı (.jsonl)")
    ap.add_argument("model", help="model.bin + tokenizer.json bulunan klasör (Release'ten)")
    ap.add_argument("out", help="sonuç (.json); yanına carpan.json da yazılır")
    ap.add_argument("--dakika", type=float, default=120)
    ap.add_argument("--max-new", type=int, default=70)
    a = ap.parse_args()
    from .bpe import BPE
    from .chat import generate
    from .export import load_quantized
    md = Path(a.model)
    model, bpe = load_quantized(md / "model.bin"), BPE.load(md / "tokenizer.json")
    items = [json.loads(x) for x in Path(a.items).read_text(encoding="utf-8").splitlines() if x.strip()]
    res = run(items, lambda p: generate(model, bpe, p, max_new=a.max_new), a.dakika)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    Path(a.out).with_name("carpan.json").write_text(
        json.dumps({"carpan": res["carpan"], "en_zayif": res["en_zayif"], "soru": res["soru"]}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("soru", "toplam", "en_zayif", "ajan", "carpan")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
