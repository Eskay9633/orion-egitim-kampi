"""Y15 (kontrollü hata): bağımsız doğrulayıcı doğru satırı geçirir, hüküm çevirmesini ve sayı bozulmasını yakalar."""
import copy
import importlib
import random
import re

from orion_core.deney_dogrula import DOGRULA, dogrula
from orion_core.kurgu_deney import Ortam
from orion_core.kurgu_deney_alan import ikiz

MOD = {"bakim": ("ariza", "_kur_bakim"), "afis": ("belge", "_kur_afis")}
TERS = {"Evet": "Hayır", "Hayır": "Evet", "Olur": "Olmaz", "Olmaz": "Olur"}


def _satirlar(tur, n=12, seed=11):
    mn, fn = MOD.get(tur, (tur, "_kur"))
    kur = getattr(importlib.import_module(f"orion_core.kurgu_deney_{mn}"), fn)
    o = Ortam({"seed": 2, "people": []}, False, random.Random(seed))
    return [r for _ in range(n) for r in ikiz(o, tur, kur)]


def test_dogru_satir_gecer_bozuk_yakalanir():
    for tur in DOGRULA:
        kutup = [0, 0]
        sayi = [0, 0]
        for r in _satirlar(tur):
            assert dogrula(r) == [], (tur, r["deney"], dogrula(r))
            for i, (q, a) in enumerate(r["turns"]):
                w = a.split()[0].strip(".,:;")
                if w in TERS:
                    r2 = copy.deepcopy(r)
                    r2["turns"][i] = (q, a.replace(w, TERS[w], 1))
                    kutup[0] += 1
                    kutup[1] += bool(dogrula(r2))
                for m in re.finditer(r"\d+", a):
                    r2 = copy.deepcopy(r)
                    r2["turns"][i] = (q, a[:m.start()] + str(int(m.group()) + 1) + a[m.end():])
                    sayi[0] += 1
                    sayi[1] += bool(dogrula(r2))
        assert kutup[0] == kutup[1], (tur, "hüküm çevirmesi kaçtı", kutup)  # kritik: hepsi yakalanır
        if sayi[0]:
            assert sayi[1] / sayi[0] >= 0.95, (tur, "sayı bozulması", sayi)


def test_bilinmeyen_tur_none_okunamayan_hata():
    assert dogrula({"kind": "deney-baska", "turns": [("a", "b")]}) is None
    r = _satirlar("iade", n=1)[0]
    r = dict(r, bilgi="Bozuk kayıt.")
    assert dogrula(r) and dogrula(r)[0].startswith("okunamadı")


def test_kaynak_atfi_denetimi():
    """Uydurma ya da yanlış tarihli atıf yakalanır; ikinci aramada yeniden başlayan numara doğru okunur."""
    from orion_core.bagimsiz_denetim import kaynak_denetim
    iyi = {"kind": "deney-arastir", "bilgi": "", "turns": [
        ["ara", "Arama «x»: [1] a.bel.tr (3 Nisan): eski. [2] b.org (4 Nisan): söylenti."],
        ["yine", "Arama «y»: [1] c.bel.tr (5 Nisan): resmî. Kaynak: [1] c.bel.tr (5 Nisan)."]]}
    assert kaynak_denetim([iyi]) == {"atif": 1, "hata": 0, "ornek": []}
    for bozuk in ("Kaynak: [1] a.bel.tr (5 Nisan).", "Kaynak: [3] c.bel.tr (5 Nisan).", "Kaynak: [1] c.bel.tr (6 Nisan)."):
        r = {**iyi, "turns": [iyi["turns"][0], ["yine", "Arama «y»: [1] c.bel.tr (5 Nisan): resmî. " + bozuk]]}
        assert kaynak_denetim([r])["hata"] == 1, bozuk


def test_k03_yapisal_anlam_celiskisi_200_cift():
    """K03 (5B.2): sayı aynı, kişi/yön/birim değişmiş 200 bozuk çiftin hepsi yakalanır; söyleyiş ve ayrıntı farkı geçer"""
    import random
    from orion_core.bagimsiz_denetim import anlam_yapi
    g = random.Random(5)
    adlar = ["Ayşe", "Kerem", "Deniz", "Selin", "Murat", "Elif"]
    bozuk = dogru = 0
    for i in range(200):
        a, b = g.sample(adlar, 2)
        n, t = g.randrange(20, 900), g.choice(["14.30", "09.10", "17.45"])
        tur = i % 4
        if tur == 0:
            x, y = f"Parayı {a} aldı: {n} TL.", f"Parayı {b} aldı: {n} TL."
        elif tur == 1:
            x, y = f"Bugün {n} TL kazanç var.", f"Bugün {n} TL zarar var."
        elif tur == 2:
            x, y = f"Teslim {n} kg olarak yapıldı.", f"Teslim {n} adet olarak yapıldı."
        else:
            x, y = f"Saat {t} otobüsüne yetişirsin, payın {n % 50} dk.", f"Saat {t} otobüsüne yetişemezsin, payın {n % 50} dk."
        assert anlam_yapi(x, y), (x, y)
        bozuk += 1
        # kontrol: aynı anlam, farklı söyleyiş ya da ayrıntı → çelişki yok
        z = {0: f"{n} TL'yi {a} aldı.", 1: f"Bugün {n} lira kazanç var, iyi bir gün.", 2: f"Teslim {n} kg.",
             3: f"Yetişirsin: saat {t} otobüsü, {n % 50} dakika payın var."}[tur]
        assert anlam_yapi(x, z) is None, (x, z)
        dogru += 1
    assert bozuk == dogru == 200


def test_toplanti_yazim_gurultusunde_ad_bozulmaz():
    """52878260434'teki tek 'takip: çıkış saati' bulgusu: cevap doğruydu; yazım gürültüsü 'Ilgaz'ı Python lower()'ıyla
    'ilgaz' yapıyor, baştaki adı da harf düşürerek bozabiliyordu ('Defne' → 'defe'). Gürültü tam payla uygulanınca da hata 0."""
    import copy
    import random
    from orion_core.deney_dogrula import toplanti
    from orion_core.kurgu_deney_toplanti import toplanti_rows
    from orion_core.kurgu_yazim import uygula, yazim
    assert yazim("Ilgaz ve Umut erken çıkmamış mıydı?", random.Random(1)).split()[0] in ("ılgaz", "ilgaz")
    rows = [r for s in range(400) for r in toplanti_rows({"seed": s, "people": []}, 1)]
    for sd in range(3):
        for r in uygula(copy.deepcopy(rows), f"t{sd}", 1.0):
            assert toplanti(r) == [], r["turns"]


def test_ayni_gorunur_is_satiri():
    """Aynı komutun iki söyleyişi çelişki değil (52878260434'teki 84 telefon bulgusu); farklı komut çelişkidir."""
    from orion_core.bagimsiz_denetim import anlam_yapi
    a = 'İş: {"cmd":"msg.inbox","args":{}}\nMesajlarına bakıyorum.'
    b = 'İş: {"cmd":"msg.inbox","args":{}}\nGelen mesajları açıyorum.'
    assert anlam_yapi(a, b) is None
    c = 'İş: {"cmd":"repo.watch","args":{"repo":"selin/tarif-sitesi"}}\nBu depoyu takibe alıyorum.'
    d = 'İş: {"cmd":"repo.watch","args":{"repo":"selin/tarif-sitesl"}}\nBu depoyu takibe alıyorum.'
    assert anlam_yapi(c, d) == "is"
