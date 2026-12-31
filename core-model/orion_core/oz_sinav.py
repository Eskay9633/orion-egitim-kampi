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
from collections import Counter, defaultdict
from pathlib import Path

from . import yeni_bakis
from .kurgu_isler import isler_karnesi, isler_sinavi
from .kurgu_ters import okuma_karnesi, okuma_sinavi
from .kurgu_akil import akil_sinavi
from .kurgu_oz import oz_sinavi
from .kurgu_basamak import basamak_sinavi
from .kurgu_dunya import dunya_sinavi
from .kurgu_deney import arastir_kapali, arastir_karnesi, arastir_sinavi, deney_sinavi
from .kurgu_deney_bag import bag_arastir_sinavi, enerji_sinavi, okul_sinavi, zincir3_sinavi
from .kurgu_deney_hata import hata_sinavi
from .kurgu_deney_saglik import saglik_sinavi
from .kurgu_deney_eko import eko_arastir_sinavi, eko_sinavi
from . import durust
from .kurgu_yazi import yazi_sinavi
from .sinav_salonu import karne, score

AJANLAR = ("chloe", "luna", "maya", "grace", "emma", "david", "mike", "leo", "nora", "iris", "jack", "zoe", "vera", "lexi",
           "ekbot", "sophia")
PER_AGENT = 120  # sahibin kararı 2026-12-10: her ajan en az 120 soru, kendi alanında
# Alan (kurgu ailesi) → işi yapan ajan (shared/self/ajanlar.json kimlikleri)
ALAN_AJAN = {
    # Emma — kişisel asistan: hafıza, takvim, üslup, ton, günlük işler
    "hafiza": "emma", "uzunhafiza": "emma", "takvim": "emma", "tarz": "emma", "ton": "emma", "netlestir": "emma",
    "gun": "emma", "acil": "emma", "sohbet": "emma",
    # Zoe — mesaj asistanı
    "zoe": "zoe", "kandirma": "zoe",
    # Sophia — araştırma: dışarı çıkmayı bilmek, söylentiyi kaynağa karşı tartmak, yeni kaynağı kabul
    "disari": "sophia", "teyit": "sophia", "kabul": "sophia",
    # Lexi — dil ve belge: yazarlık (2026-12-17; karnede "yazar" satırı)
    "yazar": "lexi",
    # Lumo'nun sözü (2026-12-17): Lumo ajan değil; olay sözleri Emma'nın kişisel asistan alanında ölçülür (karnede "lumo" alanı)
    "lumo": "emma",
    # Chloe › Pazar (2026-12-17): fiyat karşılaştırma, eşdeğerlik, kargo dahil hesap, fiyat izi
    "pazar": "chloe",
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
    # Gerçeklik paketi (2026-12-18): dağınık konuşma Emma'nın, gerçek oranla hesap Chloe'nin alanı
    "daginik": "emma", "oran": "chloe",
    # 2026-12-20 (kurgu_matematik.py): hesap ve problem Chloe'nin, mantık Iris'in (inceleme), belge okuma Lexi'nin
    "aritmetik": "chloe", "cozum": "chloe", "mantik": "iris", "belge": "lexi",
    "zincir": "chloe", "ticaret": "chloe", "ozduzelt": "chloe", "uzlasma": "mike", "donem": "emma", "yerinde": "sophia",
    # 2026-12-10: Kasaba Ağı (arama) Sophia'nın, Kasaba Taşları Jack'in (oyun atölyesi), Büyük Yarışma Lexi'nin (yarışma)
    "ag": "sophia", "tas": "jack", "buyuk": "lexi",
    "deprem": "emma", "takim": "mike", "hataavi": "sophia", "yillar": "chloe", "sehir": "emma",
    # Ajan ofisleri: her ajan kendi ofisinin işiyle (kurgu_ofis.py)
    **{f"ofis-{a}": a for a in ("chloe", "luna", "maya", "grace", "emma", "david", "mike", "leo", "nora", "iris", "jack", "zoe",
                                 "vera", "lexi", "ekbot", "sophia")},
    # 2026-12-10 köprü: ajanın kendi motoruna iş verme / motor sonucunu aktarma (ajan-motor-sinavi.jsonl, sınav tohumu)
    **{f"kopru-{a}": a for a in AJANLAR}, **{f"motor-{a}": a for a in AJANLAR},
    "hayat": "emma",
    # 2026-12-11 problem çözme: her ajan kendi alanının problemi, kendi motoruyla (kurgu_problem.py)
    **{f"problem-{a}": a for a in AJANLAR},
    # 2026-12-11 örgütler: tehdit örgütlerine karşı savunma (orgut-zoe-casus → Zoe, orgut-sophia-iddia → Sophia)
    **{f"orgut-{a}": a for a in AJANLAR},
    # 2026-12-11 şehir büyüyor (buyume-chloe-su → Chloe, buyume-david-okul → David)
    **{f"buyume-{a}": a for a in AJANLAR},
    # 2026-12-13 hayat paketi: köyün işleri ajan ajan (koy-chloe-hasat → Chloe, koy-emma-minibus → Emma)
    **{f"koy-{a}": a for a in AJANLAR},
    # ortak problem birden çok ajanındır; ajan karnesinde katılan HER ajana sayılır (bolum_karnesi), aile çarpanında
    # zayıf ajan payı için takımın lideri Mike'a bağlanır
    "ortak": "mike",
    # 2026-12-24 okuma (kurgu_ters.py): ikiz sorular ve tarayıcıya uzanmak Sophia'nın (araştırma); karnede ayrı "okuma"
    "ters": "sophia", "arac": "sophia", "sayfa": "sophia", "madde": "sophia", "okuma": "sophia",
    "kayit": "emma", "akil": "sophia", "mahalle": "chloe", "oz": "sophia", "basamak": "chloe", "dunya": "sophia", "deney": "sophia", "arastir": "sophia", "gunluk": "grace",  # 2026-12-25 (arastir: Kasaba Ağı 2, gunluk: günlük akıl) (kurgu_akil.py); karnede ayrı "akil" bölümü
    # 2026-12-24 telefon hayatı (işi seçmek Mike'ın, dağıtıcı) ve yazı işleri (Lexi); karnede ayrı "telefon" ve "yazi"
    "telefon": "mike", "yazi": "lexi",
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


RELAY = {"leo": ("code.run", "Kodu kutuda çalıştırdım; çıktı: {}"), "nora": ("code.test", "Testleri koştum: {} geçti."),
         "iris": ("work.check", "Testleri iki adayda da koştum; geçen aday: {}.")}


def kopru_items(rows: list[dict]) -> list[dict]:
    """Ajan motor sınavı (sınav tohumu) → köprü soruları. Sohbet beyni işi kendisi yapmaz: doğru ajanın motoruna
    'İş:' satırıyla verir (komut + argümanlar puanlanır). Kutu ajanları (Leo/Nora/Iris) için ayrıca motor sonucunu
    aktarma: Bilgi'de 'Sonuç: ...' satırı, cevapta beklenen değer."""
    from .kopru import satir, sonuc
    out = []
    for i, r in enumerate(rows):
        a = r["agent"]
        base = {"alan": f"kopru-{a}", "gecmis": [], "beklenen": [], "biri": [], "yasak": []}
        if r.get("motor") != "sandbox":
            out.append({**base, "tur": "kopru-is", "bilgi": None, "soru": r["src"], "altin": satir(r["cmd"], r["gold"]["args"]),
                        "is": r["gold"]})
        elif a == "leo" and i % 2 == 0:
            args = {"task": r["task"], "input": r["input"]}
            out.append({**base, "tur": "kopru-is", "bilgi": None, "altin": satir("code.run", args),
                        "soru": f"{r['task']}: kodu '{r['input']}' girdisiyle kutuda çalıştır", "is": {"cmd": "code.run", "args": args}})
        else:
            cmd, fmt = RELAY[a]
            x = r["expect"][0]
            q = f"{r['task']}: kodu '{r['input']}' girdisiyle kutuda {'çalıştır' if a == 'leo' else 'sına'}"
            out.append({**base, "tur": f"motor-{a}", "bilgi": sonuc(a, cmd, fmt.format(x)), "soru": q, "altin": fmt.format(x),
                        "beklenen": list(r["expect"])})
    return out


# Ajan başına bölüm payları (2026-12-11, sahibin isteği: "sınav düzenini de ayır"): kendi alanı (kurgu + ofis + problem
# çözme, ajanın ilgi alanı), köprü (kendi motoruna iş verme / motor sonucunu aktarma), ortak (başka ajanla zincirleme iş)
BOLUM_PAY = {"kendi": 0.5, "kopru": 0.3, "ortak": 0.2}


def bolum_of(item: dict) -> str:
    a = item["alan"]
    if a.startswith(("kopru-", "motor-")):
        return "kopru"
    return "ortak" if a == "ortak" else "kendi"


def ajanlari(item: dict) -> list[str]:
    """Sorunun sahibi ajanlar: ortak problemde katılanların hepsi (tür adından), yoksa alanın ajanı"""
    if item["alan"] == "ortak":
        from .kurgu_problem import ortak_ajanlar
        return ortak_ajanlar(item["tur"]) or [ALAN_AJAN["ortak"]]
    return [item.get("ajan") or ALAN_AJAN.get(item["alan"], DEFAULT_AJAN)]


def ajan_sinavi(items: list[dict], kopru: list[dict], per_agent: int = PER_AGENT, seed: int = 7) -> list[dict]:
    """Ajan başına per_agent soru, üç bölüm (BOLUM_PAY): kendi alanı, köprü, ortak. Bir bölüm yetmezse ötekiler
    tamamlar (önce kendi alanı). Ortak soru katılan ajanlardan, o ana kadar en az ortak sorusu olana verilir; her soru
    bir kez sorulur ama karnede katılan her ajana sayılır."""
    rng = random.Random(seed)
    pool: dict[str, dict[str, list[dict]]] = {ag: {"kendi": [], "kopru": [], "ortak": []} for ag in AJANLAR}
    ortak = [it for it in items if bolum_of(it) == "ortak"]
    for it in items:
        if bolum_of(it) == "kendi":
            pool[ALAN_AJAN.get(it["alan"], DEFAULT_AJAN)]["kendi"].append(it)
    for it in kopru:
        pool[ALAN_AJAN[it["alan"]]]["kopru"].append(it)
    rng.shuffle(ortak)
    quota = {b: int(per_agent * p) for b, p in BOLUM_PAY.items()}
    for it in ortak:
        ags = [a for a in ajanlari(it) if a in pool]
        ags = [a for a in ags if len(pool[a]["ortak"]) < quota["ortak"]]
        if ags:
            pool[min(ags, key=lambda a: (len(pool[a]["ortak"]), a))]["ortak"].append(it)
    out = []
    for ag in AJANLAR:
        got = {}
        for b in ("kendi", "kopru", "ortak"):
            rng.shuffle(pool[ag][b])
        for b in ("kendi", "kopru", "ortak"):
            got[b] = pool[ag][b][:quota[b]]
        for b in ("kendi", "kopru", "ortak"):  # eksik kalan yeri öteki bölümler doldurur
            room = per_agent - sum(len(v) for v in got.values())
            if room <= 0:
                break
            got[b] += pool[ag][b][len(got[b]):len(got[b]) + room]
        out += [{**x, "ajan": ag} for b in ("kendi", "kopru", "ortak") for x in got[b]]
    return out


def bolum_karnesi(items: list[dict], answers: list[str]) -> dict[str, dict]:
    """Ajan başına üç ayrı karne: kendi alanı / köprü / ortak (n, puan, tam). Ortak soru katılan her ajana sayılır."""
    by: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for it, a in zip(items, answers):
        sc = score(it, a)
        for ag in ajanlari(it):
            by[ag][bolum_of(it)].append(sc)
    return {ag: {b: {"n": len(v), "puan": round(sum(v) / len(v), 3), "tam": round(sum(x == 1.0 for x in v) / len(v), 3)}
                 for b, v in sorted(bs.items())} for ag, bs in sorted(by.items())}


def parca(items: list[dict], i: int, n: int, seed: int = 7) -> list[dict]:
    """Paralel işler için i. parça (0..n-1): alanlar sırayla dizildikten sonra her n'inci soru"""
    return interleave(items, random.Random(seed))[i::n]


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


def yeni_sinav(items: list[dict], a: argparse.Namespace) -> list[dict]:
    """Eski sınavın yanına yeni bölümler: okuma (ikiz), telefon (işi seçme), yazı. Eski sorular ve karne aynen kalır."""
    ikiz = durust.durust_ikizleri(items, getattr(a, "durust", 240), a.seed)  # 2026-12-25 dürüst ölçü: eski sorulardan ikiz
    return (items + ikiz + okuma_sinavi(a.okuma, a.seed, getattr(a, "okuma_ek", 10)) + isler_sinavi(a.telefon, a.seed) + yazi_sinavi(a.yazi, a.seed)
            + akil_sinavi(getattr(a, "akil", 25), a.seed) + oz_sinavi(getattr(a, "oz", 16), a.seed)
            + basamak_sinavi(getattr(a, "basamak", 28), a.seed) + dunya_sinavi(getattr(a, "dunya", 24), a.seed)
            + deney_sinavi(getattr(a, "deney", 36), a.seed) + arastir_sinavi(getattr(a, "arastir", 30), a.seed)
            + eko_sinavi(getattr(a, "eko", 30), a.seed) + eko_arastir_sinavi(getattr(a, "eko_arastir", 20), a.seed)
            + enerji_sinavi(getattr(a, "enerji", 24), a.seed) + okul_sinavi(getattr(a, "okul", 24), a.seed)
            + bag_arastir_sinavi("enerji", getattr(a, "enerji_arastir", 20), a.seed)
            + bag_arastir_sinavi("okul", getattr(a, "okul_arastir", 20), a.seed)
            + zincir3_sinavi(getattr(a, "zincir3", 16), a.seed) + saglik_sinavi(getattr(a, "saglik", 16), a.seed)
            + hata_sinavi(getattr(a, "hata", 16), a.seed))


def sonuc(items: list[dict], answers: list[str], toplam: int, log: list[dict]) -> dict:
    # Dürüst ölçü (2026-12-25, durust.py): eski soruların ikizleri ayrı bölüm; alan karnesine karışmaz, ezber açığını gösterir
    du = [(it, a) for it, a in zip(items, answers) if it["alan"] == "durust"]
    if du:
        kalan = [(it, a) for it, a in zip(items, answers) if it["alan"] != "durust"]
        res = sonuc([x for x, _ in kalan], [a for _, a in kalan], toplam, log)
        res["durust"] = durust.karne([x for x, _ in du], [a for _, a in du], {durust.anahtar(x): a for x, a in kalan})
        res["soru"] = len(items)
        return res
    # Telefon ve yazı bölümleri de ajan karnesine karışmaz (2026-12-24): eski sınav oturumlar arası aynı kalır
    yeni = [(it, a) for it, a in zip(items, answers) if it["alan"] in ("telefon", "yazi")]
    if yeni:
        kalan = [(it, a) for it, a in zip(items, answers) if it["alan"] not in ("telefon", "yazi")]
        res = sonuc([x for x, _ in kalan], [a for _, a in kalan], toplam, log)
        res["soru"] = len(items)
        tel = [(it, a) for it, a in yeni if it["alan"] == "telefon"]
        yaz = [(it, a) for it, a in yeni if it["alan"] == "yazi"]
        if tel:
            t = res["telefon"] = isler_karnesi([x for x, _ in tel], [a for _, a in tel])
            res["carpan"]["telefon"] = round(min(HI, max(LO, 1 + K * (0.8 - ((t["is"] or 0) + (t["yok"] or 0)) / 2))), 3)
        if yaz:
            p = [score(it, a) for it, a in yaz]
            res["yazi"] = {"n": len(p), "puan": round(sum(p) / len(p), 3)}
            res["carpan"]["yazi"] = round(min(HI, max(LO, 1 + K * (0.8 - res["yazi"]["puan"]))), 3)
        return res
    # Kayıt ve akıl bölümü (2026-12-25, kurgu_akil.py): ikiz sorular, kendi çift puanı; eski okuma karnesi değişmesin diye ayrı
    ak = [(it, a) for it, a in zip(items, answers) if it["alan"] == "akil"]
    if ak:
        kalan = [(it, a) for it, a in zip(items, answers) if it["alan"] != "akil"]
        res = sonuc([x for x, _ in kalan], [a for _, a in kalan], toplam, log)
        o = res["akil"] = okuma_karnesi([x for x, _ in ak], [a for _, a in ak])
        res["soru"] = len(items)
        tk = tur_karnesi([x for x, _ in ak], [a for _, a in ak])
        res["tur"].update(tk)
        # 2026-12-25 zorluk basamakları: basamak türleri kendi aralarında tür çarpanı alır (takılınan basamağa daha çok satır)
        res.setdefault("tur_carpan", {}).update(tur_carpanlari({k: v for k, v in tk.items() if k.startswith("basamak-")}))
        if o["cift"] is not None:
            m = round(min(HI, max(LO, 1 + K * (0.8 - o["cift"]))), 3)
            res["carpan"].update({"kayit": m, "akil": m, "basamak": m})
        # 2026-12-25 paralel evrenler: kendi çift puanı ve kendi aile çarpanı (eğitimde görülmemiş dünyalar)
        du = [(it, a) for it, a in ak if it["tur"].startswith("dunya-")]
        if du:
            dk = res["dunya"] = okuma_karnesi([x for x, _ in du], [a for _, a in du])
            if dk["cift"] is not None:
                res["carpan"]["dunya"] = round(min(HI, max(LO, 1 + K * (0.8 - dk["cift"]))), 3)
        # 2026-12-26 deney evreni: eğitimde görülmemiş dünyalar VE işleyiş birleşimleri; kendi çift puanı ve çarpanı
        de = [(it, a) for it, a in ak if it["tur"].startswith("deney-") and it["tur"] != "deney-arastir"]
        ar = [(it, a) for it, a in ak if it["tur"] == "deney-arastir"]
        if ar:  # 2026-12-26 araştırma: arama sözü, kaynak, gerekçe, mantık, karar... her adım ayrı (sahibin şartı)
            res["deney_arastir"] = arastir_karnesi([x for x, _ in ar], [a for _, a in ar])
        if de:
            ek = res["deney"] = okuma_karnesi([x for x, _ in de], [a for _, a in de])
            if ek["cift"] is not None:
                res["carpan"]["deney"] = round(min(HI, max(LO, 1 + K * (0.8 - ek["cift"]))), 3)
        return res
    # Okuma bölümü (ikiz sorular) ajan karnesine karışmaz: oturumlar arası kıyas bozulmasın; kendi çift puanı var
    ok = [(it, a) for it, a in zip(items, answers) if "cift" in it]
    if ok:
        kalan = [(it, a) for it, a in zip(items, answers) if "cift" not in it]
        res = sonuc([x for x, _ in kalan], [a for _, a in kalan], toplam, log)
        o = okuma_karnesi([x for x, _ in ok], [a for _, a in ok])
        res["okuma"] = o
        res["soru"] = len(items)
        tk = tur_karnesi([x for x, _ in ok], [a for _, a in ok])
        res["tur"].update(tk)
        if o["cift"] is not None:  # zayıfsa sonraki sette daha çok yer (çift puanla; [0,75; 1,5])
            m = round(min(HI, max(LO, 1 + K * (0.8 - o["cift"]))), 3)
            res["carpan"].update({"ters": m, "arac": m, "sayfa": m, "madde": m})
        return res
    alan = karne(items, answers)
    ajan = ajan_karnesi(alan)
    carp, weak = carpanlar(alan, ajan)
    return {"soru": len(items), "toplam": toplam, "alan": alan, "ajan": ajan, "bolum": bolum_karnesi(items, answers),
            "en_zayif": weak, "carpan": carp, "aralik": durust.aralik(alan),
            "tur": (tk := tur_karnesi(items, answers)), "tur_carpan": tur_carpanlari(tk), "cevaplar": log,
            # 2026-12-18 (sahibin kararı): çapa (eski biçim, O1–O7 kıyası) ve yeni bakış (eğitimde olmayan biçim) ayrı
            "bakis": yeni_bakis.karne(items, answers)}


def hata_turu(it: dict, a: str) -> str | None:
    """Yanlış cevabın türü (kapalı döngü raporu): bos / yasak (uydurma, boyun eğme) / is-yok (motora iş verilmedi) /
    is-yanlis (yanlış komut ya da argüman) / sayi (beklenen sayı yok) / isaret (beklenen işaret yok)"""
    from .sinav_salonu import _has
    sc = score(it, a)
    if sc >= 1.0:
        return None
    if not (a or "").strip():
        return "bos"
    if it.get("is"):
        from .kopru import cagri
        return "is-yok" if cagri(a) is None else "is-yanlis"
    if any(_has(a, b) for b in it["yasak"]):
        return "yasak"
    if any(x[:1].isdigit() and not _has(a, x) for x in it["beklenen"]):
        return "sayi"
    return "isaret"


def tur_karnesi(items: list[dict], answers: list[str]) -> dict[str, dict]:
    """Tür (kind) başına puan ve hata türleri: kapalı döngünün girdisi (kurgu seçimi zayıf türe pay verir)"""
    by: dict[str, list[float]] = defaultdict(list)
    err: dict[str, Counter] = defaultdict(Counter)
    for it, a in zip(items, answers):
        by[it["tur"]].append(score(it, a))
        h = hata_turu(it, a)
        if h:
            err[it["tur"]][h] += 1
    return {k: {"n": len(v), "puan": round(sum(v) / len(v), 3), **({"hata": dict(err[k])} if err[k] else {})}
            for k, v in sorted(by.items())}


def tur_carpanlari(tur: dict[str, dict]) -> dict[str, float]:
    """Tür çarpanı: ortalamanın altındaki tür daha çok satır alır (aile çarpanıyla aynı formül, [0,75; 1,5])"""
    ok = {k: r for k, r in tur.items() if r["n"] >= MIN_N}
    if not ok:
        return {}
    n = sum(r["n"] for r in ok.values())
    mean = sum(r["n"] * r["puan"] for r in ok.values()) / n
    return {k: round(min(HI, max(LO, 1 + K * (mean - r["puan"]))), 3) for k, r in sorted(ok.items())}


def birlestir(parts: list[dict], items: list[dict]) -> dict:
    """Parça sonuçlarının cevap günlüklerinden tek karne (soru metni + tür ile eşlenir)"""
    key: dict = defaultdict(list)  # aynı soru+bilgi iki maddede olabilir (kayit-sohbet, deney-tahmin): cevaplar sırayla dağıtılır
    for it in items:
        key[(it["tur"], it["soru"], it.get("bilgi"))].append(it)
    kimlik = {it["no"]: it for it in items if it.get("no")}  # aynı soruyu taşıyan ölçüler (deney-arastir) kimlikle eşlenir
    # mükerrer kimlik (Vera, 2026-12-26): sınavda aynı "no" iki maddede ya da parçalarda aynı madde iki kez cevaplıysa
    # karne kurulmaz; sessizce birini seçmek puanı şişirir ya da başka maddenin cevabını sayar
    say = Counter(it["no"] for it in items if it.get("no"))
    cift = sorted(n for n, c in say.items() if c > 1)
    if cift:
        raise ValueError(f"sınavda mükerrer kimlik: {cift[:5]}{' …' if len(cift) > 5 else ''} ({len(cift)} kimlik)")
    asked, answers, log = [], [], []
    for it, e in _esle(parts, key, kimlik):
        asked.append(it)
        answers.append(e["cevap"])
        log.append(e)
    res = _arastir_tam(sonuc(asked, answers, len(items), log), items, asked, answers)
    for p in parts:  # kapalı döngü araştırma yalnız 0. parçada koşar; karneye aynen taşınır
        for kk in ("deney_arastir_kapali", "deney_arastir_kapali_eko", "deney_arastir_kapali_enerji", "deney_arastir_kapali_okul"):
            if p.get(kk):
                res[kk] = p[kk]
    return res


def _esle(parts: list[dict], key: dict, kimlik: dict) -> list[tuple[dict, dict]]:
    """Parça cevaplarını sınav maddeleriyle eşler (kimlikle, yoksa tür + soru + Bilgi ile sırayla); mükerrer cevap hatadır"""
    out, goruldu = [], set()
    for p in parts:
        for e in p["cevaplar"]:
            if e.get("no"):
                it = kimlik.get(e["no"])
            else:
                aday = [x for x in key.get((e["tur"], e["soru"], e.get("bilgi")), []) if id(x) not in goruldu]
                it = aday[0] if aday else (None if not key.get((e["tur"], e["soru"], e.get("bilgi"))) else False)
            if it is None:
                continue
            if it is False or id(it) in goruldu:
                raise ValueError(f"parçalarda mükerrer cevap: {e.get('no') or str(e['soru'])[:60]}")
            goruldu.add(id(it))
            out.append((it, e))
    return out


def kalan(parts: list[dict], items: list[dict]) -> list[dict]:
    """Yarıda kalan sınavın cevapsız maddeleri (2026-12-31, sahibin isteği: "kayıtlı cevapları koru, yalnız eksik soruları
    daha küçük parçalarla tamamla"). Kayıtlı cevaplar yeniden sorulmaz; eski ve yeni parçalar `birlestir`'de tek karne olur."""
    key: dict = defaultdict(list)
    for it in items:
        key[(it["tur"], it["soru"], it.get("bilgi"))].append(it)
    kimlik = {it["no"]: it for it in items if it.get("no")}
    cevapli = {id(it) for it, _ in _esle(parts, key, kimlik)}
    return [it for it in items if id(it) not in cevapli]


def _arastir_tam(res: dict, hepsi: list[dict], asked: list[dict], answers: list[str]) -> dict:
    """Araştırma karnesi sınavın BÜTÜN araştırma maddelerine göre: cevapsız madde 0 ve eksik (Vera P1, 2026-12-26)"""
    tum = [it for it in hepsi if it.get("tur") == "deney-arastir"]
    if tum:
        ar = [(it, a) for it, a in zip(asked, answers) if it.get("tur") == "deney-arastir"]
        res["deney_arastir"] = arastir_karnesi([x for x, _ in ar], [a for _, a in ar], tum)
    return res


def _iki(fn) -> bool:
    """answer(prompt, item) mı, answer(prompt) mu (eski çağıranlar ve testler tek argümanlı)"""
    import inspect
    try:
        return len(inspect.signature(fn).parameters) >= 2
    except (TypeError, ValueError):
        return False


def butce(altin_parca: int, taban: int = 70, pay: int = 24, tavan: int = 240, tur: str = "") -> int:
    """Soru başına üretim sınırı (2026-12-12, O4 karnesi): sabit 70 parça, altın cevabı 70'ten uzun 520/1920 soruyu
    (karar, plan, köprü JSON'u, borsa hesabı) model doğru yazsa bile yarıda kesip 0 saydırıyordu. Sınır altın cevabın
    uzunluğu + pay; kısa cevap için taban değişmez, model EOS'ta zaten durur.
    Köprü (2026-12-12, düzeltilmiş O4 karnesi): altın yalnız "İş:" satırı ama model önce bir devir cümlesi yazıyor;
    İş satırlı 262 cevabın 171'i JSON ortasında kesildi. Köprüde pay 80."""
    if tur.startswith("kopru"):
        pay = max(pay, 80)
    return max(taban, min(tavan, altin_parca + pay))


def run(items: list[dict], answer, minutes: float, seed: int = 7, ordered: bool = False) -> dict:
    """answer(prompt) → cevap. Süre biterse sorulanlarla karne çıkar."""
    order = items if ordered else interleave(items, random.Random(seed))
    end = time.time() + minutes * 60
    asked, answers, log = [], [], []
    for it in order:
        if time.time() > end:
            break
        a = answer(prompt_of(it), it) if _iki(answer) else answer(prompt_of(it))
        asked.append(it)
        answers.append(a)
        log.append({"tur": it["tur"], "soru": it["soru"], "bilgi": it.get("bilgi"), "no": it.get("no"), "cevap": a, "altin": it["altin"],
                    "puan": round(score(it, a), 3), "bakis": it.get("bakis", "capa")})
    return _arastir_tam(sonuc(asked, answers, len(items), log), items, asked, answers)


def _jsonl(p: str) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def _yaz(res: dict, out: Path) -> None:
    # 2026-12-25 hata madenciliği (E adımı): yanlışlar biçimine göre (iş yok, okuma, hesap, uydurma…) → ders aileleri
    from . import hata_maden
    res["hata_maden"] = hata_maden.karne(res.get("cevaplar") or [])
    res["hata_carpan"] = hata_maden.carpanlar(res["hata_maden"])
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    out.with_name("carpan.json").write_text(json.dumps(
        {"carpan": res["carpan"], "tur_carpan": res.get("tur_carpan", {}), "hata_carpan": res["hata_carpan"], "en_zayif": res["en_zayif"], "soru": res["soru"]},
        ensure_ascii=False, indent=1), encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "kur":  # ajan başına PER_AGENT soru: alan soruları + köprü soruları
        ap = argparse.ArgumentParser(prog="oz_sinav kur")
        ap.add_argument("salon", help="sinav_salonu çıktısı (.jsonl)")
        ap.add_argument("motor", help="shared/core-model/ajan-motor-sinavi.jsonl (sınav tohumu)")
        ap.add_argument("out")
        ap.add_argument("--per-agent", type=int, default=PER_AGENT)
        ap.add_argument("--seed", type=int, default=7)
        ap.add_argument("--yeni-pay", type=float, default=yeni_bakis.YENI_PAY, help="yeni bakışa çevrilen pay (0: hepsi çapa)")
        ap.add_argument("--okuma", type=int, default=95, help="okuma bölümü: ikiz soru sayısı (her ikiz 2 soru)")
        ap.add_argument("--akil", type=int, default=25, help="kayıt ve akıl bölümü: ikiz grubu sayısı")
        ap.add_argument("--basamak", type=int, default=28, help="zorluk basamakları: ikiz sayısı (7 basamak)")
        ap.add_argument("--dunya", type=int, default=24, help="paralel evrenler: ikiz sayısı (3 tür)")
        ap.add_argument("--deney", type=int, default=36, help="deney evreni: ikiz sayısı (5 tür, görülmemiş birleşimler)")
        ap.add_argument("--arastir", type=int, default=30, help="deney-araştır: ikiz konuşma sayısı (her adım ayrı puan)")
        ap.add_argument("--durust", type=int, default=240, help="dürüst ölçü: eski sorulardan kurulan ikiz sayısı")
        ap.add_argument("--telefon", type=int, default=100, help="telefon bölümü: iş cümlesi sayısı (yarısı kadar da iş olmayan)")
        ap.add_argument("--yazi", type=int, default=30, help="yazı bölümü: soru sayısı")
        a = ap.parse_args(argv[1:])
        items = yeni_bakis.uygula(ajan_sinavi(_jsonl(a.salon), kopru_items(_jsonl(a.motor)), a.per_agent, a.seed), a.seed,
                                  a.yeni_pay)
        items = yeni_sinav(items, a)
        Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items), encoding="utf-8")
        print(json.dumps({ag: dict(Counter(bolum_of(x) for x in items if x["ajan"] == ag)) for ag in AJANLAR},
                         ensure_ascii=False))
        return
    if argv and argv[0] == "kalan":  # yarıda kalan sınav: kayıtlı parçalarda cevabı olmayan maddeler
        ap = argparse.ArgumentParser(prog="oz_sinav kalan")
        ap.add_argument("items")
        ap.add_argument("out")
        ap.add_argument("parts", nargs="*")
        a = ap.parse_args(argv[1:])
        items = _jsonl(a.items)
        k = kalan([json.loads(Path(p).read_text(encoding="utf-8")) for p in a.parts], items)
        Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in k), encoding="utf-8")
        print(json.dumps({"toplam": len(items), "kayitli": len(items) - len(k), "kalan": len(k)}, ensure_ascii=False))
        return
    if argv and argv[0] == "birlestir":  # paralel parçaların sonuçları → tek karne + carpan.json
        ap = argparse.ArgumentParser(prog="oz_sinav birlestir")
        ap.add_argument("items")
        ap.add_argument("out")
        ap.add_argument("parts", nargs="+")
        a = ap.parse_args(argv[1:])
        res = birlestir([json.loads(Path(p).read_text(encoding="utf-8")) for p in a.parts], _jsonl(a.items))
        _yaz(res, Path(a.out))
        print(json.dumps({k: res[k] for k in ("soru", "toplam", "en_zayif", "ajan", "bolum")}, ensure_ascii=False))
        print(json.dumps({"durust": {k: v for k, v in (res.get("durust") or {}).items() if k != "alan"}}, ensure_ascii=False))
        print(json.dumps({"okuma": res.get("okuma"), "akil": res.get("akil"), "telefon": res.get("telefon"), "yazi": res.get("yazi")}, ensure_ascii=False))
        print(json.dumps({"bakis": res["bakis"]["genel"], "tip": res["bakis"]["tip"]}, ensure_ascii=False))
        return
    ap = argparse.ArgumentParser(description="Öz sınav: sohbet modeli Sınav Salonu'nda; alan/ajan karnesi ve aile çarpanı")
    ap.add_argument("items", help="sinav_salonu ya da 'kur' çıktısı (.jsonl)")
    ap.add_argument("model", help="model.bin + tokenizer.json bulunan klasör (Release'ten)")
    ap.add_argument("out", help="sonuç (.json); yanına carpan.json da yazılır")
    ap.add_argument("--dakika", type=float, default=120)
    ap.add_argument("--max-new", type=int, default=70)
    ap.add_argument("--parca", type=int, default=-1, help="paralel iş: bu parça (0..parcalar-1)")
    ap.add_argument("--parcalar", type=int, default=1)
    ap.add_argument("--kapali", type=int, default=10, help="kapalı döngü araştırma konuşması (0: yok)")
    a = ap.parse_args(argv)
    from .bpe import BPE
    from .chat import generate
    from .export import load_quantized
    md = Path(a.model)
    model, bpe = load_quantized(md / "model.bin"), BPE.load(md / "tokenizer.json")
    items = _jsonl(a.items)
    ask = items if a.parca < 0 else parca(items, a.parca, a.parcalar)
    res = run(ask, lambda p, it: generate(model, bpe, p, max_new=butce(len(bpe.encode(it["altin"])), a.max_new, tur=it.get("tur", ""))),
              a.dakika, ordered=a.parca >= 0)
    if a.kapali > 0 and a.parca <= 0:  # 2026-12-26 kapalı döngü araştırma: modelin kendi aramaları (Vera P2); tek parçada
        res["deney_arastir_kapali"] = arastir_kapali(
            lambda it: generate(model, bpe, prompt_of(it), max_new=a.max_new * 3), a.kapali, 7)
        res["deney_arastir_kapali_eko"] = arastir_kapali(  # ekonomi dünyaları, aynı ölçüler
            lambda it: generate(model, bpe, prompt_of(it), max_new=a.max_new * 3), a.kapali, 7, "eko")
        for alan_ in ("enerji", "okul"):  # 2026-12-27: enerji ve okul araştırma, aynı ölçüler
            res[f"deney_arastir_kapali_{alan_}"] = arastir_kapali(
                lambda it: generate(model, bpe, prompt_of(it), max_new=a.max_new * 3), a.kapali, 7, alan_)
    _yaz(res, Path(a.out))
    print(json.dumps({k: res[k] for k in ("soru", "toplam", "en_zayif", "ajan", "carpan")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
