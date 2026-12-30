"""Türkçe ek yardımcısı (2026-12-29 denetimi): sayıya, saate, tarihe ve ada eki okunuşuna göre bağlar.

Ek, büyük harfli arka seslerle yazılır: A (a/e), I (ı/i/u/ü), D (d/t), C (c/ç); parantez içindeki kaynaştırma harfi
((y), (n), (s)) yalnız kök ünlüyle biterse yazılır. Örnek: ek("8", "DA") → "8'de", ek("13", "DA") → "13'te",
ek("Ağustos", "DA") → "Ağustos'ta", ek("6", "(s)InDA") → "6'sında", ek("4", "(y)I") → "4'ü".
Sayı okunuşun son sözüne bakılır ("13" → on üç → üç); "06:21" → yirmi bir; "10:00" → on; "2,5" → beş; "%10" → on.
`denetle` aynı kuralla metindeki ekli sayıları ve ay adlarını tarar (kalite kapısı kullanır).
"""
from __future__ import annotations

import re

UNLU = "aeıioöuü"
KALIN = "aıou"
SERT = "çfhkpsşt"
_BIRLER = {0: "sıfır", 1: "bir", 2: "iki", 3: "üç", 4: "dört", 5: "beş", 6: "altı", 7: "yedi", 8: "sekiz", 9: "dokuz"}
_ONLAR = {1: "on", 2: "yirmi", 3: "otuz", 4: "kırk", 5: "elli", 6: "altmış", 7: "yetmiş", 8: "seksen", 9: "doksan"}
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")

SAYI = r"%?\d+(?:[.:]\d+)*(?:,\d+)?"


def _tam_son(n: int) -> str:
    """Tam sayının okunuşundaki son söz (13 → üç, 40 → kırk, 300 → yüz, 15.000 → bin, 2.000.000 → milyon)."""
    if n == 0:
        return "sıfır"
    if n % 10:
        return _BIRLER[n % 10]
    if (n // 10) % 10:
        return _ONLAR[(n // 10) % 10]
    if (n // 100) % 10:
        return "yüz"
    if (n // 1000) % 1000:
        return "bin"
    if (n // 10 ** 6) % 1000:
        return "milyon"
    return "milyar"


def okunus_son(tok: str) -> str:
    """Sayı/saat/yüzde dizgesinin okunuşundaki son söz; sayı değilse dizgenin kendisi (küçük harf)."""
    t = tok.lstrip("%")
    if not t or not t[0].isdigit():
        return tok.replace("İ", "i").replace("I", "ı").lower()
    if "," in t:
        return _tam_son(int(t.split(",")[-1]))
    if ":" in t or re.fullmatch(r"\d{1,2}\.\d{2}", t):  # "14.00" saattir (binlik ayraç hep üç hane: "15.000")
        saat, dk = re.split(r"[:.]", t)[:2]
        return _tam_son(int(dk)) if int(dk) else _tam_son(int(saat))
    return _tam_son(int(t.replace(".", "")))


def _ses(soz: str) -> tuple[str, bool, bool]:
    """(son ünlü, ünlüyle mi bitiyor, sert ünsüzle mi bitiyor)."""
    unluler = [c for c in soz if c in UNLU]
    son = unluler[-1] if unluler else "e"
    return son, soz[-1:] in UNLU, soz[-1:] in SERT


def _I(v: str) -> str:
    return {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}[v]


def ek_yaz(tok: str, kalip: str) -> str:
    """Yalnız eki üretir (kesme işaretsiz)."""
    v, unlu, sert = _ses(okunus_son(tok))
    out = []
    i = 0
    while i < len(kalip):
        c = kalip[i]
        if c == "(":
            j = kalip.index(")", i)
            if unlu:
                out.append(kalip[i + 1:j])
                unlu, sert = False, False
            i = j + 1
            continue
        if c == "A":
            v = "a" if v in KALIN else "e"
            out.append(v); unlu, sert = True, False
        elif c == "I":
            v = _I(v)
            out.append(v); unlu, sert = True, False
        elif c == "D":
            out.append("t" if sert else "d"); unlu, sert = False, False
        elif c == "C":
            out.append("ç" if sert else "c"); unlu, sert = False, False
        else:
            out.append(c)
            if c in UNLU:
                v, unlu, sert = c, True, False
            else:
                unlu, sert = False, c in SERT
        i += 1
    return "".join(out)


def ek(tok, kalip: str) -> str:
    """Kesme işaretiyle eklenmiş biçim: ek(13, "DA") → "13'te"."""
    tok = str(tok)
    return f"{tok}'{ek_yaz(tok, kalip)}"


# --- denetim -------------------------------------------------------------------------------------------------------
_EKLI = re.compile(rf"(?<![\w.,:%])({SAYI}|{'|'.join(AYLAR)})['’]([a-zçğıöşü]+)")


def uygun_mu(tok: str, ekmetni: str) -> bool:
    """Ekin ilk ünlüsü, kaynaştırma harfi ve d/t sertleşmesi kökün okunuşuna uyuyor mu?"""
    v, unlu, sert = _ses(okunus_son(tok))
    e = ekmetni.lower()
    ilk_unlu = next((c for c in e if c in UNLU), None)
    if ilk_unlu is None:
        return True
    if (v in KALIN) != (ilk_unlu in KALIN):
        return False
    if ilk_unlu in "ıiuü" and ilk_unlu != _I(v):
        return False
    if unlu and e[0] in UNLU:  # 6'ı → 6'yı
        return False
    if not unlu and len(e) > 1 and e[0] in "yns" and e[1] in UNLU and not re.match(r"s[ıiuü]z", e):
        return False  # 8'si → 8'i, 3'yü → 3'ü (kaynaştırma ünsüzle biten köke gelmez)
    if e[0] in "dt" and (len(e) == 1 or e[1] in UNLU):
        if sert and e[0] == "d" or not sert and e[0] == "t":
            return False
    return True


def denetle(metin: str) -> list[str]:
    """Metindeki uyumsuz ekli sayı/ay adlarını döndürür (ör. ["13'da", "Ağustos'da"])."""
    bozuk = []
    for m in _EKLI.finditer(metin or ""):
        tok, e = m.group(1), m.group(2)
        if re.fullmatch(r"0\d+", tok):  # "06" tek başına (saat parçası değil) okunuşu belirsiz
            continue
        if not uygun_mu(tok, e):
            bozuk.append(m.group(0))
    return bozuk


# --- onarım ----------------------------------------------------------------------------------------------------------
def _kalip_cikar(tok: str, e: str, iyelik: bool) -> str:
    """Yanlış yazılmış eki arka seslere çevirir: "daki" → "DAki", "inde" → "InDA"; kaynaştırmayı köke göre kurar."""
    _, unlu, _ = _ses(okunus_son(tok))
    if unlu and e[0] in UNLU:
        e = ("s" if iyelik else "n" if re.fullmatch(r"[ıiuü]n", e) else "y") + e
    elif not unlu and len(e) > 1 and e[0] in "yns" and e[1] in UNLU and not re.match(r"s[ıiuü]z", e):
        e = e[1:]
    out, i = [], 0
    while i < len(e):
        if e.startswith("ki", i) and i >= 2:  # "-ki" ilgi eki değişmez (13'teki)
            out.append("ki"); i += 2; continue
        c = e[i]
        if c in "ae":
            out.append("A")
        elif c in "ıiuü":
            out.append("I")
        elif c in "dt" and (i + 1 == len(e) or e[i + 1] in UNLU):
            out.append("D")
        elif c in "cç" and i + 1 < len(e) and e[i + 1] in UNLU:
            out.append("C")
        else:
            out.append(c)
        i += 1
    return "".join(out)


_ONAR = re.compile(rf"(?<![\w.,:%])({SAYI}|{'|'.join(AYLAR)})(['’])([a-zçğıöşü]+)")


def onar(metin: str) -> str:
    """Metindeki uyumsuz ekleri düzeltir (uyumlu olanlara dokunmaz): "akşam 11'da" → "akşam 11'de"."""
    if not metin or ("'" not in metin and "’" not in metin):
        return metin

    def bir(m: re.Match) -> str:
        tok, ka, e = m.groups()
        if re.fullmatch(r"0\d+", tok) or uygun_mu(tok, e):
            return m.group(0)
        once = metin[max(0, m.start() - 6):m.start()].lower()
        iyelik = tok.startswith("%") or once.endswith("ayın ")
        return f"{tok}{ka}{ek_yaz(tok, _kalip_cikar(tok, e.lower(), iyelik))}"

    return _ONAR.sub(bir, metin)


_DOKUNMA = {"kind", "id", "ikiz_id", "source", "license", "tahmin", "grup"}


def onar_satir(r):
    """Satırın bütün metin alanlarında eki onarır (kimlik alanları hariç); aynı nesneyi döndürür."""
    def git(x):
        if isinstance(x, str):
            return onar(x)
        if isinstance(x, list):
            return [git(y) for y in x]
        if isinstance(x, tuple):
            return tuple(git(y) for y in x)
        if isinstance(x, dict):
            return {k: (v if k in _DOKUNMA else git(v)) for k, v in x.items()}
        return x
    for k in list(r):
        if k not in _DOKUNMA:
            r[k] = git(r[k])
    return r
