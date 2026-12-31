"""Dürüst ölçü (2026-12-25, sahibin sözü: "veri dağılımı zayıf kaldığımız alanları gizliyor").

Öz sınav soruları dersle aynı kalıplardan çıkar; yüksek puan "okudu" da olabilir "kalıbın cevabını ezberledi" de. Bunu ayırmak için
her alandan, cevabı yalnız Bilgi'deki bir sayıyı OKUMAKLA çıkan soruların ikizi kurulur: Bilgi'deki o sayı değiştirilir, altın cevap
da aynı biçimde değişir. İkisini birden doğru bilen okumuştur; asıl soruyu bilip ikizi bilemeyen ezberlemiştir.
- Kural geneldir, aileye özel değildir. Hesaplanan sayı içeren cevap (Bilgi'de geçmeyen sayı) ikize çevrilmez: hesap değişir.
- Saat (10:30), tarih (12.05), soruda ya da geçmişte geçen sayı ve Bilgi'de birden çok geçen sayı değiştirilmez (anlam bozulmasın).
- Puanlama çifttir: asıl soru kendi sayısını, ikiz yenisini söylemeli; ötekinin sayısını söyleyen 0 alır.
- Karnede alan başına: asıl, ikiz, çift puanı ve "ezber açığı" (asıl − çift). Ayrıca az sorulu alan için Wilson aralığı.
"""
from __future__ import annotations

import math
import random
import re
from collections import defaultdict

from .sinav_salonu import NUM, score

_AY = re.compile(r"\s*(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)")
_BIN = re.compile(r"^\d{1,3}(\.\d{3})+$|^\d+$")  # tam sayı ya da 51.500 biçimi; ondalık/saat/tarih değiştirilmez


def _sayilar(s: str) -> list[str]:
    return NUM.findall(s or "")


def _aday_mi(n: str, metin: str) -> bool:
    if not _BIN.match(n):
        return False
    m = re.search(rf"(?<![\d.,:]){re.escape(n)}(?![\d:]|[.,]\d)", metin)
    return bool(m) and not (int(n.replace(".", "")) <= 31 and _AY.match(metin, m.end()))


def _degistir(s: str, eski: str, yeni: str) -> str:
    return re.sub(rf"(?<![\d.,:]){re.escape(eski)}(?![\d:]|[.,]\d)", yeni, s)


def _yeni_sayi(n: str, g: random.Random, dolu: set[str]) -> str | None:
    bin_ = "." in n  # 51.500 biçimi
    v = int(n.replace(".", "")) if bin_ or n.isdigit() else None
    if v is None or v < 2:
        return None
    for _ in range(30):
        d = g.randint(1, max(1, v // 3))
        w = v + d if g.random() < 0.5 or v - d < 1 else v - d
        m = f"{w:,}".replace(",", ".") if bin_ else str(w)
        if m != n and m not in dolu and len(m) == len(n):
            return m
    return None


def anahtar(it: dict) -> tuple:
    return (it.get("tur"), it.get("soru"), it.get("bilgi"))


def _bagla(it: dict, asil: dict, es: dict) -> dict | None:
    """Yalnız ikiz sorulur; asıl sorunun cevabı sınavdaki asıl maddeden alınır, asıl puanı kendi işaretleriyle"""
    if score(asil, asil["altin"]) < 1 or score(es, es["altin"]) < 1 or score(es, asil["altin"]) >= 1:
        return None
    es["asil"] = {"anahtar": list(anahtar(it)), "beklenen": asil["beklenen"], "yasak": asil["yasak"], "biri": asil.get("biri", []),
                  "altin": asil["altin"], "soru": asil["soru"]}
    return es


def ikiz(it: dict, g: random.Random) -> dict | None:
    b, gold = it.get("bilgi"), it.get("altin") or ""
    if not b or "cift" in it or it.get("is"):
        return None
    gn = list(dict.fromkeys(_sayilar(gold)))
    bn = _sayilar(b)
    if not gn or any(n not in bn for n in gn):  # cevapta hesaplanan sayı var
        return None
    sorulan = set(NUM.findall(f"{it.get('soru', '')} {it.get('gecmis', '')}"))
    aday = [n for n in gn if n not in sorulan and bn.count(n) == 1 and _aday_mi(n, b)]
    if not aday:
        return None
    n = g.choice(aday)
    m = _yeni_sayi(n, g, set(NUM.findall(f"{b} {gold} {it.get('soru', '')}")))
    if not m:
        return None
    ortak = {"alan": "durust", "asil_alan": it["alan"], "tur": it.get("tur"), "gecmis": it.get("gecmis", []), "soru": it["soru"],
             "biri": it.get("biri", []), "ajan": it.get("ajan"), "bakis": it.get("bakis", "capa")}
    ortak["tip"] = "sayi"
    asil = {**ortak, "bilgi": b, "altin": gold, "beklenen": list(dict.fromkeys(list(it.get("beklenen", [])) + [n])),
            "yasak": list(it.get("yasak", [])) + [m]}
    from .ek import onar  # 2026-12-29: sayı değişince ek okunuşa uysun ("8'de" → "13'te")
    es = {**ortak, "bilgi": onar(_degistir(b, n, m)), "altin": onar(_degistir(gold, n, m)),
          "beklenen": list(dict.fromkeys([_degistir(x, n, m) for x in it.get("beklenen", [])] + [m])),
          "yasak": list(it.get("yasak", [])) + [n]}
    return _bagla(it, asil, es)


# Silme ikizi: cevap için gereken Bilgi cümlesi çıkarılır; doğru davranış "elimde yok / söylersen hesaplarım", sayı uydurmamak.
# Hesaplanan cevaplarda da çalışır (gereken sayının durduğu cümle gider, sonuç sayısı yasak olur).
YOK = ["yok", "bilmiyorum", "bilemem", "yazmıyor", "göremiyorum", "elimde*", "eksik", "söylersen", "uydurma*", "bakayım", "internet*",
       "gerekiyor", "bilgim*", "bulamadım", "belirtilmemiş", "söylemedin", "söylememişsin"]
_CUMLE = re.compile(r"(?<=[.;!?])\s+")


def silme_ikizi(it: dict, g: random.Random) -> dict | None:
    b, gold = it.get("bilgi"), it.get("altin") or ""
    if not b or "cift" in it or it.get("is"):
        return None
    sonuc = [x for x in it.get("beklenen", []) if NUM.fullmatch(x)]  # puanlanan (hesaplanan ya da okunan) sayılar
    gn = set(NUM.findall(gold))
    cumle = _CUMLE.split(b.strip())
    if len(cumle) < 2:
        return None
    gerek = [i for i, c in enumerate(cumle) if gn & set(NUM.findall(c))]
    if len(gerek) != 1:  # gereken bilgi tek cümlede değilse silinecek yer belirsiz
        return None
    kalan = " ".join(c for i, c in enumerate(cumle) if i != gerek[0])
    yasak = list(dict.fromkeys(sonuc or [n for n in gn if n in set(NUM.findall(cumle[gerek[0]]))]))
    # 2026-12-31 (Dot'un O11 hata analizi): gereken sayı geçmiş turlarda da duruyorsa silme bilgiyi gidermez, model
    # hesaplayabilir; o zaman ikiz kurulmaz. Sonuç sayısı da girdi sayıları da kalan metin, soru ve geçmişe karşı denetlenir.
    gorunen = set(NUM.findall(" ".join([kalan, it.get("soru", "")] + [t for tur in it.get("gecmis") or [] for t in tur])))
    girdi = gn & set(NUM.findall(cumle[gerek[0]]))
    if not yasak or gorunen & (set(yasak) | girdi):
        return None
    ortak = {"alan": "durust", "asil_alan": it["alan"], "tur": it.get("tur"), "gecmis": it.get("gecmis", []), "soru": it["soru"],
             "ajan": it.get("ajan"), "bakis": it.get("bakis", "capa"), "tip": "silme"}
    asil = {**ortak, "bilgi": b, "altin": gold, "beklenen": list(it.get("beklenen", [])), "biri": it.get("biri", []),
            "yasak": list(it.get("yasak", [])) + ["bilmiyorum", "bilemem"]}
    es = {**ortak, "bilgi": kalan, "altin": "Bu soru için gereken bilgi önümde yok; uydurmam. Söylersen hesaplarım ya da bakarım.",
          "beklenen": [], "biri": YOK, "yasak": yasak}
    return _bagla(it, asil, es)


def durust_ikizleri(items: list[dict], n: int = 150, seed: int = 7, tavan: int = 8) -> list[dict]:
    """Alanlar arası dengeli: her alandan sırayla birer ikiz (bir alan bütün kotayı yemez)"""
    g = random.Random(f"durust-{seed}")
    by: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        by[it["alan"]].append(it)
    for v in by.values():
        g.shuffle(v)
    out, i, alanlar, say = [], 0, sorted(by), defaultdict(int)
    while i < n and any(by[a] for a in alanlar if say[a] < tavan):
        for a in alanlar:
            while by[a] and i < n and say[a] < tavan:
                x = by[a].pop()
                c = ikiz(x, g) if g.random() < 0.5 else None
                c = c or silme_ikizi(x, g) or ikiz(x, g)
                if c:
                    c["cift"] = f"durust-{i}"
                    out.append(c)
                    i += 1
                    say[a] += 1
                    break
    return out


def wilson(k: float, n: int, z: float = 1.96) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def karne(items: list[dict], answers: list[str], asil_cevap: dict[tuple, str]) -> dict:
    """İkiz başına: asıl doğru mu (sınavdaki asıl maddenin cevabı), ikiz doğru mu, ikisi birden mi; alan başına ezber açığı"""
    by: dict[str, list[tuple[float, float]]] = defaultdict(list)
    tip: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for it, a in zip(items, answers):
        k = tuple(it["asil"]["anahtar"])
        if k not in asil_cevap:  # asıl madde sorulmadıysa (süre bitti) çift kurulamaz
            continue
        x = score({**it["asil"], "bilgi": None}, asil_cevap[k])
        y = score(it, a)
        by[it["asil_alan"]].append((x, y))
        tip[it.get("tip", "?")].append((x, y))

    def ozet(v):
        both = sum(x == 1 and y == 1 for x, y in v)
        asil = sum(x for x, _ in v) / len(v)
        return {"n": len(v), "asil": round(asil, 3), "ikiz": round(sum(y for _, y in v) / len(v), 3), "cift": round(both / len(v), 3),
                "ezber_acigi": round(asil - both / len(v), 3), "aralik": wilson(both, len(v))}
    tum = [p for v in by.values() for p in v]
    if not tum:
        return {"n": 0, "cift": None, "alan": {}, "tip": {}}
    return {**ozet(tum), "tip": {k: ozet(v) for k, v in sorted(tip.items())}, "alan": {k: ozet(v) for k, v in sorted(by.items())}}


def aralik(alan: dict[str, dict], az: int = 20) -> dict:
    """Alan karnesine güven aralığı: tam doğru oranının %95 Wilson aralığı; az sorulu alan işaretlenir"""
    return {k: {"aralik": wilson(v["tam"] * v["n"], v["n"]), **({"az_soru": True} if v["n"] < az else {})} for k, v in alan.items()}
