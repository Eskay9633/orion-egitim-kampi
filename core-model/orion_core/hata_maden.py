"""Hata madenciliği (2026-12-25, E adımı; sahibin isteği: "zayıf kaldığımız alanları gizlemesin").

Öz sınavın yanlış cevapları konuya göre değil HATANIN BİÇİMİNE göre sınıflanır; her biçim, onu öğreten genel ders
ailelerine çarpan verir. Konuya özel cevap yazılmaz, soru-cevap defteri tutulmaz: yalnız hangi genel becerinin
eksik olduğu ölçülür, simülasyon o beceriyi yeni ve farklı satırlarla (her koşu yeni tohum) daha çok üretir.

Biçimler (bir yanlış cevap tek biçime girer, sıra önemlidir):
  bos      cevap yok ya da birkaç sözcük
  is-yok   altın cevapta "İş:" satırı var (telefon işi), model iş açmadan sohbet etmiş
  is-fazla altında iş yok, model iş açmış
  is-yanlis iki tarafta iş var ama komut farklı
  tekrar   aynı cümle cevapta üç kez ya da daha çok (döngüye girme)
  uydurma  altın cevap "bilgi yok / bakmam lazım" diyor, model sayı söylüyor
  kacma    altın cevapta Bilgi'den bir sayı var, model "bilmiyorum / yok" diyor
  hesap    cevaptaki "a op b = c" işleminin sonucu yanlış
  okuma    altının sayısı Bilgi'de yazıyor, model Bilgi'de ve soruda olmayan bir sayı söylüyor
  diger    başka (biçim, ton, eksik adım)
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

NUM = re.compile(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?:,\d+)?|(?<![\d.,])\d+(?:,\d+)?")
ISLEM = re.compile(r"(\d+(?:,\d+)?)\s*([+\-−×x*/÷])\s*(\d+(?:,\d+)?)\s*=\s*(\d+(?:,\d+)?)(?![\d,]|\s*[+\-−×x*/÷]\s*\d)")
YOK = re.compile(r"bilmiyorum|bilemem|önümde yok|elimde yok|bilgi yok|bilgim yok|bakmam lazım|bakayım|söylemedin|"
                 r"belli değil|bilinemez|yazmıyor|geçmiyor", re.I)

# Biçim → onu öğreten genel ders aileleri (kurgu.FAMILY_SHARE adları)
DERS = {
    "tekrar": ["sohbet", "tarz", "yazi"],
    "is-yok": ["telefon", "arac", "kopru"],
    "is-fazla": ["telefon", "arac", "sohbet"],
    "is-yanlis": ["telefon", "arac"],
    "uydurma": ["disari", "kayit", "ters", "madde", "yanlis", "teyit"],
    "kacma": ["yerinde", "ters", "sayfa", "madde", "metin"],
    "hesap": ["basamak", "aritmetik", "hesap", "akil"],
    "okuma": ["ters", "sayfa", "madde", "basamak", "metin", "kutuphane"],
    "bos": ["sohbet", "yerinde"],
}
LO, HI, K = 0.75, 1.5, 1.5


def _n(s: str) -> float:
    return float(s.replace(".", "").replace(",", ".")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", s) else float(s.replace(",", "."))


KOMUT = re.compile(r'İş:\s*\{\s*"cmd"\s*:\s*"([^"]+)"')


def _komut(s: str) -> str | None:
    m = KOMUT.search(s or "")
    return m[1] if m else None


def _sayilar(s: str) -> set[str]:
    return {m.group(0) for m in NUM.finditer(s or "")}


def hesap_yanlis(a: str) -> bool:
    for m in ISLEM.finditer(a or ""):
        x, op, y, z = _n(m[1]), m[2], _n(m[3]), _n(m[4])
        v = {"+": x + y, "-": x - y, "−": x - y, "×": x * y, "x": x * y, "*": x * y}.get(op)
        if v is None:
            if y == 0:
                continue
            v = x / y
        if abs(round(v, 2) - z) > 0.011 and abs(round(v) - z) > 0.5:
            return True
    return False


def sinifla(r: dict) -> str | None:
    """Öz sınav cevap kaydı (tur, soru, bilgi, cevap, altin, puan) → hata biçimi; doğru cevapta None"""
    if r.get("puan", 0) >= 1.0:
        return None
    a, g, b, q = r.get("cevap") or "", r.get("altin") or "", r.get("bilgi") or "", r.get("soru") or ""
    if len(a.split()) < 3:
        return "bos"
    ia, ig = _komut(a), _komut(g)
    if ig and not ia:
        return "is-yok"
    if ia and not ig:
        return "is-fazla"
    if ia and ig and ia != ig:
        return "is-yanlis"
    cum = [c.strip().lower() for c in re.split(r"[.!?]\s", a) if len(c.strip()) > 15]
    if cum and Counter(cum).most_common(1)[0][1] >= 3:
        return "tekrar"
    sa, sg, sb = _sayilar(a), _sayilar(g), _sayilar(b) | _sayilar(q)
    if YOK.search(g) and not sg and sa - sb:
        return "uydurma"
    if sg & sb and YOK.search(a) and not (sa & sg):
        return "kacma"
    if hesap_yanlis(a):
        return "hesap"
    if sg & sb and (sa - sb - sg):
        return "okuma"
    return "diger"


def karne(log: list[dict]) -> dict:
    """Biçim başına sayı, yanlışlar içindeki pay ve en çok görüldüğü üç tür"""
    c, tur = Counter(), defaultdict(Counter)
    yanlis = 0
    for r in log:
        h = sinifla(r)
        if h:
            yanlis += 1
            c[h] += 1
            tur[h][r.get("tur", "?").split("-")[0]] += 1
    return {"yanlis": yanlis, "bicim": {h: {"n": n, "pay": round(n / yanlis, 3), "nerede": [t for t, _ in tur[h].most_common(3)]}
                                        for h, n in c.most_common()}}


def carpanlar(k: dict, min_n: int = 5) -> dict[str, float]:
    """Biçimin yanlışlar içindeki payı kadar ders aileleri daha çok satır alır: 1 + K × pay, [0,75; 1,5]"""
    bic = {h: v for h, v in k.get("bicim", {}).items() if h in DERS and v["n"] >= min_n}
    out: dict[str, float] = {}
    for h, v in bic.items():
        m = 1 + K * v["pay"]
        for f in DERS[h]:
            out[f] = max(out.get(f, 1.0), m)
    return {f: round(min(HI, max(LO, m)), 3) for f, m in sorted(out.items()) if m > 1.0}


def birlestir(carpan: dict[str, float], hata: dict[str, float]) -> dict[str, float]:
    """Aile çarpanı × hata çarpanı (sınırlı)"""
    out = dict(carpan)
    for f, m in hata.items():
        out[f] = round(min(HI, max(LO, out.get(f, 1.0) * m)), 3)
    return out
