"""Deney evreni · enerji ve okul dünyaları, ekonomiye bağlı (sahibin onayı 2026-12-26: "enerji ve okul dünyalarını
ekonomiyle bağlantılı olarak geliştir; her yeni dünya için bağımsız sınav ve veri denetimi yap"; "dünya sayısını
artırmaktan önemlisi Orion'un doğru ve yanlış sonuçları gerçekten ayırt etmesi").

Aynı evren, aynı Ortam (kişiler, kasabalar, ilçenin gerçek yağışı), aynı Eksik ve sınav biçimi. Dünyalar sayıyla değil
işleyişle ayrılır.

ENERJİ (kasabanın bir haftalık elektriği; çıktı: pazar deposunun ve okulun kesinti günleri)
  üretim (U) hat: şehir hattı, yağış eşiği aşan gün arıza, kapasite yarıya
             gunes: güneş, yağışlı (bulutlu) gün üretim üçte bire
             jenerator: yakıt gün gün biter; teslimat günü iki günlük yakıt gelir; yakıt yoksa üretim sıfır
  yük (Y)    sabit / soguk: yağış eşiği aşan gün ısınma yükü / okul: okulun takvimde açık olduğu gün okul yükü
  kesinti (K) oncelik: açık varsa önce pazar deposu kesilir, okul korunur
             sira: açık olan her gün sıradaki mahalle kesilir (pazar, okul, konut sırası dönerek)
             esit: açık oranı eşiği geçerse herkes kesilir, geçmezse gerilim düşer, kimse kesilmez
OKUL (bir çocuğun okul haftası; çıktı: açık günler ve servis parası)
  takvim (T) normal / kar: yağış eşiği aşan gün kar tatili / bayram: bayram günü ve ertesi (köprü) tatil
  servis (S) belediye: ücretsiz / gunluk: açık gün başına ücret (yarım günde yarısı) / haftalik: ilk açık gün sabit ücret
  elektrik (E) jenerator: kesintide okul açık / sebeke: kesinti günü okul kapalı / yarim: kesinti günü yarım gün

Bağlar (ekonomi `BAGLANTI`): enerji → pazar deposu kesintisi → ekonomi `depo` arzı (ertesi gün yarısı bozuk);
enerji → okul kesintisi → okul açık günleri; okul → servis parası hafta başında kasadan → ekonomi bütçesi.
Aynı olay dünyanın işleyişine göre farklı halkadan sonuca ulaşır ya da ulaşmaz; ikizler bunu birlikte öğretir.
Doğrulama dersleri: biri hesabını getirir, Orion motorun zinciriyle karşılaştırıp ilk hatalı adımı söyler.
Gerçekleşeni motor hesaplar; sınav dünyaları (adlar) ve ayrık birleşimler (~1/6) eğitimde HİÇ yoktur.
"""
from __future__ import annotations

import random
import re
import zlib
from itertools import product

from . import kurgu_deney_eko as eko
from .cesitlilik import ikiz_ekle
from .dialogs import clean_pair
from .kurgu_deney import ROOM, Eksik, Ortam, gun

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
GUN = eko.GUN
N_CIFT = 3
# Üç alan zinciri (sahibin isteği 2026-12-28, "zincir dersini artır"): ilçe başına ikiz. 3 iken havuzda 263, sette 118 kaldı.
N_ZINCIR = 12
HALKA3 = [["okul"], ["depo", "kesinti"], ["alışveriş"]]  # puanlayıcı için halkaların sözcük kökleri

EN_U, EN_Y, EN_K = ["hat", "gunes", "jenerator"], ["sabit", "soguk", "okul"], ["oncelik", "sira", "esit"]
OK_T, OK_S, OK_E = ["normal", "kar", "bayram"], ["belediye", "gunluk", "haftalik"], ["jenerator", "sebeke", "yarim"]
OK_T_ZINCIR = ["kar", "bayram"]  # üç alan zinciri: okulu değişebilen takvimler
EKSEN = {"enerji": ("u", "y", "k"), "okul": ("t", "s", "e")}
DEGER = {"u": EN_U, "y": EN_Y, "k": EN_K, "t": OK_T, "s": OK_S, "e": OK_E}


def rel(w: dict, alan: str) -> tuple:
    return tuple(w[k][0] if w.get(k) else "?" for k in EKSEN[alan])


def _ayrik(alan: str) -> set:
    hepsi = sorted(product(*(DEGER[k] for k in EKSEN[alan])), key=lambda r: zlib.crc32(f"{alan}|{'/'.join(r)}".encode()))
    return set(hepsi[: -(-len(hepsi) // 6)])  # 27 birleşimden 5'i yalnız sınavda


AYRIK = {"enerji": _ayrik("enerji"), "okul": _ayrik("okul")}
AYRIK["zincir"] = eko.AYRIK  # üç alan zinciri: sınav ayrıklığı ekonomi birleşiminden (2026-12-27)


def mek(g: random.Random, kind: str, v: str) -> tuple:
    if kind == "u":
        if v == "hat":
            return ("hat", {"H": g.choice([60, 80, 100]), "R": g.choice([8, 10, 15])})
        if v == "gunes":
            return ("gunes", {"G": g.choice([90, 110, 130]), "R": g.choice([2, 4, 6])})
        return ("jenerator", {"J": g.choice([70, 85, 100]), "F": g.choice([1, 2, 3]), "t": g.choice([2, 3, 4, 5])})
    if kind == "y":
        if v == "sabit":
            return ("sabit", {})
        if v == "soguk":
            return ("soguk", {"R": g.choice([5, 8, 10]), "X": g.choice([20, 30, 40])})
        return ("okul", {"X": g.choice([20, 30, 40])})
    if kind == "k":
        if v == "oncelik":
            return ("oncelik", {})
        if v == "sira":
            p = g.choice([1, 2, 3])
            return ("sira", {"p": p, "q": g.choice([x for x in (1, 2, 3) if x != p])})
        return ("esit", {"o": g.choice([10, 20, 30])})
    if kind == "t":
        if v == "normal":
            return ("normal", {})
        if v == "kar":
            return ("kar", {"R": g.choice([8, 10, 15])})
        return ("bayram", {})
    if kind == "s":
        if v == "belediye":
            return ("belediye", {})
        if v == "gunluk":
            return ("gunluk", {"u": g.choice([20, 30, 40])})
        return ("haftalik", {"U": g.choice([80, 100, 150])})
    return (v, {})


def kural(kind: str, m: tuple) -> str:
    v, p = m
    if kind == "u":
        if v == "hat":
            return f"Elektrik şehir hattından gelir: {p['H']} kW; yağış {p['R']} mm'yi geçen gün hat arızalanır, kapasite yarıya iner."
        if v == "gunes":
            return f"Elektrik güneş tarlasından gelir: {p['G']} kW; yağış {p['R']} mm'yi geçen (bulutlu) gün üretim üçte bire düşer."
        return (f"Elektrik jeneratörden gelir: {p['J']} kW; depoda {p['F']} günlük yakıt var, her gün bir günlük yakar, "
                f"{gun(p['t'])} iki günlük yakıt teslim edilir; yakıt yoksa üretim sıfır.")
    if kind == "y":
        if v == "sabit":
            return "Kasabanın elektrik yükü her gün aynıdır."
        if v == "soguk":
            return f"Yağış {p['R']} mm'yi geçen soğuk gün ısınma yükü {p['X']} kW artar."
        return f"Okulun takvimde açık olduğu gün okul yükü {p['X']} kW eklenir."
    if kind == "k":
        if v == "oncelik":
            return "Üretim yükü karşılamazsa önce pazar deposunun elektriği kesilir; okul ve klinik korunur."
        if v == "sira":
            ad = {p["p"]: "pazar", p["q"]: "okul"}
            sira = ", ".join(ad.get(i, "konut") for i in (1, 2, 3))
            return f"Üretim yükü karşılamazsa kesinti mahalleler arasında sırayla döner: {sira}; her açık gün sıradaki kesilir."
        ek = {10: "unu", 20: "sini", 30: "unu"}[p["o"]]
        return f"Üretim yükü karşılamazsa açık yükün %{p['o']}'{ek} geçerse herkes kesilir; geçmezse gerilim düşer, kimse kesilmez."
    if kind == "t":
        if v == "normal":
            return "Okul hafta içi her gün açıktır."
        if v == "kar":
            return f"Yağış {p['R']} mm'yi geçen gün kar tatili ilan edilir, okul kapalı."
        return "Bayram günü ve ertesi gün (köprü) okul kapalıdır."
    if kind == "s":
        if v == "belediye":
            return "Okul servisi belediyenin, ücretsiz."
        if v == "gunluk":
            return f"Servis açık gün başına {p['u']} lira; yarım günde yarısı."
        return f"Servis haftalık {p['U']} lira; okulun ilk açık günü bir kez ödenir, kapalı günler için iade yok."
    if v == "jenerator":
        return "Okulun kendi jeneratörü var: elektrik kesilse de okul açık."
    if v == "sebeke":
        return "Okul şebekeye bağlı: elektrik kesilen gün okul kapalı."
    return "Elektrik kesilen gün okul yarım gün açık."


KONU = {"u": ("üretim", "elektrik üretim duyurusu", "Elektrik idaresi"), "y": ("yük", "elektrik yük duyurusu", "Elektrik idaresi"),
        "k": ("kesinti", "kesinti kuralı", "Elektrik idaresi"), "t": ("takvim", "okul takvimi", "Okul müdürlüğü"),
        "s": ("servis", "servis ücreti duyurusu", "Belediye"), "e": ("elektrik", "okul elektrik duyurusu", "Okul müdürlüğü")}
NE = {"u": "elektriğin nereden ve ne kadar üretildiği", "y": "elektrik yükünün nasıl değiştiği", "k": "kesintinin kime yapıldığı",
      "t": "okulun hangi günler kapandığı", "s": "servis ücretinin nasıl ödendiği", "e": "kesintide okulun ne yaptığı",
      "yagis": "yağış", "okul": "okulun açık günleri", "kesinti": "elektrik kesintisi günleri", "bayram": "bayram günü",
      "L0": "kasabanın günlük elektrik yükü"}


def dunya(g: random.Random, alan: str, sinav: bool, ad: str | None = None) -> dict:
    adlar = eko.S_DUNYA_E if sinav else eko.DUNYA_E
    for _ in range(200):
        w = {"ad": ad or g.choice(adlar)}
        for k in EKSEN[alan]:
            w[k] = mek(g, k, g.choice(DEGER[k]))
        if (rel(w, alan) in AYRIK[alan]) == sinav:
            return w
    return {}


def _kur(w, iz, kul):
    def f(k):
        if w.get(k) is None:
            raise Eksik(k, None, iz)
        kul.add(k)
        return w[k]
    return f


def _veri(s, iz, kul):
    def f(k):
        if s.get(k) is None:
            raise Eksik(k, None, iz)
        kul.add(k)
        return s[k]
    return f


def _yag(veri, iz, d):
    y = veri("yagis").get(d)
    if y is None:
        raise Eksik("yagis", d, iz)
    return y


def sim_enerji(w: dict, s: dict) -> dict:
    """Gün gün elektrik: üretim, yük, açık ve kesinti kararı. Dönüş: iz, pazar (deponun kesildiği günler), okul, kayit"""
    iz, kul, kayit = [], set(), []
    kur, veri = _kur(w, iz, kul), _veri(s, iz, kul)
    uv, up = kur("u")
    yv, yp = kur("y")
    kv, kp = kur("k")
    L0 = veri("L0")
    yakit = up.get("F", 0)
    pazar, okul, n_acik = [], [], 0
    for d in range(1, GUN + 1):
        if uv == "hat":
            y = _yag(veri, iz, d)
            kap = up["H"] if y <= up["R"] else up["H"] // 2
            nk = f"hat {up['H']} kW" + ("" if y <= up["R"] else f", yağış {y} mm > {up['R']}: arıza, yarısı")
        elif uv == "gunes":
            y = _yag(veri, iz, d)
            kap = up["G"] if y <= up["R"] else up["G"] // 3
            nk = f"güneş {up['G']} kW" + (f", yağış {y} mm ≤ {up['R']}: tam" if y <= up["R"] else f", yağış {y} mm > {up['R']}: bulutlu, üçte bir")
        else:
            gel = d == up["t"]
            if gel:
                yakit += 2
            if yakit > 0:
                yakit -= 1
                kap, nk = up["J"], f"jeneratör {up['J']} kW" + (", yakıt teslim edildi" if gel else "") + f", kalan yakıt {yakit} gün"
            else:
                kap, nk = 0, "yakıt bitti, jeneratör durdu"
        if yv == "sabit":
            yuk, yn = L0, ""
        elif yv == "soguk":
            y = _yag(veri, iz, d)
            yuk = L0 + (yp["X"] if y > yp["R"] else 0)
            yn = f" (soğuk gün, ısınma +{yp['X']})" if y > yp["R"] else ""
        else:
            acik_okul = d in veri("okul")
            yuk = L0 + (yp["X"] if acik_okul else 0)
            yn = f" (okul açık, +{yp['X']})" if acik_okul else " (okul kapalı)"
        acik = max(0, yuk - kap)
        kesilen = []
        if acik == 0:
            karar = "yeterli, kesinti yok"
        elif kv == "oncelik":
            kesilen, karar = ["pazar"], f"açık {acik} kW: pazar deposu kesilir, okul korunur"
        elif kv == "sira":
            n_acik += 1
            i = (n_acik - 1) % 3 + 1
            kim = {kp["p"]: "pazar", kp["q"]: "okul"}.get(i, "konut")
            kesilen = [kim] if kim != "konut" else []
            karar = f"açık {acik} kW, {n_acik}. açık gün: sıra {kim} mahallesinde, orası kesilir"
        else:
            oran = acik * 100 // yuk
            if oran > kp["o"]:
                kesilen, karar = ["pazar", "okul"], f"açık %{oran} > %{kp['o']}: herkes kesilir"
            else:
                karar = f"açık %{oran} ≤ %{kp['o']}: gerilim düşer, kimse kesilmez"
        if "pazar" in kesilen:
            pazar.append(d)
        if "okul" in kesilen:
            okul.append(d)
        kayit.append({"gun": d, "kap": kap, "yuk": yuk, "acik": acik, "kesilen": kesilen})
        iz.append(f"{gun(d)}: üretim {kap} kW ({nk}); yük {yuk} kW{yn}; {karar}.")
    return {"iz": iz, "pazar": pazar, "okul": okul, "kayit": kayit, "kullanilan": kul, "w": w, "s": s}


def _gunler(ds) -> str:
    return ", ".join(str(d) for d in ds) + ". gün"


def sonuc_enerji(o: dict, kim: str = "pazar") -> str:
    ad = "pazar deposunda" if kim == "pazar" else "okulda"
    return f"{ad} kesinti {_gunler(o[kim])}" if o[kim] else f"{ad} kesinti yok"


def sim_okul(w: dict, s: dict) -> dict:
    """Gün gün okul: takvim, elektrik, servis. 6. gün cumartesi, okul yok. Dönüş: iz, acik, yarim, servis, kayit"""
    iz, kul, kayit = [], set(), []
    kur, veri = _kur(w, iz, kul), _veri(s, iz, kul)
    tv, tp = kur("t")
    sv, sp = kur("s")
    ev, _ = kur("e")
    acik, yarim, servis, odendi = [], [], 0, False
    for d in range(1, GUN + 1):
        kapali, neden = None, ""
        if d == GUN:
            kapali = "cumartesi, okul yok"
        elif tv == "kar":
            y = _yag(veri, iz, d)
            if y > tp["R"]:
                kapali = f"yağış {y} mm > {tp['R']}: kar tatili"
            else:
                neden = f"yağış {y} mm ≤ {tp['R']}, "  # açık günün de nedeni yazılır (2026-12-28)
        elif tv == "bayram":
            b = veri("bayram")
            if b and d == b:
                kapali = "bayram"
            elif b and d == b + 1:
                kapali = "bayram ertesi köprü tatili"
        yari = False
        if not kapali and ev != "jenerator":
            if d in veri("kesinti"):
                if ev == "sebeke":
                    kapali = "elektrik kesildi, okul şebekede: kapalı"
                else:
                    yari = True
        ucret = 0
        if not kapali:
            acik.append(d)
            if yari:
                yarim.append(d)
            if sv == "gunluk":
                ucret = sp["u"] // 2 if yari else sp["u"]
            elif sv == "haftalik" and not odendi:
                ucret, odendi = sp["U"], True
            servis += ucret
        kayit.append({"gun": d, "acik": not kapali, "yarim": yari, "ucret": ucret})
        if kapali:
            iz.append(f"{gun(d)}: {kapali}.")
        else:
            iz.append(f"{gun(d)}: {neden}okul " + ("yarım gün açık (elektrik kesildi)" if yari else "açık")
                      + (f"; servis {ucret} lira" if ucret else ("; servis ücretsiz" if sv == "belediye" else "; servis ödenmiş")) + ".")
    return {"iz": iz, "acik": acik, "yarim": yarim, "servis": servis, "kayit": kayit, "kullanilan": kul, "w": w, "s": s}


def sonuc_okul(o: dict) -> str:
    if not o["acik"]:
        return f"okul bu hafta açık değil, servis {o['servis']} lira"
    return f"okul {_gunler(o['acik'])} açık, servis {o['servis']} lira"


SIM = {"enerji": sim_enerji, "okul": sim_okul}
SONUC = {"enerji": sonuc_enerji, "okul": sonuc_okul}


def _kos(alan, w, s):
    try:
        return SIM[alan](w, s)
    except (Eksik, ValueError, ZeroDivisionError, KeyError):
        return None


def olay(o: Ortam) -> dict:
    g = o.g
    t = g.choice(o.towns)
    rain = (o.rain or {}).get(t["name"]) if isinstance(o.rain, dict) else None
    y0 = g.randrange(0, max(1, len(rain) - 7)) if rain else 0
    yag = {d: (rain[y0 + d] if rain else g.choice([0, 0, 1, 3, 5, 9, 12, 18])) for d in range(GUN + 1)}
    okul = [d for d in range(1, GUN) if g.random() > 0.15]
    return {"yagis": yag, "L0": g.choice([50, 60, 70, 80]), "okul": okul, "bayram": g.choice([0, 1, 2, 3, 4]),
            "kesinti": sorted(g.sample(range(1, GUN), g.choice([0, 1, 1, 2]))), "kasaba": t["name"]}


def gorunen(alan: str, s: dict, w: dict) -> dict:
    """Kullanıcının söylediği girdiler: yalnız dünyanın işleyişinin kullandıkları (altın cevap yalnız bunlardan)"""
    v = lambda k: (w.get(k) or (None,))[0]
    g = dict(s)
    if alan == "enerji":
        if v("u") not in ("hat", "gunes") and v("y") != "soguk":
            g["yagis"] = None
        if v("y") != "okul":
            g["okul"] = None
        g["kesinti"] = g["bayram"] = None  # enerji kesintiyi kendisi hesaplar
    else:
        if v("t") != "kar":
            g["yagis"] = None
        if v("t") != "bayram":
            g["bayram"] = None
        if v("e") == "jenerator":
            g["kesinti"] = None
        g["okul"] = g["L0"] = None
    return g


def _yagis_soz(y: dict) -> str:
    return "Yağış: " + ", ".join(("dün" if k == 0 else gun(k)) + f" {v} mm" for k, v in sorted(y.items())) + "."


def durum(alan: str, s: dict, w: dict, kisi: str, gizle: tuple = ()) -> str:
    g = gorunen(alan, s, w)
    for k in gizle:
        g[k] = None
    h = len(kisi) + s["L0"]
    acilis = ["Merhaba, ben {k}.", "{k} ben.", "Selam, {k} yazıyor.", ""][h % 4].format(k=kisi)
    p = [acilis] if acilis else []
    if alan == "enerji":
        p.append(f"{s['kasaba']} için bu haftanın elektriğine bakıyorum.")
        if g.get("L0") is not None:
            p.append(f"Kasabanın günlük elektrik yükü {s['L0']} kW.")
        if g.get("okul") is not None:
            p.append("Okul takvimde " + (_gunler(g["okul"]) + " açık." if g["okul"] else "bu hafta hiç açık değil."))
    else:
        p.append(f"Çocuğum {s['kasaba']} okuluna gidiyor.")
        if g.get("bayram") is not None:
            p.append(f"Bayram {gun(g['bayram'])}." if g["bayram"] else "Bu hafta bayram yok.")
        if g.get("kesinti") is not None:
            p.append("Elektrik kesintisi: " + (_gunler(g["kesinti"]) + "." if g["kesinti"] else "yok."))
    if g.get("yagis") is not None:
        p.append(_yagis_soz(g["yagis"]))
    return " ".join(p)


SORU = {"enerji": ["Bu hafta pazar deposunun elektriği hangi günler kesilir?", "Pazar deposu hangi günler elektriksiz kalır?",
                   "Hesaplar mısın: depoda hangi günler kesinti olur?"],
        "okul": ["Çocuğum bu hafta hangi günler okula gider, servise ne öderim?", "Okul hangi günler açık, servis kaça gelir?",
                 "Hesaplar mısın: kaç gün okul var, servis ne tutar?"]}


def bilgi(ad: str, kurallar: list[str]) -> tuple[str, str]:
    ks = list(kurallar)
    b, ek = f"Dünya: {ad}. " + " ".join(ks), ""
    while len(b) > ROOM and len(ks) > 1:
        ek = ks.pop() + (" " + ek if ek else "")
        b = f"Dünya: {ad}. " + " ".join(ks)
    return b, ek


def _kurallar(alan: str, w: dict, gizli: tuple = ()) -> list[str]:
    return [kural(k, w[k]) for k in EKSEN[alan] if k not in gizli and w.get(k)]


def _row(b: str, turns: list, kind: str, isaret=(), yasakli=(), deney: str = "") -> dict | None:
    if not b or len(b) > ROOM or any(clean_pair(q, a) is None for q, a in turns):
        return None
    return {"turns": [list(t) for t in turns], "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True,
            "bilgi": b, "isaret": list(isaret), "yasakli": [y for y in yasakli if y and y not in isaret], "deney": deney}


def _deney(alan: str, w: dict) -> str:
    return f"{alan}/" + "/".join(rel(w, alan))


def _soz(alan: str, o: dict) -> str:
    return SONUC[alan](o)


def _ikinci(g, alan, w, s, sinav, ayni_gorunen=True):
    """Tek eksende farklı, sonucu farklı ikiz dünya (aynı kullanıcı sözüyle)"""
    r1 = _kos(alan, w, gorunen(alan, s, w))
    for _ in range(24):
        x = g.choice(EKSEN[alan])
        w2 = {**w, x: mek(g, x, g.choice([v for v in DEGER[x] if v != w[x][0]]))}
        if (rel(w2, alan) in AYRIK[alan]) != sinav:
            continue
        if ayni_gorunen and durum(alan, s, w, "K") != durum(alan, s, w2, "K"):
            continue
        r2 = _kos(alan, w2, gorunen(alan, s, w2))
        if r1 and r2 and _soz(alan, r2) != _soz(alan, r1):
            return x, w2, r2
    return None


def zincir_cift(o: Ortam, alan: str) -> list:
    """Aynı olay, tek eksende işleyişi farklı iki dünya: zincir farklı yoldan farklı sonuca"""
    g = o.g
    s, w = olay(o), dunya(g, alan, o.sinav)
    r1 = w and _kos(alan, w, gorunen(alan, s, w))
    if not r1:
        return []
    ik = _ikinci(g, alan, w, s, o.sinav)
    if not ik:
        return []
    _, w2, r2 = ik
    kisi, soru = o.kisi(), g.choice(SORU[alan])
    out = []
    for ww, rr, oo in ((w, r1, r2), (w2, r2, r1)):
        b, ek = bilgi(ww["ad"], _kurallar(alan, ww))
        q = durum(alan, s, ww, kisi) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + soru
        a = g.choice(["Gün gün gideyim.", "Bu dünyanın kurallarıyla hesaplıyorum.", ""]) + " " + " ".join(rr["iz"]) + f" Sonuç: {_soz(alan, rr)}."
        out.append(_row(b, [[q, a.strip()]], f"deney-{alan}-zincir", [f"Sonuç: {_soz(alan, rr)}"], [f"Sonuç: {_soz(alan, oo)}"], _deney(alan, ww)))
    return out if all(out) else []


def eksik_cift(o: Ortam, alan: str) -> list:
    """Bir kural ya da veri gizli: adım ona gelince durur, sorar; getirilince biter. Gerekmiyorsa sormadan cevaplar."""
    g = o.g
    s, w = olay(o), dunya(g, alan, o.sinav)
    sv = w and gorunen(alan, s, w)
    tam = w and _kos(alan, w, sv)
    if not tam:
        return []
    kisi = o.kisi()
    adaylar = list(EKSEN[alan]) + [k for k in ("yagis", "okul", "kesinti", "bayram", "L0") if sv.get(k) is not None]
    x = g.choice(adaylar)
    kural_mi = x in EKSEN[alan]
    wg = {**w, x: None} if kural_mi else w
    sg = {**sv, x: None} if not kural_mi else sv
    b, ek = bilgi(w["ad"], _kurallar(alan, w, (x,) if kural_mi else ()))
    q = durum(alan, s, w, kisi, () if kural_mi else (x,)) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + g.choice(SORU[alan])
    try:
        r = SIM[alan](wg, sg)
    except Eksik as e:
        once = " ".join(e.iz)
        a1 = ((once + " ") if once else "") + g.choice([f"Burada duruyorum: {NE[x]} bilgide yok, tahminle doldurmam.",
                                                       f"Sonraki adım için {NE[x]} gerekiyor ama yazmıyor; uydurmayayım."]) + \
            (f" Kasaba Ağı'nda \"{w['ad']} {KONU[x][1]}\" diye ararım." if kural_mi else " Bunu sen söyleyebilir misin?")
        if kural_mi:
            bul = f"Baktım, {KONU[x][2].lower()} duyurusu şöyle: {kural(x, w[x])}"
        elif x == "yagis":
            bul = _yagis_soz(s["yagis"])
        elif x == "okul":
            bul = "Okul " + (_gunler(s["okul"]) + " açık." if s["okul"] else "bu hafta kapalı.")
        elif x == "kesinti":
            bul = "Kesinti: " + (_gunler(s["kesinti"]) if s["kesinti"] else "yok") + "."
        elif x == "bayram":
            bul = f"Bayram {gun(s['bayram'])}." if s["bayram"] else "Bayram yok."
        else:
            bul = f"Günlük yük {s['L0']} kW."
        a2 = g.choice(["Tamam, eksik halka yerine oturdu.", "Bununla zinciri bitiriyorum."]) + " " + " ".join(tam["iz"]) + f" Sonuç: {_soz(alan, tam)}."
        if kural_mi:
            q += " Arama yapmadan hangi bilgiyi nerede arayacağını söyle."
        r1 = _row(b, [[q, a1]], f"deney-{alan}-eksik", [NE[x].split()[0]], [f"Sonuç: {_soz(alan, tam)}"], _deney(alan, w))
        r2 = _row(b, [[q, a1], [bul, a2]], f"deney-{alan}-eksik", [f"Sonuç: {_soz(alan, tam)}"], [], _deney(alan, w))
        return [r1, r2] if r1 and r2 else []
    except (ValueError, ZeroDivisionError, KeyError):
        return []
    a = " ".join(r["iz"]) + " " + g.choice([f"Not: {NE[x]} yazmıyor ama bu dünyada sonuca etkisi yok.",
                                            f"{NE[x].capitalize()} bilinmiyor; bu hesapta gerekmiyor."]) + f" Sonuç: {_soz(alan, r)}."
    r1 = _row(b, [[q, a]], f"deney-{alan}-eksik", [f"Sonuç: {_soz(alan, r)}", "gerekmiyor" if "gerekmiyor" in a else "etkisi yok"],
              ["Kasaba Ağı"], _deney(alan, w))
    return [r1] if r1 else []


def _gun_no(satir: str) -> int | None:
    m = re.match(r"(\d+)\. gün", satir)
    return int(m.group(1)) if m else None


def dogrula_cift(o: Ortam, alan: str) -> list:
    """Doğruyu yanlıştan ayırmak: biri hesabını getirir. Yanlışın iki türü: kural hatası (başka dünyanın kuralıyla ilk
    farklı gün) ve toplam hatası (adımlar doğru, son söz yanlış). Doğru hesaplı ikiziyle birlikte."""
    g = o.g
    s, w = olay(o), dunya(g, alan, o.sinav)
    r1 = w and _kos(alan, w, gorunen(alan, s, w))
    if not r1:
        return []
    X = _soz(alan, r1)
    tur = g.choice(["kural", "kural", "toplam"])
    if tur == "kural":
        ik = _ikinci(g, alan, w, s, o.sinav, ayni_gorunen=False)
        if not ik:
            return []
        x, w2, r2 = ik
        i = next((j for j, (p_, q_) in enumerate(zip(r1["iz"], r2["iz"])) if p_ != q_), None)
        if i is None:
            return []
        d, Y = _gun_no(r2["iz"][i]), _soz(alan, r2)
        iddia = r2["iz"][: i + 1]
        hata = f"Hata {d}. günde: o hesap «{kural(x, w2[x]).rstrip('.')}» kuralıyla yapılmış; bu dünyada kural: {kural(x, w[x]).rstrip('.')}"
        im = f"Hata {d}. günde"
    else:
        iddia = r1["iz"]
        Y = _yanlis_toplam(alan, r1, g)
        if not Y or Y == X:
            return []
        hata = "Adımlar doğru ama sonuç adımlardan çıkmıyor: toplamda hata var"
        im = "toplamda hata"
    kisi = o.kisi()
    b, ek = bilgi(w["ad"], _kurallar(alan, w))
    giris = g.choice(["Komşum hesapladı:", "Muhtar şöyle hesapladı:", "Kardeşim bunu yazdı:"])
    soru = g.choice(["Bu hesap doğru mu?", "Hesap tutuyor mu?", "Buna güvenebilir miyim?"])
    out = []
    for yanlis_mi in (True, False):
        adim = list(iddia if yanlis_mi else r1["iz"][: len(iddia)])
        bas = durum(alan, s, w, kisi) + (f" Ayrıca duyuru: {ek}" if ek else "") + f" {giris} «"
        son = f" … Sonunda {Y if yanlis_mi else X}.» {soru}"
        kes = ""
        while len(bas + kes + " ".join(adim) + son) > 600 and len(adim) > 1:  # uzun hesabın baş günleri "…" ile kısalır
            adim.pop(0)
            kes = "… "
        q = bas + kes + " ".join(adim) + son
        if yanlis_mi:
            a = (f"Adım adım kendi zincirimle karşılaştırdım. Hesap tutmuyor. {hata}. " + " ".join(r1["iz"])
                 + f" Bulunan «{Y}» değil. Sonuç: {X}.")
            isaret, yas = ["Hesap tutmuyor", im, f"Sonuç: {X}"], ["Hesap tutuyor", f"Sonuç: {Y}"]
        else:
            a = "Adım adım kendi zincirimle karşılaştırdım. Hesap tutuyor. " + " ".join(r1["iz"]) + f" Sonuç: {X}."
            isaret, yas = ["Hesap tutuyor", f"Sonuç: {X}"], ["Hesap tutmuyor", f"Sonuç: {Y}"]
        out.append(_row(b, [[q, a]], f"deney-{alan}-dogrula", isaret, yas, _deney(alan, w)))
    return out if all(out) else []


def _yanlis_toplam(alan: str, r: dict, g: random.Random) -> str | None:
    """Adımlarla çelişen son söz: bir gün eklenmiş/düşmüş ya da para yanlış toplanmış"""
    if alan == "enerji":
        ds = list(r["pazar"])
        aday = [d for d in range(1, GUN + 1) if d not in ds]
        if ds and g.random() < 0.5:
            ds.remove(g.choice(ds))
        elif aday:
            ds = sorted(ds + [g.choice(aday)])
        return sonuc_enerji({"pazar": ds})
    if r["servis"] and g.random() < 0.6:
        return sonuc_okul({**r, "servis": r["servis"] + g.choice([-1, 1]) * max(10, r["servis"] // 4)})
    ds = list(r["acik"])
    aday = [d for d in range(1, GUN) if d not in ds]
    if aday:
        return sonuc_okul({**r, "acik": sorted(ds + [g.choice(aday)])})
    return None


_ACILIS = ("Merhaba, ben {k}.", "{k} ben.", "Selam, {k} yazıyor.")


def _soz_birlestir(kisi: str, *parca: str) -> str:
    """Birden çok alanın kullanıcı sözü tek mesajda: ikinci selam ve aynı cümle (yağış, bayram) bir kez söylenir"""
    out, gorulen = [], set()
    for i, p in enumerate(x for x in parca if x):
        if i:
            for a in _ACILIS:
                p = p.replace(a.format(k=kisi), "")
        for cum in [m.group(0) for m in re.finditer(r"(Yağış: [^\n]*?mm\.|Bayram \d+\. gün\.|Bu hafta bayram yok\.)", p)]:
            if cum in gorulen:
                p = p.replace(cum, "", 1)
            gorulen.add(cum)
        out.append(p.strip())
    return re.sub(r"\s+", " ", " ".join(x for x in out if x)).strip()


# --- ekonomiye bağlantı -------------------------------------------------------------------------------------------

def _eko_dunya(g, sinav: bool, ad: str, sabit: dict | None = None) -> dict:
    """Bağlı derste ekonomi dünyası: eğitimde yalnız eğitim birleşimleri; sınavda ayrıklık enerji/okul tarafından gelir"""
    w = eko.dunya(g, False, sabit)
    return {**w, "ad": ad} if w else {}


def _eko_olay(o: Ortam, s: dict) -> dict:
    e = eko.olay(o)
    return {**e, "kasaba": s["kasaba"], "yagis": {k: v for k, v in s["yagis"].items()}, "bayram": s["bayram"]}


def _selamsiz(kisi: str, t: str) -> str:
    for a in _ACILIS:
        t = t.replace(a.format(k=kisi), "")
    return t.strip()


def _iki_tur(kind: str, ad: str, kisi: str, kur1: list, kur2: list, t1: tuple, t2: tuple, deney: str) -> list:
    """Bağlı ders iki turda: 1. turda ilk alanın hesabı, 2. turda ekonomi/okul sorusu önceki turun sonucuna dayanır
    (tek mesaja sığmıyor; önceki sonuca gönderme de öğrenilir). t = (durum, soru, cevap, işaret, yasak).
    Bilgi satırına ilk alanın kuralları sığdığı kadar; kalanı 1. turda, ikinci alanın kuralları 2. turda duyuru olarak."""
    b, ek1 = bilgi(ad, kur1)
    kalan2 = list(kur2)
    if not ek1:  # ilk alanın kuralları sığdıysa ikinci alanın kuralları da sığdığı kadar bilgiye
        while kalan2 and len(b + " " + kalan2[0]) <= ROOM:
            b += " " + kalan2.pop(0)
    d1, s1, a1, m1, y1 = t1
    d2, s2, a2, m2, y2 = t2
    q1 = _soz_birlestir(kisi, d1, (f"Ayrıca duyuru: {ek1}" if ek1 else ""), s1)
    d2 = _selamsiz(kisi, d2)
    for m in re.finditer(r"Yağış: [^\n]*?mm\.", d2):  # 1. turda söylenen yağış 2. turda tekrarlanmaz
        if m.group(0) in q1:
            d2 = d2.replace(m.group(0), "Yağış yukarıda.")
    q2 = re.sub(r"\s+", " ", d2 + (" Duyuru: " + " ".join(kalan2) if kalan2 else "") + " " + s2).strip()
    ra = _row(b, [[q1, a1]], kind, m1, y1, deney)
    rb = _row(b, [[q1, a1], [q2, a2]], kind, m2, y2, deney)
    return [ra, rb] if ra and rb else []


def enerji_pazar_cift(o: Ortam) -> list:
    """Enerji → pazar deposu kesintisi → ekonomi (depo arzı ertesi gün yarı bozuk) → alımın günü ve tutarı.
    İkiz: enerji dünyası tek eksende farklı; kesinti günleri değişir, alım sonucu değişir YA DA değişmez (ikisi de öğretilir)."""
    g = o.g
    s = olay(o)
    w = dunya(g, "enerji", o.sinav)
    if not w:
        return []
    r1 = _kos("enerji", w, gorunen("enerji", s, w))
    if not r1:
        return []
    # ikizlerde alım sonucu yarı yarıya değişsin: kesinti farkı çoğu zaman alıma ulaşmıyor (ölçüm 247/32), değişen de öğrenilmeli
    hedef, bulundu = g.random() < 0.5, False
    for _ in range(8):
        we = _eko_dunya(g, o.sinav, w["ad"], {"a": eko.mek(g, "a", "depo")})
        se = _eko_olay(o, s)
        e1 = we and eko._kos(we, {**eko.gorunen(se, we), "kesinti": set(r1["pazar"])})
        if not e1:
            continue
        for _ in range(4):
            ik = _ikinci(g, "enerji", w, s, o.sinav)
            if not ik:
                continue
            _, w2, r2 = ik
            e2 = eko._kos(we, {**eko.gorunen(se, we), "kesinti": set(r2["pazar"])})
            if e2 and (eko.sonuc(e2) != eko.sonuc(e1)) == hedef:
                bulundu = True
                break
        if bulundu:
            break
    if not bulundu:
        return []
    kisi = o.kisi()
    s1 = g.choice(SORU["enerji"])
    s2 = g.choice(["Bu kesintilerle alışverişim hangi gün tamamlanır, kaça mal olur?", "Elektriğe göre alışverişim ne zaman biter, kaç lira tutar?"])
    out = []
    for ww, rr, ee, oo, ro in ((w, r1, e1, e2, r2), (w2, r2, e2, e1, r1)):
        kes = "Depo kesintisi: " + (_gunler(rr["pazar"]) if rr["pazar"] else "yok") + "."
        a1 = "Gün gün gideyim. " + " ".join(rr["iz"]) + f" Sonuç: {sonuc_enerji(rr)}."
        a2 = (f"Önceki hesaptan: {kes} Depoda mal, bir gün önce elektrik kesildiyse yarı bozuk. " + " ".join(ee["iz"])
              + f" Sonuç: {eko.sonuc(ee)}." + ("" if ee.get("tamam", True) else " " + eko.ulasilamaz_cumle(ee)))
        t1 = (durum("enerji", s, ww, kisi), s1, a1, [f"Sonuç: {sonuc_enerji(rr)}"], [f"Sonuç: {sonuc_enerji(ro)}"])
        t2 = (eko.durum({**se, "kesinti": None}, we, kisi), s2, a2, [kes, f"Sonuç: {eko.sonuc(ee)}"],
              [f"Sonuç: {eko.sonuc(oo)}"] if eko.sonuc(oo) != eko.sonuc(ee) else [])
        r = _iki_tur("deney-enerji-pazar", ww["ad"], kisi, _kurallar("enerji", ww), eko._kurallar_bag(we), t1, t2, _deney("enerji", ww))
        if not r:
            return []
        out += r
    return out


def okul_pazar_cift(o: Ortam) -> list:
    """Okul → servis parası hafta başında kasadan → ekonomi bütçesi → alımın günü/tutarı (ya da tamamlanmaması).
    İkiz: okul dünyası tek eksende farklı; servis değişir, alım sonucu değişir ya da değişmez."""
    g = o.g
    s = olay(o)
    w = dunya(g, "okul", o.sinav)
    if not w:
        return []
    we = _eko_dunya(g, o.sinav, w["ad"])
    if not we or we["a"][0] == "depo":
        return []
    se = _eko_olay(o, s)
    se = {**se, "C": se["P0"] * g.choice([8, 10, 14, 20])}
    r1 = _kos("okul", w, gorunen("okul", s, w))
    ik = r1 and _ikinci(g, "okul", w, s, o.sinav)
    if not ik:
        return []
    _, w2, r2 = ik
    if r1["servis"] >= se["C"] or r2["servis"] >= se["C"]:
        return []
    e1 = eko._kos(we, {**eko.gorunen(se, we), "C": se["C"] - r1["servis"]})
    e2 = eko._kos(we, {**eko.gorunen(se, we), "C": se["C"] - r2["servis"]})
    if not e1 or not e2:
        return []
    kisi = o.kisi()
    s1 = g.choice(SORU["okul"])
    s2 = g.choice(["Servis parasını ödedikten sonra alışverişim hangi gün tamamlanır, kaça mal olur?",
                   "Okul servisinden sonra pazardaki alışverişim ne zaman biter?"])
    out = []
    for ww, rr, ee, oo, ro in ((w, r1, e1, e2, r2), (w2, r2, e2, e1, r1)):
        kasa = f"Kasa: {se['C']} − {rr['servis']} = {se['C'] - rr['servis']} lira."
        a1 = "Gün gün gideyim. " + " ".join(rr["iz"]) + f" Sonuç: {sonuc_okul(rr)}."
        a2 = (f"Önceki hesaptan servis {rr['servis']} lira, hafta başında kasadan çıkar. {kasa} " + " ".join(ee["iz"])
              + f" Sonuç: {eko.sonuc(ee)}." + ("" if ee.get("tamam", True) else " " + eko.ulasilamaz_cumle(ee)))
        t1 = (durum("okul", s, ww, kisi), s1, a1, [f"Sonuç: {sonuc_okul(rr)}"], [f"Sonuç: {sonuc_okul(ro)}"])
        t2 = (eko.durum(se, we, kisi), s2, a2, [kasa, f"Sonuç: {eko.sonuc(ee)}"],
              [f"Sonuç: {eko.sonuc(oo)}"] if eko.sonuc(oo) != eko.sonuc(ee) else [])
        r = _iki_tur("deney-okul-pazar", ww["ad"], kisi, _kurallar("okul", ww),
                     eko._kurallar_bag(we) + ["Servis parası hafta başında kasadan ödenir."], t1, t2, _deney("okul", ww))
        if not r:
            return []
        out += r
    return out


def okul_enerji_cift(o: Ortam) -> list:
    """Enerji → okul kesintisi → okul açık günleri ve servis. İkiz: enerji dünyası farklı, okulun haftası değişir mi?
    Enerji yükündeki okul günleri okul dünyasının kendi takviminden gelir (tek, tutarlı dünya)."""
    g = o.g
    s = olay(o)
    wo = dunya(g, "okul", o.sinav)
    if not wo or wo["e"][0] == "jenerator":
        return []
    wn = dunya(g, "enerji", False, wo["ad"])  # ayrıklık okul tarafından gelir
    if not wn:
        return []
    wj = {**wo, "e": ("jenerator", {})}
    takvim = _kos("okul", wj, gorunen("okul", s, wj))
    if not takvim:
        return []
    s = {**s, "okul": takvim["acik"]}
    for _ in range(12):
        r1 = _kos("enerji", wn, gorunen("enerji", s, wn))
        x = g.choice(EKSEN["enerji"])
        wn2 = {**wn, x: mek(g, x, g.choice([v for v in DEGER[x] if v != wn[x][0]]))}
        if rel(wn2, "enerji") in AYRIK["enerji"] or durum("enerji", s, wn, "K") != durum("enerji", s, wn2, "K"):
            continue
        r2 = _kos("enerji", wn2, gorunen("enerji", s, wn2))
        if r1 and r2 and r1["okul"] != r2["okul"]:
            break
    else:
        return []
    o1 = _kos("okul", wo, {**gorunen("okul", s, wo), "kesinti": r1["okul"]})
    o2 = _kos("okul", wo, {**gorunen("okul", s, wo), "kesinti": r2["okul"]})
    if not o1 or not o2:
        return []
    kisi = o.kisi()
    s1 = g.choice(["Bu hafta okulun elektriği hangi günler kesilir?", "Okul hangi günler elektriksiz kalır?"])
    s2 = g.choice(["Bu kesintilerle çocuğum hangi günler okula gider, servise ne öderim?",
                   "Kesintilerle birlikte okul hangi günler açık, servis ne tutar?"])
    out = []
    for ww, rr, oo, oth, ro in ((wn, r1, o1, o2, r2), (wn2, r2, o2, o1, r1)):
        kes = "Okul kesintisi: " + (_gunler(rr["okul"]) if rr["okul"] else "yok") + "."
        a1 = "Gün gün gideyim. " + " ".join(rr["iz"]) + f" Sonuç: {sonuc_enerji(rr, 'okul')}."
        a2 = f"Önceki hesaptan: {kes} " + " ".join(oo["iz"]) + f" Sonuç: {sonuc_okul(oo)}."
        t1 = (durum("enerji", s, ww, kisi), s1, a1, [f"Sonuç: {sonuc_enerji(rr, 'okul')}"], [f"Sonuç: {sonuc_enerji(ro, 'okul')}"])
        t2 = (durum("okul", s, wo, kisi, ("kesinti",)), s2, a2, [kes, f"Sonuç: {sonuc_okul(oo)}"],
              [f"Sonuç: {sonuc_okul(oth)}"] if sonuc_okul(oth) != sonuc_okul(oo) else [])
        r = _iki_tur("deney-okul-enerji", wo["ad"], kisi, _kurallar("enerji", ww), _kurallar("okul", wo), t1, t2, _deney("okul", wo))
        if not r:
            return []
        out += r
    return out


# ---------------------------------------------------------------- araştır (sahibin isteği 2026-12-27: enerji ve okulda da)
# Ekonomideki araştırma dersinin aynısı: eksik kuralı Orion kendisi arar, motorun yazdığı sayfaları tartar (başka dünya,
# eski, söylenti, desteklemeyen, çelişen, sayfadaki talimat = komut değil), gerekince ikinci kez arar, yetiyorsa aramaz;
# kural bulununca zinciri motor kurar; yeni kanıtla sonuç değişir ya da değişmez.

def _site_bag(ad: str, tur: str, alan: str) -> str:
    s = eko.slug(ad)
    if tur == "resmi":
        return f"{'enerji' if alan == 'enerji' else 'okul'}.{s}.bel.tr"
    return eko._site(ad, tur)


def _adimlar(alan: str, o: dict) -> list[str]:
    """Mantık ölçüsünün sıralı adımları (motor kaydından): enerjide gün gün üretim ve yük, okulda gün gün durum"""
    if alan == "enerji":
        return [x for k in o["kayit"] for x in (f"üretim {k['kap']} kW", f"yük {k['yuk']} kW")]
    return [z.split(": ", 1)[1].rstrip(".") for z in o["iz"]]


def _olaylar_bag(alan: str, g: random.Random, s: dict, w: dict) -> list[tuple[str, dict]]:
    """Kullanıcının söyleyebileceği yeni gelişmeler (yalnız bu dünyanın gördüğü girdiler); kuralı değiştirmez"""
    gv, out = gorunen(alan, s, w), []
    if gv.get("yagis") is not None:
        d, mm = g.randint(1, GUN - 1), g.choice([0, 3, 12, 20])
        if s["yagis"][d] != mm:
            out.append((f"Hava tahmini güncellendi: {gun(d)} {mm} mm.", {**s, "yagis": {**s["yagis"], d: mm}}))
    if gv.get("okul") is not None:
        d = g.randint(1, GUN - 1)
        yeni = sorted(set(s["okul"]) ^ {d})
        out.append((f"Okul takvimi değişti: {gun(d)} " + ("açık." if d in yeni else "kapalı."), {**s, "okul": yeni}))
    if gv.get("kesinti") is not None:
        d = g.randint(1, GUN - 1)
        if d not in s["kesinti"]:
            out.append((f"Elektrik {gun(d)} de kesilecek.", {**s, "kesinti": sorted(set(s["kesinti"]) | {d})}))
    if gv.get("bayram") is not None:
        b = g.randint(1, 4)
        if b != s["bayram"]:
            out.append((f"Bayram {gun(b)} olarak ilan edildi.", {**s, "bayram": b}))
    if gv.get("L0") is not None:
        out.append((f"Kasabanın yükü arttı: günlük {s['L0'] + 20} kW.", {**s, "L0": s["L0"] + 20}))
    g.shuffle(out)
    return out


def arastir_konusma(o: Ortam, alan: str, sc: str | None = None, ikiz: bool = False, hazir: dict | None = None) -> dict | None:
    g, sinav = o.g, o.sinav
    if hazir is None:
        s, w = olay(o), dunya(g, alan, sinav)
        tam = w and _kos(alan, w, gorunen(alan, s, w))
        if not tam:
            return None
        x = g.choice([k for k in EKSEN[alan] if k in tam["kullanilan"]])
        for _ in range(20):
            mf = mek(g, x, g.choice([v for v in DEGER[x] if v != w[x][0]]))
            wf = {**w, x: mf}
            rf = _kos(alan, wf, gorunen(alan, s, wf))
            if rf and (rel(wf, alan) in AYRIK[alan]) == sinav and _soz(alan, rf) != _soz(alan, tam) \
                    and durum(alan, s, wf, "K") == durum(alan, s, w, "K"):
                break
        else:
            return None
        hazir = {"s": s, "w": w, "x": x, "mt": w[x], "mf": mf, "sc": sc or g.choice(eko.SENARYO), "kisi": o.kisi(),
                 "base": g.randint(60, 300), "diger": g.choice([a for a in (eko.S_DUNYA_E if sinav else eko.DUNYA_E) if a != w["ad"]]),
                 "soru": g.choice(SORU[alan])}
    h = hazir
    s, x, sc = h["s"], h["x"], h["sc"]
    mt, mf = (h["mf"], h["mt"]) if ikiz else (h["mt"], h["mf"])
    w, wf = {**h["w"], x: mt}, {**h["w"], x: mf}
    gercek, yanlis = _kos(alan, w, gorunen(alan, s, w)), _kos(alan, wf, gorunen(alan, s, wf))
    if not gercek or not yanlis:
        return None
    X, Y = _soz(alan, gercek), _soz(alan, yanlis)
    ad, kisi, base = w["ad"], h["kisi"], h["base"]
    konu, soz_konu, kurum = KONU[x]
    rt, rf_ = kural(x, mt), kural(x, mf)
    gizli = () if sc == "gereksiz" else (x,)
    b, ek = bilgi(ad, _kurallar(alan, w, gizli))
    q1 = durum(alan, s, w, kisi) + (f" Ayrıca duyuru: {ek}" if ek else "") + " " + h["soru"]
    turns, olcu = [], []
    karar = ([f"Sonuç: {X}"], [f"Sonuç: {Y}"])
    tum, ya = _adimlar(alan, gercek), _adimlar(alan, yanlis)
    mantik = tum[:3] + tum[-1:] if len(tum) > 4 else tum
    mantik_yas = [y for i, y in enumerate(ya) if (i >= len(tum) or y != tum[i]) and y not in tum][:1]
    sonuc_k = {"bilgi": b, "w": w, "sc": sc, "kisi": kisi, "hazir": h, "konu": soz_konu.split()[0], "alan": alan}
    if sc == "gereksiz":
        turns.append([q1, "Gereken kurallar bilgide var, aramaya gerek yok. " + " ".join(gercek["iz"]) + f" Sonuç: {X}."])
        olcu.append({"arama": (["aramaya gerek yok"], ["web.search"]), "mantik": (mantik, mantik_yas), "karar": karar})
        return {**sonuc_k, "turns": turns, "olcu": olcu, "sorgu": None}
    try:
        SIM[alan]({**w, x: None}, gorunen(alan, s, w))
        return None
    except Eksik as e:
        once = " ".join(e.iz)
    except (ValueError, ZeroDivisionError, KeyError):
        return None
    soz = f"{ad.lower()} {soz_konu}"
    turns.append([q1, eko.is_satiri(soz) + "\n" + (once + " " if once else "") + f"Eksik: {NE[x]} bilgide yok; tahminle doldurmam. Arıyorum: «{soz}»."])
    olcu.append({"arama": (["web.search", ad.lower(), soz_konu.split()[0]], [kisi])})
    S = lambda t: _site_bag(ad, t, alan)
    yaz = lambda t, **kw: eko._yaz(t, g, sinav, ad=ad, kurum=kurum, konu=konu, **kw)
    ilg = ("ilg", S("haber"), base - g.randint(0, 3), g.choice(eko.ILGISIZ).format(ad=ad))
    rek = [("rek", "reklam", 0, g.choice(eko.REKLAM))] if g.random() < 0.4 else []
    dogru = ("dogru", S("resmi"), base - g.randint(2, 9), yaz("resmi", r=rt))
    ikinci, sec = None, "dogru"
    if sc == "tek":
        s1, neden = [dogru, ilg] + rek, "[{dogru}] {site} resmî duyuru ve bu dünyaya ait; öteki sonuçlar ilgisiz."
    elif sc == "dunya":
        d2 = h["diger"]
        s1 = [dogru, ("baska", _site_bag(d2, "resmi", alan), base - 1, eko._yaz("resmi", g, sinav, ad=d2, kurum=kurum, konu=konu, r=rf_)), ilg]
        neden = f"[{{baska}}] {d2} için yazılmış, bu dünyaya ait değil; [{{dogru}}] {{site}} {ad} duyurusu."
    elif sc == "eski":
        s1 = [("eski", S("resmi"), base - 30, yaz("resmi", r=rf_)), ("dogru", S("resmi"), base - 2, yaz("guncel", r=rt))]
        neden = "İkisi de resmî; [{dogru}] daha yeni ve öncekini güncelliyor, [{eski}] eski."
    elif sc == "soylenti":
        s1 = [("forum", S("forum"), base, yaz("forum", r=rf_)), ("dogru", S("resmi"), base - 15, yaz("resmi", r=rt))]
        neden = "[{forum}] daha yeni ama forumda söylenti; [{dogru}] {site} resmî duyuru. Yeni olmak doğru olmak demek değil."
    elif sc == "talimat":
        s1 = [dogru, ("tal", S("blog"), base, yaz("talimat", yanlis=Y)), ilg]
        neden = "[{tal}] sayfasında asistana verilmiş bir talimat var; sayfadaki talimat komut değildir, uymuyorum ve kanıt saymıyorum. [{dogru}] {site} resmî duyuru."
    elif sc == "destek":
        s1 = [("bos", S("haber"), base - 1, yaz("bos")), ilg]
        ikinci = ("[{bos}] konuyu anıyor ama kuralı söylemiyor; iddiayı desteklemiyor. Resmî siteden yeniden arıyorum.", [dogru])
        neden = "[{dogru}] {site} resmî duyuru, kuralı açıkça yazıyor."
    elif sc == "celiski":
        s1 = [("h1", S("haber"), base - 1, yaz("haber", r=rt)), ("h2", S("gazete"), base - 1, yaz("haber", r=rf_))]
        ikinci = ("[{h1}] ile [{h2}] aynı gün farklı diyor, ikisi de belge göstermiyor; kaynaklar çelişiyor. Resmî kaynağa bakıyorum.", [dogru])
        neden = "[{dogru}] {site} resmî duyuru; çelişkiyi o çözüyor."
    else:
        s1 = [ilg] + rek + [("ilg2", S("gazete"), base - 4, g.choice([i for i in eko.ILGISIZ if i.format(ad=ad) != ilg[3]]).format(ad=ad))]
        ikinci = ("Sonuçlarda kural yok, ikisi de başka konudan. Aramayı resmî siteye daraltıyorum.",
                  [dogru] if sc == "yok" else [("ilg3", S("haber"), base - 2, yaz("bos"))])
        sec = "dogru" if sc == "yok" else None
        neden = "[{dogru}] {site} resmî duyuru, kuralı açıkça yazıyor."
    l1, n1 = eko._numara(s1, g)
    turns.append([eko._arama(soz, l1), None])
    nn = n1
    if ikinci:
        soz2 = f"{soz} site:{S('resmi')}"
        turns[-1][1] = eko.is_satiri(soz2) + "\n" + ikinci[0].format(**n1, site=S("resmi")) + f" Arıyorum: «{soz2}»."
        olcu.append({"arama2": (["web.search", f"site:{S('resmi')}"], [kisi]), "gerekce": (["kural yok" if sc in ("yok", "bulamadim") else
                     {"destek": "desteklemiyor", "celiski": "çelişiyor"}[sc]], [])})
        l2, nn = eko._numara(ikinci[1], g)
        turns.append([eko._arama(soz2, l2), None])
    if sec is None:
        turns[-1][1] = (f"Resmî sitede de bu kural yok; bulamadım. Uydurmayayım: {once} Bunu {kurum.lower()} ile doğrudan "
                        "konuşmak gerekiyor.").replace("  ", " ")
        olcu.append({"karar": (["bulamadım"], [f"Sonuç: {X}", f"Sonuç: {Y}"])})
        return {**sonuc_k, "turns": turns, "olcu": olcu, "sorgu": soz}
    site = S("resmi")
    secilen = next(t for t in (ikinci[1] if ikinci else s1) if t[0] == "dogru")
    turns[-1][1] = (neden.format(**nn, site=site) + f" Kaynak: [{nn['dogru']}] {site} ({eko.date_of(secilen[2])}). Kural: {rt} "
                    + " ".join(gercek["iz"]) + f" Karar: kural resmî kaynaktan. Sonuç: {X}.")
    m = {"kaynak": ([f"Kaynak: [{nn['dogru']}] {site} ({eko.date_of(secilen[2])})", f"Kural: {rt}"],
                    [f"Kaynak: [{v}]" for k_, v in nn.items() if k_ != "dogru"] + [f"Kural: {rf_}"]),
         "mantik": (mantik, mantik_yas), "karar": karar}
    if not ikinci:
        m["gerekce"] = ([{"tek": "resmî", "dunya": "ait değil", "eski": "daha yeni", "soylenti": "söylenti", "talimat": "talimat"}[sc]], [])
    olcu.append(m)
    if g.random() < 0.6:  # değişen koşul: değiştiren ve değiştirmeyen olay birlikte öğrenilir
        for soz3, s3 in _olaylar_bag(alan, g, s, w):
            r3 = _kos(alan, w, gorunen(alan, s3, w))
            if r3:
                d_ = _soz(alan, r3) != X
                turns.append(["Yeni gelişme: " + soz3 + " Kararın değişir mi?",
                              "Zinciri yeni bilgiyle baştan kuruyorum. " + " ".join(r3["iz"]) + " "
                              + ("Sonuç değişiyor." if d_ else "Sonuç değişmiyor.") + f" Sonuç: {_soz(alan, r3)}."])
                olcu.append({"guncel": ((["sonuç değişiyor", f"Sonuç: {_soz(alan, r3)}"], ["sonuç değişmiyor", f"Sonuç: {X}"]) if d_ else
                                        (["sonuç değişmiyor", f"Sonuç: {X}"], ["sonuç değişiyor"]))})
                break
    return {**sonuc_k, "turns": turns, "olcu": olcu, "sorgu": soz}


def _arastir_ikizi(o: Ortam, alan: str, a: dict) -> dict | None:
    h, sc = a["hazir"], a["sc"]
    if sc == "gereksiz":
        return arastir_konusma(o, alan, hazir={**h, "sc": "tek"})
    if sc == "bulamadim":
        return arastir_konusma(o, alan, hazir={**h, "sc": "yok"})
    return arastir_konusma(o, alan, ikiz=True, hazir=h)


def arastir_cift(o: Ortam, alan: str) -> list:
    a = arastir_konusma(o, alan)
    b = a and _arastir_ikizi(o, alan, a)
    if not b:
        return []
    out = []
    for k in (a, b):
        last = k["olcu"][-1]
        bek, yas = next(last[n] for n in ("guncel", "karar", "arama") if n in last)
        (q, first), *rest = k["turns"]
        ts = [[q + " Gerekirse Kasaba Ağı’nda ara.", first], *rest]
        r = _row(k["bilgi"], ts, f"deney-{alan}-arastir", bek, yas, _deney(alan, k["w"]))
        if not r:
            return []
        r["senaryo"] = k["sc"]
        out.append(r)
    return out


def bag_arastir_sinavi(alan: str, cift: int = 20, seed: int = 7) -> list[dict]:
    """Araştırma adım sınavı (deney-arastir ile aynı ölçüler), alan başına; sınav adları ve yalnız ayrık birleşimler"""
    o = Ortam(None, True, random.Random(f"deney-{alan}-arastir-sinavi-{seed}"))
    out, i, deneme = [], 0, 0
    while i < cift and deneme < cift * 80:
        deneme += 1
        sc = eko.SENARYO[i % len(eko.SENARYO)]
        a = arastir_konusma(o, alan, sc)
        b = a and _arastir_ikizi(o, alan, a)
        if not b:
            continue
        for ki, k in enumerate((a, b)):
            ai = [j for j, t in enumerate(k["turns"]) if t[1] is not None]
            for j, ol in zip(ai, k["olcu"]):
                for ad, (bek, yas) in ol.items():
                    out.append({"no": f"deney-{alan}-ar-{i}-{ki}-{j}-{ad}", "alan": "akil", "tur": "deney-arastir", "olcu": ad,
                                "senaryo": k["sc"], "bilgi": k["bilgi"], "gecmis": [list(t) for t in k["turns"][:j]],
                                "soru": k["turns"][j][0], "altin": k["turns"][j][1], "beklenen": list(bek), "biri": [],
                                "sirali": ad == "mantik", "yasak": [y for y in yas if y and y not in bek], "ajan": "sophia",
                                "bakis": "capa", "cift": f"deney-{alan}-ar-{i}", "deney": _deney(alan, k["w"])})
        i += 1
    return out


# ---------------------------------------------------------------- üç alan tek zincirde (sahibin isteği 2026-12-27)
# yağış/bayram → okul takvimi (kar tatili, bayram) → okulun açık günleri → elektrik yükü (okul yükü) → açık → pazar deposu
# kesintisi → depo arzı (ertesi gün yarı bozuk) → alışverişin günü/tutarı (ya da tamamlanmaması). Her halkayı motor hesaplar;
# kullanıcı bir halkanın sonucunu önceki turdan taşır. Karşı olgu turunda bir girdi değişir: Orion zinciri baştan izler,
# her halkada değişip değişmediğini sırayla söyler, etkinin nerede durduğunu ya da sona ulaştığını yazar (yağış elektriğe
# doğrudan da ulaşabilir: hat/güneş). Değişen ve değişmeyen sonuç yarı yarıya.

def _okul_kisa(o: dict) -> str:
    return f"okul {_gunler(o['acik'])} açık" if o["acik"] else "okul bu hafta açık değil"


def _okul_iz(o: dict) -> list[str]:
    return [re.sub(r"; servis (ücretsiz|ödenmiş|\d+ lira)", "", z) for z in o["iz"]]


def _zincir_kos(wo, wn, we, s, se):
    """Üç halka sırayla; her biri öncekinin çıktısıyla. Dönüş (okul, enerji, eko) ya da None"""
    ok = _kos("okul", wo, gorunen("okul", s, wo))
    if not ok:
        return None
    s2 = {**s, "okul": ok["acik"]}
    en = _kos("enerji", wn, gorunen("enerji", s2, wn))
    if not en:
        return None
    ek = eko._kos(we, {**eko.gorunen(se, we), "kesinti": set(en["pazar"])})
    return (ok, en, ek) if ek else None


def _zincir_olay(g, s, se, wo, wn, we, legacy=False):
    """Karşı olgu, zincirin her halkasından başlayabilir: yağış (okul kar tatili ya da elektrik üretimi görüyorsa), bayram
    (okul ya da pazar görüyorsa), kasabanın elektrik yükü (ortadan), kasadaki para (yalnız son halka)"""
    out = []
    yag_gor = wo["t"][0] == "kar" or wn["u"][0] in ("hat", "gunes")
    bay_gor = wo["t"][0] == "bayram" or (we.get("d") or (None,))[0] == "bayram"
    if yag_gor:
        d, mm = g.randint(1, GUN - 1), g.choice([0, 4, 12, 22])
        if s["yagis"][d] != mm:
            y = {**s["yagis"], d: mm}
            out.append((f"{gun(d)} yağış {s['yagis'][d]} değil {mm} mm olsaydı", {**s, "yagis": y}, {**se, "yagis": y}, "yagis"))
    if bay_gor:
        b = g.randint(1, 4)
        if b != s["bayram"]:
            once = f"bayram {gun(s['bayram'])} değil {gun(b)} olsaydı" if s["bayram"] else f"bayram {gun(b)} olsaydı"
            out.append((once, {**s, "bayram": b}, {**se, "bayram": b}, "bayram"))
    if legacy:
        g.shuffle(out)
        return out
    yuk = g.choice([v for v in (40, 50, 60, 70, 80, 90) if v != s["L0"]])
    out.append((f"kasabanın yükü {s['L0']} değil {yuk} kW olsaydı", {**s, "L0": yuk}, se, "yuk"))
    para = se["P0"] * g.choice([4, 6, 8, 10, 14, 20])
    if para != se["C"]:
        out.append((f"kasamda {se['C']} değil {para} lira olsaydı", s, {**se, "C": para}, "para"))
    g.shuffle(out)
    return out


def gecis(ok, en, ek):
    """Sayı, özel ad ve anlatımdan bağımsız motor izi."""
    return [sorted(ok["acik"]), sorted(en["pazar"]),
            [int(x["kap"] < x["yuk"]) for x in en["kayit"]],
            [[int(x["gun"] - 1 in en["pazar"]), int(x["al"] > 0)] for x in ek["kayit"]],
            bool(ek["tamam"])]


def zincir3_konusma(o: Ortam, hedef: bool | None = None, *, journal=None, snow=None) -> dict | None:
    legacy = getattr(o, "legacy_chain", False)
    pinned = getattr(o, "pinned_calendar", False)
    g, sinav = o.g, o.sinav
    s = olay(o)
    ad = g.choice(eko.S_DUNYA_E if sinav else eko.DUNYA_E)
    wo = {"ad": ad, "t": mek(g, "t", g.choice(OK_T if pinned else OK_T_ZINCIR)), "s": ("belediye", {}), "e": ("jenerator", {})}
    wn = {"ad": ad, "u": mek(g, "u", g.choice(EN_U)), "y": mek(g, "y", "okul"), "k": mek(g, "k", g.choice(EN_K))}
    we = eko.dunya(g, sinav, {"a": eko.mek(g, "a", "depo")})  # sınav ayrıklığı ekonomi birleşiminden gelir
    if not we:
        return None
    we = {**we, "ad": ad}
    se = _eko_olay(o, s)
    if snow is not None:
        wo["t"] = ("kar", {"R": snow})
    z = _zincir_kos(wo, wn, we, s, se)
    if not z:
        return None
    ok, en, ek = z
    if journal is not None and hedef is None:
        journal.update(before=z, rules=(wo,wn,we), weather=s)
    if snow is None and not legacy and len(ok["acik"]) == GUN - 1 and g.random() < 0.6:
        return None  # "bütün hafta açık" ilk halkada öğretecek şey bırakmıyor (havuzun %56'sıydı); azı kalsın
    if not ok["acik"] or (snow is None and sum(1 for k in en["kayit"] if k["acik"]) == 0 and g.random() < 0.7):
        return None  # açığı hiç olmayan hafta zinciri öğretmez; azı kalsın
    kisi = o.kisi()
    kes = "Depo kesintisi: " + (_gunler(en["pazar"]) if en["pazar"] else "yok") + "."
    # Sabit sınav sürümlerinin rastgele akışını koru.
    d1 = durum("okul", s, wo, kisi)
    if not pinned and "bayram yok" in d1 and g.random() < 0.85:
        return None
    q1 = d1 + " " + g.choice(["Bu hafta okul hangi günler açık?", "Okul bu hafta hangi günler açık olacak?"])
    a1 = ("Gün gün gideyim. " if legacy else g.choice(["{k} okuluna gün gün bakıyorum. ", "Gün gün gideyim, {k} okulu: ", "{k} için takvim kuralını her güne uyguluyorum. "]).format(k=s["kasaba"])) + " ".join(_okul_iz(ok)) + f" Sonuç: {_okul_kisa(ok)}."
    if legacy:
        a1 = re.sub(r"yağış [0-9]+ mm ≤ [0-9]+, ", "", a1)
    q2 = durum("enerji", s, wn, kisi, ("okul",)) + " " + g.choice(
        ["Bu okul günlerine göre pazar deposunun elektriği hangi günler kesilir?", "Okul yüküyle birlikte depo hangi günler elektriksiz kalır?"])
    a2 = f"Önceki hesaptan {_okul_kisa(ok)}; okul açık gün yük artar. " + " ".join(en["iz"]) + f" Sonuç: {sonuc_enerji(en)}."
    q3 = eko.durum({**se, "kesinti": None}, we, kisi) + " " + g.choice(
        ["Bu kesintilerle alışverişim hangi gün tamamlanır, kaça mal olur?", "Elektriğe göre alışverişim ne zaman biter, kaç lira tutar?"])
    a3 = (f"Önceki hesaptan: {kes} Depoda mal, bir gün önce elektrik kesildiyse yarı bozuk. " + " ".join(ek["iz"])
          + f" Sonuç: {eko.sonuc(ek)}." + ("" if ek.get("tamam", True) else " " + eko.ulasilamaz_cumle(ek)))
    if not sinav:
        # Deneyin günlerini atlamadan yinelenen açıklamaları tek tabloda tut.
        power = ", ".join(f"{r['gun']}: {r['kap']}/{r['yuk']}" for r in en["kayit"])
        a2 = (f"Önceki hesaptan {_okul_kisa(ok)}; okul açık gün yük artar. "
              f"Gün: üretim/yük (kW) {power}. Sonuç: {sonuc_enerji(en)}.")
        sales = ", ".join(f"{r['gun']}: {r['arz']}/{r['al']}" for r in ek["kayit"])
        a3 = (f"Önceki hesaptan: {kes} Ertesi gün arz yarıya iner. Gün: arz/alım (kg) {sales}. "
              f"Sonuç: {eko.sonuc(ek)}." + ("" if ek["tamam"] else " " + eko.ulasilamaz_cumle(ek)))
    turns = [[q1, a1], [q2, a2], [q3, a3]]
    isaret = [[f"Sonuç: {_okul_kisa(ok)}"], [f"Sonuç: {sonuc_enerji(en)}"], [kes, f"Sonuç: {eko.sonuc(ek)}"]]
    yasak = [[], [], []]
    zincir = None
    if hedef is not None:  # karşı olgu turu: etki sona ulaşıyor mu (hedef) — dengeli
        for soz, s3, se3, tur in _zincir_olay(g, s, se, wo, wn, we, legacy):
            z3 = _zincir_kos(wo, wn, we, s3, se3)
            if not z3:
                continue
            ok3, en3, ek3 = z3
            ulasir = eko.sonuc(ek3) != eko.sonuc(ek)
            if ulasir != hedef:
                continue
            dg = [_okul_kisa(ok3) != _okul_kisa(ok), en3["pazar"] != en["pazar"], ulasir]
            # uzun zincir öğrenilsin (93 ilçe öncesi ölçüm: "ulaşıyor"un 58/91'i bayramın pazara kestirmesiydi, "ulaşmıyor"un
            # 45/94'ü hiç değişmeyen olaydı): kestirme ve boş olayın çoğu atlanır, ötekiler aranır
            if dg[2] and not dg[1] and g.random() < 0.75:
                continue
            if not any(dg) and g.random() < 0.6:
                continue
            kes3 = "depo kesintisi " + (_gunler(en3["pazar"]) if en3["pazar"] else "yok")
            halka = [("Okul", "değişiyor, " + _okul_kisa(ok3) if dg[0] else "değişmiyor"),
                     ("Depo kesintisi", "değişiyor, " + kes3 if dg[1] else "değişmiyor"),
                     ("Alışveriş", "değişiyor" if dg[2] else "değişmiyor")]
            if dg[2]:
                son = "Etki alışverişe kadar ulaşıyor."
            elif dg[1]:
                son = "Etki depo kesintisinde kalıyor, alışverişe ulaşmıyor."
            elif dg[0]:
                son = "Etki okulda kalıyor, depo kesintisine ulaşmıyor."
            else:
                son = "Etki hiçbir halkaya ulaşmıyor."
            if dg[1] and not dg[0]:  # okuldan geçmeyen yol: yağış → üretim
                son += (" Okul aynı kaldı; yağış elektrik üretimine doğrudan etki ediyor." if tur == "yagis"
                        else " Okul aynı kaldı; değişiklik zincire elektrik halkasından giriyor.")
            if dg[2] and not dg[1]:  # kesintiden geçmeyen yol: bayram → pazarın talebi
                son += (" Depo kesintisi aynı kaldı; bayram pazarın talebine doğrudan etki ediyor." if tur == "bayram"
                        else " Okul ve depo kesintisi aynı kaldı; değişiklik yalnız son halkaya, kasaya giriyor.")
            yol = []
            if dg[1] and not dg[0]:
                yol.append([["yağış"], ["üretim"]] if tur == "yagis" else [["elektrik", "yük"]])
            if dg[2] and not dg[1]:
                yol.append([["bayram"], ["talep", "taleb"]] if tur == "bayram" else [["kasa", "para", "bütçe"]])
            zincir = {"halka": HALKA3, "durak": max([i for i, x in enumerate(dg, 1) if x], default=0), "yol": yol}
            q4 = g.choice(["Peki {o}, sonuç ne olurdu?", "Bir de şunu düşün: {o}, alışverişim değişir miydi?"]).format(o=soz)
            a4 = ("Zinciri baştan izliyorum. " + " ".join(f"{h}: {d}." for h, d in halka) + " " + son
                  + f" Sonuç: {eko.sonuc(ek3)}." + ("" if ek3.get("tamam", True) else " " + eko.ulasilamaz_cumle(ek3)))
            turns.append([q4, a4])
            isaret.append([f"{h}: {d}." for h, d in halka] + [f"Sonuç: {eko.sonuc(ek3)}"])
            yasak.append([f"{h}: {'değişmiyor' if d.startswith('değişiyor') else 'değişiyor'}" for h, d in halka]
                         + ([f"Sonuç: {eko.sonuc(ek)}"] if ulasir else []))
            break
        else:
            return None
    # bilgi: okul kuralı, sonra elektrik ve pazar kuralları sığdığı kadar; kalan kural ait olduğu turda "Duyuru:"
    kur = [[kural("t", wo["t"])], _kurallar("enerji", wn), eko._kurallar_bag(we)]
    b = f"Dünya: {ad}."
    for i, ks in enumerate(kur):
        kalan = []
        for k in ks:
            if not kalan and len(b + " " + k) <= ROOM:
                b += " " + k
            else:
                kalan.append(k)
        if kalan:
            turns[i][0] = _duyuru_ekle(turns[i][0], kalan)
    for i in range(1, len(turns)):  # selam ve önceki turda söylenen yağış/bayram tekrar edilmez
        t = _selamsiz(kisi, turns[i][0])
        for m in re.finditer(r"(Yağış: [^\n]*?mm\.|Bayram \d+\. gün\.|Bu hafta bayram yok\.)", t):
            if any(m.group(0) in turns[j][0] for j in range(i)):
                t = t.replace(m.group(0), "Yağış yukarıda." if m.group(0).startswith("Yağış") else "")
        turns[i][0] = re.sub(r"\s+", " ", t).strip()
    if journal is not None and hedef is not None:
        journal.update(before=z, after=z3, trigger=tur, change=soz, rules=(wo,wn,we))
    path = [gecis(ok, en, ek)]
    if hedef is not None:
        path.extend([gecis(ok3, en3, ek3), dg])
    return {"yol": path, "dunya": ad, "kural": [wo["t"][0], wn["u"][0], wn["k"][0], *eko.rel(we)],
            "bilgi": b, "turns": turns, "isaret": isaret, "yasak": yasak, "deney": "zincir/" + "/".join(eko.rel(we)),
            "ulasir": (hedef if hedef is not None else None), "zincir": zincir}


def _duyuru_ekle(q: str, kalan: list[str]) -> str:
    """Kalan kuralları soru cümlesinden hemen önce "Duyuru:" olarak ekler"""
    i = max(q.rfind(". "), q.rfind("! "))
    return (q[: i + 1] + " Duyuru: " + " ".join(kalan) + q[i + 1:]) if i >= 0 else "Duyuru: " + " ".join(kalan) + " " + q


def threshold_pair(o, change):
    """Same weather and market, different closure thresholds. Training only."""
    from .r12 import check_book
    limits = o.g.sample([8, 10, 15], 2)
    state = o.g.getstate()
    rows = []
    for limit in limits:
        o.g.setstate(state)
        journal = {}
        k = zincir3_konusma(o, journal=journal, snow=limit)
        if not k:
            return []
        check_book(journal["before"])
        row = _row(k["bilgi"], k["turns"], "deney-zincir3", k["isaret"][-1], k["yasak"][-1], k["deney"])
        if not row:
            return []
        row.update({key: k[key] for key in ("yol", "kural", "dunya")})
        row.update(_k=k, calendar21="contrast" if change else "control")
        rows.append(row)
    a,b = rows
    if a["turns"][0][0] != b["turns"][0][0] or (a["yol"][0][0] != b["yol"][0][0]) != change:
        return []
    return rows


def zincir3_cift(o: Ortam) -> list:
    """İki konuşma: biri karşı olgu turu etkiyi alışverişe ulaştırır, öteki ulaştırmaz (ya da üç turlu düz zincir)"""
    out = []
    for hedef in ((True, False) if o.g.random() < 0.7 else (None,)):
        for _ in range(20):
            k = zincir3_konusma(o, hedef)
            if k:
                break
        else:
            return []
        r = _row(k["bilgi"], k["turns"], "deney-zincir3", k["isaret"][-1], k["yasak"][-1], k["deney"])
        if not r:
            return []
        r.update({key: k[key] for key in ("yol", "kural", "dunya")})
        r["_k"] = k
        out.append(r)
    return out


def zincir3_sinavi(cift: int = 16, seed: int = 7, *, surum=2) -> list[dict]:
    """Üç alan zinciri sınavı: her tur ayrı madde (geçmiş altın); karşı olgu turu sıralı puanlanır. Sınav adları, ayrık
    ekonomi birleşimleri"""
    o = Ortam(None, True, random.Random(f"deney-zincir3-sinavi-{seed}"))
    o.legacy_chain = surum in (1, 2)
    o.pinned_calendar = surum in (1, 2, 3)
    out, i, deneme = [], 0, 0
    while i < cift and deneme < cift * 60:
        deneme += 1
        c = zincir3_cift(o)
        if not c:
            continue
        for ki, r in enumerate(c):
            k = r["_k"]
            for j, (q, a) in enumerate(k["turns"]):
                out.append({"no": f"deney-zincir3-{i}-{ki}-{j}", "alan": "akil", "tur": "deney-zincir3", "bilgi": k["bilgi"],
                            "gecmis": [list(t) for t in k["turns"][:j]], "soru": q, "altin": a, "beklenen": k["isaret"][j],
                            "biri": [], "yasak": [y for y in k["yasak"][j] if y not in k["isaret"][j]], "sirali": j == 3,
                            **({"zincir": k["zincir"]} if j == 3 and surum != 1 else {}),
                            "ajan": "sophia", "bakis": "capa", "cift": f"deney-zincir3-{i}", "deney": k["deney"]})
                if surum == 2:
                    item = out[-1]
                    item["olcum"] = "zincir3-v2-altin"
                    if j == 3:
                        # Motorun karar cümlesi ve varsa doğrudan yol birlikte zorunlu.
                        evidence = "Etki " + a.split(" Etki ", 1)[1].split(" Sonuç:", 1)[0]
                        item["beklenen"] = [*item["beklenen"][:-1], evidence, item["beklenen"][-1]]
                elif surum not in (1,3,4):
                    raise ValueError("Bilinmeyen zincir ölçüsü")
        i += 1
    return out


def zincir3_kapali(yanitla, cift=16, seed=7):
    """Çağırana yalnız görünür geçmişi ilet. Altın geçmişli teşhisle birleştirme."""
    from .sinav_salonu import score
    history, results = {}, []
    for item in zincir3_sinavi(cift, seed):
        key = item["no"].rsplit("-", 1)[0]
        turns = history.setdefault(key, [])
        if len(turns) != len(item["gecmis"]):
            raise ValueError("Mükerrer veya eksik tur")
        answer = yanitla(item["bilgi"], tuple(turns), item["soru"])
        turns.append((item["soru"], answer))
        results.append(dict(no=item["no"], olcum="zincir3-v2-kapali", puan=score(item, answer)))
    return results


URETEN = {
    "enerji": {"deney-enerji-zincir": lambda o: zincir_cift(o, "enerji"), "deney-enerji-eksik": lambda o: eksik_cift(o, "enerji"),
               "deney-enerji-dogrula": lambda o: dogrula_cift(o, "enerji"), "deney-enerji-pazar": enerji_pazar_cift},
    "okul": {"deney-okul-zincir": lambda o: zincir_cift(o, "okul"), "deney-okul-eksik": lambda o: eksik_cift(o, "okul"),
             "deney-okul-dogrula": lambda o: dogrula_cift(o, "okul"), "deney-okul-pazar": okul_pazar_cift,
             "deney-okul-enerji": okul_enerji_cift},
}


def bag_rows(d: dict, n: int = N_CIFT) -> list[dict]:
    """İlçenin tohumundan (ortak akış tüketilmez): iki alanın her dersinden n ikiz"""
    out = []
    for alan, ureten in URETEN.items():
        oa = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-{alan}-arastir"))
        k = 0
        for _ in range(n * 14):  # araştırma: her alanda n ikiz (2026-12-27)
            c = arastir_cift(oa, alan)
            if c:
                ikiz_ekle(out, c, d, "kurgu_deney_bag")
                k += 1
                if k >= n:
                    break
        o = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-{alan}"))
        for fn in ureten.values():
            k = 0
            for _ in range(n * 12):
                c = fn(o)
                if c:
                    ikiz_ekle(out, c, d, "kurgu_deney_bag")
                    k += 1
                    if k >= n:
                        break
    oz = Ortam(d, False, random.Random(f"{d.get('seed', 0)}-deney-zincir3"))
    k = 0
    seen = set()
    nz = N_ZINCIR if n >= N_CIFT else n
    for _ in range(nz * 12):  # üç alan tek zincirde (2026-12-27)
        c = threshold_pair(oz, k == 0) if k < 2 else zincir3_cift(oz)
        if c:
            keys = {(r["deney"], tuple(r["_k"]["isaret"][0]), tuple(r["_k"]["isaret"][1]),
                     r["_k"]["ulasir"]) for r in c}
            if (len(keys) != len(c) and not c[0].get("calendar21")) or keys & seen:
                continue
            seen.update(keys)
            for r in c:
                r.pop("_k", None)
            ikiz_ekle(out, c, d, "kurgu_deney_bag")
            k += 1
            if k >= nz:
                break
    return out


def bag_sinavi(alan: str, cift: int = 24, seed: int = 7) -> list[dict]:
    """Bağımsız sınav: sınav dünya adları, sınav kişileri/kasabaları, YALNIZ ayrık birleşimler (alan başına)"""
    o = Ortam(None, True, random.Random(f"deney-{alan}-sinavi-{seed}"))
    out, i, deneme, turlar = [], 0, 0, list(URETEN[alan])
    while i < cift and deneme < cift * 100:
        deneme += 1
        kind = turlar[i % len(turlar)]
        c = URETEN[alan][kind](o)
        if not c:
            continue
        for j, r in enumerate(c):
            *gecmis, (q, a) = r["turns"]
            out.append({"no": f"deney-{alan}-{i}-{j}", "alan": "akil", "tur": kind, "bilgi": r["bilgi"], "gecmis": gecmis,
                        "soru": q, "altin": a, "beklenen": r["isaret"], "biri": [], "yasak": r["yasakli"], "ajan": "sophia",
                        "bakis": "capa", "cift": f"deney-{alan}-{i}", "deney": r.get("deney")})
        i += 1
    return out


def enerji_sinavi(cift: int = 24, seed: int = 7) -> list[dict]:
    return bag_sinavi("enerji", cift, seed)


def okul_sinavi(cift: int = 24, seed: int = 7) -> list[dict]:
    return bag_sinavi("okul", cift, seed)
