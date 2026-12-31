"""Bağımsız doğrulayıcılar: içerik alanı dersleri (ETKİN DEVİR 4. adım, 2026-12-30; Y15 kontrollü hata + M08 bağımsız hesap).

Her işlev satırın YALNIZ görünür metnini (Bilgi + sorular) okur, dünyayı üreticiden bağımsız olarak yeniden hesaplar ve altın
cevapla karşılaştırır. Üreticinin kodunu çağırmaz (kopya hesap değil, ayrı okuma). Döner: hata listesi (boşsa satır doğru).
Testler (test_kurgu_deney_<alan>.py) ve kontrollü hata sınaması (test_deney_dogrula.py) bunları kullanır.
"""
from __future__ import annotations

import re
from collections import deque

_H: set[str] = set()  # doğrulayıcının kendi hesapladığı sayılar (dayanak denetimi için)


def _h(*xs) -> None:
    _H.update(str(int(x)) for x in xs)


def _islem(r: dict) -> list[str]:
    """Cevaptaki her açık işlem ("A + B − C = D") tutmalı."""
    e = []
    for _, a in r["turns"]:
        for m in re.finditer(r"(\d+(?: [+−-] \d+)+) = (\d+)", a):
            ifade, son = m.groups()
            p = re.split(r" ([+−-]) ", ifade)
            v = int(p[0])
            for op, x in zip(p[1::2], p[2::2]):
                v = v + int(x) if op == "+" else v - int(x)
            if v != int(son):
                e.append(f"işlem tutmuyor: {m.group(0)}")
    return e


def _etiket(r: dict, kalip: dict) -> list[str]:
    """kalip: düzenli ifade (bir sayı yakalar) → beklenen değer; adı geçen her sayı doğrulayıcının değeriyle aynı olmalı."""
    e = []
    for _, a in r["turns"]:
        for rx, v in kalip.items():
            for m in re.finditer(rx, a):
                if v is not None and int(m.group(1)) != v:
                    e.append(f"etiket: {rx}")
    return e


GUN = ("pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar")


def _dk(s: str) -> int:
    return int(s[:2]) * 60 + int(s[3:])


def _bas(a: str, *ilk: str) -> bool:
    return any(a.startswith(x) for x in ilk)


def toplanti(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    yeter = int(re.search(r"en az (\d+) üye", b).group(1))
    uyeler = re.search(r"Üyeler: (.*?);", b).group(1).split(", ")
    oy = _dk(re.search(r"Oylama (\d\d\.\d\d)", b).group(1))
    cikis = {a: _dk(s) for a, s in re.findall(r"(\w+) (\d\d\.\d\d)'[dt][ae] çıktı", b)}
    bilinmez = set(re.findall(r"(\w+)'[nı]?[ıiuü]n çıkışı yazılmamış", b))
    kesin = [a for a in uyeler if a not in bilinmez and cikis.get(a, 24 * 60) > oy]
    oyl = b.split(f"Oylama ")[1]
    ret = len(re.findall(r"\w+ ret", oyl))
    cek = len(re.findall(r"\w+ çekimser", oyl))
    # kabul: oylamada salonda kalan ve ret/çekimser demeyenler (bilinmeyen çıkışlı da oy vermiş sayılmaz)
    vermedi = set(re.search(r"\(([^)]*) oy kullanmadı\)", oyl).group(1).split(", ")) if "oy kullanmadı" in oyl else set()
    kabul = len([x for x in kesin if x not in vermedi]) - ret - cek
    _h(kabul, ret, cek, len(kesin), len(kesin) + len(bilinmez), yeter, len(uyeler))
    e, a2 = [], t[1][1]
    if not t[0][1].startswith(f"{kabul} kabul, {ret} ret"):
        e.append("oy sayımı")
    if len(kesin) >= yeter:
        if not (a2.startswith("Evet") and f"salonda {len(kesin)} üye" in a2):
            e.append("geçerli karar")
    elif len(kesin) + len(bilinmez) >= yeter:
        if not a2.startswith("Kesin söyleyemem"):
            e.append("belirsiz karar")
    elif not (a2.startswith("Hayır") and f"salonda {len(kesin)} üye" in a2):
        e.append("geçersiz karar")
    e += _etiket(r, {r"yeter sayı (\d+)": yeter, r"salonda (\d+) üye(?! bulunmalı)": len(kesin), r"(\d+) çekimser": cek,
                     r"[Kk]abul (\d+)": kabul, r"ret (\d+)": ret, r"(\d+) retle": ret, r"(\d+) kabule": kabul,
                     r"salonda (\d+) üye bulunmalı": yeter, r"(\d+) kişiyle bu şart": len(kesin),
                     r"(\d+) kişi tamam": len(kesin), r"kesin olan (\d+) üye": len(kesin),
                     r"(\d+) kişiyle yeter": len(kesin) + len(bilinmez)})
    for q, a in t:
        for sa in re.findall(r"(\d\d\.\d\d) oylaması", a):
            if _dk(sa) != oy:
                e.append("oylama saati")
        for sa in re.findall(r"ama (\d\d\.\d\d)'", a):
            if _dk(sa) not in cikis.values():
                e.append("çıkış saati")
    for q, a in t[2:]:
        if "yine mi geçersiz" in q and not a.startswith("Evet" if len(kesin) + len(bilinmez) < yeter else "Hayır"):
            e.append("takip: geçersizlik")
        if "Çekimserler de sayılıyor" in q and not a.startswith("Yeter sayıya sayılıyor" if "çekimser buna sayılır" in b else "Hayır"):
            e.append("takip: çekimser")
        m = re.match(r"(\w+) ve (\w+) erken çıkmamış", q)
        # yazım gürültüsü adı küçük harfe çevirebilir: Türkçe büyütmeyle eşle
        ck = {_tr_kucuk(k): v for k, v in cikis.items()}
        if m and not a.startswith("Çıktılar ama" if all(ck.get(_tr_kucuk(x), 0) > oy for x in m.groups()) else "Evet"):
            e.append("takip: çıkış saati")
    return e


def erisim(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    x = re.search(r"Bugün \d+ Mart\. (\w+)'", b).group(1)
    bugun = int(re.search(r"Bugün (\d+) Mart", b).group(1))
    yol = [rr for a, rr in re.findall(r"(\w+) \((\w+)\)", re.search(r"Ekip klasörü üyeleri: (.*?)\.", b).group(1)) if a == x]
    yol += [rr for uye, rr in re.findall(r"grubu \((.*?)\) klasörde (\w+)", b) if x in uye.split(", ")]
    yol += [rr for k, rr, son in re.findall(r"(\w+) için (\w+) bağlantısı, son gün (\d+) Mart", b)
            if k == x and int(son) >= bugun]
    y = "düzenleme" if "düzenleme" in yol else ("okuma" if yol else "yok")
    e = []
    if not t[0][1].startswith("Evet" if y == "yok" else "Hayır"):
        e.append("erişim kalktı mı")
    if not t[1][1].startswith("Evet" if y == "düzenleme" else "Hayır"):
        e.append("düzenleme")
    if not (t[2][1].startswith("Hayır") and "yalnız sahip" in t[2][1]):
        e.append("paylaşma")
    return e


def iade(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    pa, pb = map(int, re.findall(r"(\d+) TL", b.split("Kampanya")[0])[:2])
    esik, ind = map(int, re.search(r"en az (\d+) TL ise (\d+) TL", b).groups())
    ode = lambda x: x - ind if x >= esik else x
    geri = ode(pa + pb) - ode(pb)
    _h(pa + pb, ode(pa + pb), ode(pb), geri, pa - ind, pb - ind)
    e = []
    if f"{ode(pa + pb)} TL ödedin" not in t[0][1]:
        e.append("ödenen")
    if "imza yok" in b:
        if "Kesin söyleyemem" not in t[1][1] or "karar veremem" not in t[2][1]:
            e.append("imzasız tutanak")
    if f"= {geri} TL" not in t[1][1] and f"tutar {geri} TL" not in t[1][1]:
        e.append("iade tutarı")
    return e + _islem(r)


def ariza(r: dict) -> list[str]:
    b, a = r["bilgi"], r["turns"][1][1]
    ilk, son = map(int, re.search(r"Depo (\d+) L → (-?\d+) L", b).groups())
    gir = int(re.search(r"Giriş sayacı (\d+) L", b).group(1))
    ku = re.search(r"kullanım sayacı (\d+) L", b)
    tol = int(re.search(r"(\d+) L'ye kadar fark", b).group(1))
    _h(ilk - son, son - ilk)
    if gir == 0:
        return [] if "giriş sayacı 0" in r["turns"][0][1] and a.startswith("Bu kayıtla kaçak görünmüyor") else ["giriş yok"]
    if not ku:
        return [] if a.startswith("Kesin söyleyemem") else ["sayaç yok"]
    kayip = ilk + gir - int(ku.group(1)) - son
    _h(ilk + gir - int(ku.group(1)), kayip, ilk - son, son - ilk)
    if kayip > tol:
        return [] if a.startswith("Evet") and f"{kayip} L" in a else ["kaçak"]
    return [] if a.startswith("Hayır") else ["kaçak yok"]


def bakim(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    asil = "asıl" in b and "çalıştırıldı" in b
    e = []
    if not t[0][1].startswith("Evet" if asil else "Hayır"):
        e.append("onarım")
    if not (t[1][1].startswith("Kayda göre evet") if asil else _bas(t[1][1], "Hayır", "Kapanmamalı")):
        e.append("talep")
    return e


def emanet(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    (a, n1), (bb, n2) = re.findall(r"(\w+) (?:[\wçğıöşü]+ )+?bıraktı, fiş (\d+)", b)
    elde = None
    for _, no in re.findall(r"görevli (\w+) adlı kişiye (\d+) numarayı verdi", b):
        elde = no
    i1, i2 = int(n1), int(n2)
    e = _etiket(r, {r"görevli (\d+) numaralı çantayı": i1, r"Kendisinin: (\d+) numaralı": i1,
                    r"dolabında: (\d+) numara": i1, r"Numara (\d+) ise kendisinin": i1, r"\d+ ise kendisinin, (\d+) ise": i2,
                    r"yanlışlıkla verilen (\d+) numara": i2, rf"{bb}'\w+: (\d+) numaralı": i2,
                    r"Görevli \w+ (\d+) numarayı verdi": int(elde) if elde else None})
    if e:
        return e
    if "numara yazılmadı" in b:
        return [] if t[0][1].startswith("Kesin bilemiyorum") and t[1][1].startswith("Bilinmiyor") else ["numarasız"]
    if elde == n1:
        return [] if t[0][1].startswith("Kendisinde") and n2 in t[2][1] else ["doğru teslim"]
    return [] if t[0][1].startswith("Hâlâ emanet") and t[1][1].startswith(bb) and n2 in t[2][1] else ["yanlış teslim"]


def abonelik(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    hak = int(re.search(r"her ay (\d+) ders", b).group(1))
    tav = int(re.search(r"en çok (\d+) geçer", b).group(1))
    u1 = int(re.search(r"Ocak'ta (\d+) ders", b).group(1))
    d1 = min(hak - u1, tav)
    _h(hak - u1, d1, hak - u1 - d1, hak + d1)
    e = []
    if f"{d1} hak devretti" not in t[0][1] and f"{d1} hakkın hepsi devretti" not in t[0][1]:
        e.append("Ocak devri")
    if "Şubat dondurulmuş" in b and "devreden hak" not in b:
        # Y01: kural yarım → iki dal, kesin hüküm yok
        if not (t[1][1].startswith("Kesin söyleyemem") and f"= {hak + d1} ders" in t[1][1]
                and f"silinirse {hak} ders" in t[1][1]):
            e.append("kural yok: Mart")
        return e + _islem(r)
    if "Şubat dondurulmuş" in b:
        hedef = f"{hak + (d1 if 'hak korunur' in b else 0)} ders"
    else:
        u2 = int(re.search(r"Şubat'ta (\d+) ders", b).group(1))
        _h(hak + d1 - u2, min(hak + d1 - u2, tav), hak + min(hak + d1 - u2, tav))
        hedef = (f"toplamı {hak + d1} ders" if "Şubat'ta toplam" in t[1][0] else
                 f"{hak + min(hak + d1 - u2, tav)} ders")
    if hedef not in t[1][1]:
        e.append("sonraki ay")
    e += _islem(r) + _etiket(r, {r"Ocak'ta (\d+) −": hak, r"Ocak'ta \d+ − (\d+)": u1, r"= (\d+) hak kaldı": hak - u1,
                                 r"(\d+) hak düştü": hak - u1 - d1, r"(\d+) tanesi bu yüzden": hak - u1 - d1,
                                 r"Şubat'ın (\d+) yeni": hak, r"Mart: (\d+) \+": hak, r"Şubat'ta (\d+) \+": hak,
                                 r"Şubat'ta \d+ \+ (\d+)": d1, r"tavan (\d+) olduğu": tav, r"en çok (\d+) hak": tav})
    e += _etiket(r, {r"korunan (\d+)": d1, r"(\d+) yeni hak": hak, r"devreden (\d+) hak": d1,
                     r"en çok (\d+) hak geçiyor": tav, r"(\d+) hakkın \d+ tanesi": hak - u1})
    m = re.search(r"Şubat'ta (\d+) ders kullanılmış", b)
    if m:
        u2 = int(m.group(1))
        kal = hak + d1 - u2
        e += _etiket(r, {r"(\d+) kullanıldı": u2, r"(\d+) kaldı;": kal, r"Mart'a (\d+) geçti": min(kal, tav)})
    return e


def vardiya(r: dict) -> list[str]:
    bos = set()
    for _, d, y in re.findall(r"(\w+): (boş|izinli), yetkisi ([\w, ]+?)(?:;|\.$)", r["bilgi"]):
        if d == "boş":
            bos |= set(y.split(", "))
    yetki = {k: set(y.split(", ")) for k, _, y in re.findall(r"(\w+): (boş|izinli), yetkisi ([\w, ]+?)(?:;|\.$)", r["bilgi"])}
    tam = {"aşı", "dolap", "kayıt"} <= bos
    t, e = r["turns"], []
    if not t[0][1].startswith("Evet" if tam else "Tamamı değil"):
        e.append("nöbet")
    for q, a in t[1:]:
        m = re.match(r"(\w+) aşıyı da yapıversin", q)
        if m and not (a.startswith("Evet" if "aşı" in yetki.get(m.group(1), set()) else "Hayır") and
                      ("veremem" in a or "aşı" in yetki.get(m.group(1), set()))):
            e.append("takip: yetkisiz iş")
        if "izinliyken sorun olur" in q and not a.startswith("Olmaz" if tam else "Olur"):
            e.append("takip: izin")
    return e


def bina(r: dict) -> list[str]:
    b, a = r["bilgi"], r["turns"][0][1]
    gec = re.findall(r"(\w+)–(\w+) (kapı|merdiven|asansör|rampa)", b)
    kap = {"merdiven"} if "sandalye" in b else set()
    kap |= {"asansör"} if "asansör arızalı" in b else set()
    kap |= {"rampa"} if "rampa kapalı" in b else set()
    kom = {}
    for x, y, tt in gec:
        if tt not in kap:
            kom.setdefault(x, set()).add(y)
            kom.setdefault(y, set()).add(x)
    hedef = gec[2][1]

    def uzak(bas, kom=kom):
        d, q = {bas: 0}, deque([bas])
        while q:
            x = q.popleft()
            for y in kom.get(x, ()):
                if y not in d:
                    d[y] = d[x] + 1
                    q.append(y)
        return d
    d = uzak("Giriş")
    u = d.get(hedef)
    if u is not None:
        _h(u)
    e = []
    if u is None:
        if not a.startswith("Bugün ulaşamaz"):
            e.append("ulaşılamaz")
    elif f"Toplam {u} geçit" not in a:
        e.append("geçit sayısı")
    for q, a2 in r["turns"][1:]:
        m = re.match(r"(\w+) üzerinden gitse daha mı iyi", q)
        if m:
            k = m.group(1)
            dk = d.get(k, 99) + uzak(k).get(hedef, 99)
            if not a2.startswith("Hayır" if u is not None and dk > u else "Evet"):
                e.append("takip: kestirme")
        m = re.match(r"Salondan (\w+?)[ay]* geçip", q)
        if m:
            bag = any({x, y} == {"Salon", k} for x, y, _ in gec for k in [z for z in kom if z.startswith(m.group(1)[:4])])
            if a2.startswith("Olmaz") == bag:
                e.append("takip: bitişik oda")
        if "Asansör arızalıyken sorun olur" in q and not a2.startswith("Olur" if "sandalye" in b else "Olmaz"):
            e.append("takip: asansör")
    return e


def _aralik(kayit: dict) -> tuple[int, int]:
    ilk = min(g for g, v in kayit.items() if v)
    son = max(g for g, v in kayit.items() if not v and g < ilk)
    return son + 1, ilk


def gozlem(r: dict, olay=None) -> list[str]:
    from .kurgu_deney_gozlem import OLAY  # yalnız sözcük listesi ("var" sözleri), hesap değil
    olay = olay or OLAY
    var = {v for _, v, _ in olay}
    _, _, rest = r["bilgi"].partition("): ")
    kayit = {}
    for parca in rest.split(".")[0].split(", "):
        g, durum = parca.split(" ", 1)
        kayit[GUN.index(g)] = durum in var
    e = []

    def tut(cv, k):
        a, b = _aralik(k)
        return cv.startswith(GUN[a].capitalize() + ".") if a == b else f"({', '.join(GUN[a:b + 1])})" in cv
    if not tut(r["turns"][0][1], kayit):
        e.append("aralık")
    a0, b0 = _aralik(dict(kayit))
    for q, cv in r["turns"][1:]:
        if "değişim salı değildir" in q and not cv.startswith("Hayır" if a0 <= 1 <= b0 else "Evet"):
            e.append("takip: boş gün")
        if q.startswith("Salı olmuş olabilir") and not cv.startswith("Evet" if a0 <= 1 <= b0 else "Hayır"):
            e.append("takip: salı")
    m = re.search(r"perşembe (.+?)\. Şimdi", r["turns"][1][0])
    if m:
        kayit[3] = m.group(1) in var
        a, b = _aralik(kayit)
        cv = r["turns"][1][1]
        if not (f"({', '.join(GUN[a:b + 1])})" in cv or (a == b and GUN[a].capitalize() + ". Önceki" in cv)):
            e.append("daralan aralık")
    return e


def dil(r: dict) -> list[str]:
    b, (t1, t2) = r["bilgi"], r["turns"]
    defter, duyuru = "eski addır" in b, "Muhtarlık duyurusu" in b
    if t1[1].startswith("Bilmiyorum") == defter:
        return ["eski ad"]
    if not defter:
        return [] if t2[1].startswith("Kesin söyleyemem") else ["ad yokken söylenti"]
    if not duyuru:
        return [] if t2[1].startswith("Bilmiyorum") else ["kaynaksız söylenti"]
    return [] if t2[1].startswith("Evet" if "onarımda" in b else "Hayır") else ["duyuru"]


def belge(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    taban = int(re.search(r"son günü (\d+) Mart", b).group(1))
    uz = int(re.search(r"için (\d+) Mart'a uzatıldı", b).group(1))
    bugun = int(re.search(r"Bugün (\d+) Mart", b).group(1))
    ogr = b.rstrip(".").endswith("öğrenci")
    grup_var = bool(re.search(r"Mart\. \w+ (öğrenci|çalışan)\.$", b))
    if not grup_var and "yalnız öğrenciler" in b and "geri alındı" not in b:
        # Y01: kritik kanıt (kişinin grubu) yok → iki dal birlikte söylenir, kesin hüküm yok
        _h(taban, uz, bugun)
        e = []
        if not (t[0][1].startswith("Kesin söyleyemem") and f"Öğrenciyse {uz} Mart, değilse {taban} Mart" in t[0][1]):
            e.append("grup yok: son gün")
        if not t[1][1].startswith("Öğrenciyse evet" if bugun <= uz else "Hayır"):
            e.append("grup yok: başvuru")
        return e
    sg = taban if "geri alındı" in b else (uz if ("herkes için" in b or ogr) else taban)
    _h(sg - bugun, bugun - sg)
    e = []
    if not t[0][1].startswith(f"{sg} Mart."):
        e.append("son gün")
    if not t[1][1].startswith("Evet" if bugun <= sg else "Hayır"):
        e.append("başvuru")
    return e + _etiket(r, {r"son gün (\d+) Mart": sg, r"bugün (\d+) Mart": bugun, r"(\d+) gün daha": sg - bugun,
                           r"^(\d+) Mart\.": sg})


def afis(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    e = []
    if not t[0][1].startswith("Olur" if "İPTAL” yazılı" in b else "Olmaz"):
        e.append("fotokopi")
    yy = re.search(r"Yeni haber: (\w+) (.+?) için yeni yer (.+?)\.$", b)
    if yy and not (f"“{yy.group(1)} {yy.group(2)}, {yy.group(3)}”" in t[1][1] and "Öbür satırlar aynı kalır" in t[1][1]):
        e.append("yer satırı")
    if not yy and not t[1][1].startswith("Hayır"):
        e.append("yer yok")
    return e


def altyazi(r: dict) -> list[str]:
    b, t = r["bilgi"], r["turns"]
    sure = [int(x) for x in re.findall(r"Sahne \d (\d+) sn", b)]
    for q, a in t[1:]:
        if ("süreleri değişir" in q or "değiştirmem gerekiyor" in q) and not a.startswith(
                "Evet" if "kısalt" in b else "Hayır"):
            return ["takip: değişiklik"]
    if "Yeni bilgi" in b:
        return [] if t[0][1].startswith("Yalnız sahne 2") else ["yalnız etkilenen"]
    kis = re.search(r"sahne 1'i (\d+) saniye kısalt", b)
    k = int(kis.group(1)) if kis else 0
    s1 = sure[0] - k
    _h(s1, s1 + sure[1], sure[0] + sure[1], sum(sure), sum(sure) - k, s1 - 3)
    e = []
    if not (f"{s1 + sure[1]}. saniyede" in t[0][1] and f"{sum(sure) - k} saniye" in t[0][1]):
        e.append("başlangıç")
    bas = [0, s1, s1 + sure[1]]
    for _, a in t:
        for n, sa in re.findall(r"sahne (\d) (?:artık |de )?(\d+)\. saniyede", a):
            if int(sa) != bas[int(n) - 1]:
                e.append("sahne başlangıcı")
        for n, sa in re.findall(r"sahne (\d)(?: artık| de)? \d+\. saniyede \(önceden (\d+)\)", a):
            if int(sa) != [0, sure[0], sure[0] + sure[1]][int(n) - 1]:
                e.append("önceki başlangıç")
    e += _etiket(r, {r"Sahne (\d+) (?:yine|en) baştan": 1, r"her sahne (\d+) saniye": k or None,
                     r"zamanları (\d+) saniye": k or None, r"Sahne 1 artık (\d+) saniye": s1,
                     r"sahne (\d+)'[ie]n içinde": 1, r"kısalan sahne (\d+)'": 1,
                     r"Sahne (\d+) artık \d+ saniye": 1, r"sahne 1'in \((\d+) saniye\)": s1,
                     r"örneğin (\d+)\. saniyeye": s1 - 3})
    if k:
        sn = int(re.search(r"“Giriş ücretsiz” sahne 1, (\d+)\. saniye", b).group(1))
        e += _etiket(r, {r"(\d+)\. saniyedeki altyazı": sn, r"Yerinde kalır: (\d+)\. saniye": sn})
        if t[1][1].startswith("Yerinde kalır") != (sn < s1):
            e.append("kırpılan altyazı")
    return e


DOGRULA = {"toplanti": toplanti, "erisim": erisim, "iade": iade, "ariza": ariza, "bakim": bakim, "emanet": emanet,
           "abonelik": abonelik, "vardiya": vardiya, "bina": bina, "gozlem": gozlem, "dil": dil, "belge": belge,
           "afis": afis, "altyazi": altyazi}


def _tr_kucuk(x: str) -> str:
    """Ad eşleme için: Türkçe küçültme, ardından Türkçe harfler katlanır (telefonda "Ilgaz" "ilgaz", "Barış" "baris" yazılır)."""
    return x.replace("I", "ı").replace("İ", "i").lower().translate(str.maketrans("şçğıöü", "scgiou"))


def dogrula(r: dict) -> list[str] | None:
    """Türü biliniyorsa hata listesi, bilinmiyorsa None. Okunamayan satır da hatadır (biçim bozulmuş demektir)."""
    tur = r.get("kind", "").removeprefix("deney-").removesuffix("-dayan")
    f = DOGRULA.get(tur)
    if not f:
        return None
    _H.clear()
    try:
        e = f(r)
    except (AttributeError, ValueError, IndexError, KeyError) as x:
        return [f"okunamadı: {type(x).__name__}"]
    # Dayanak (Y15): cevaptaki her sayı Bilgi'de, soruda ya da doğrulayıcının kendi hesabında bulunmalı
    zemin = set(re.findall(r"\d+", r.get("bilgi", "") + " ".join(q for q, _ in r["turns"]))) | _H
    yok = sorted({x for _, a in r["turns"] for x in re.findall(r"\d+", a)} - zemin)
    return e + ([f"dayanaksız sayı: {', '.join(yok)}"] if yok else [])
