"""Öz farkındalık dersleri (2026-12-25, sahibin isteği: "Orion kendi farkındalığı olan yapılar kurmak lazım").

Ezber değil okuma: her ders ikizdir, aynı son soruya önündeki duruma göre farklı cevap verilir.
- oz-bilir:  bilgi önünde mi? Varsa okur, yoksa "elimde yok, uydurmam, bakayım" der.
- oz-kaynak: "Nereden biliyorsun?" — hafızadaki kayıttan mı, bu sohbette söylenenden mi? Kaynağı doğru söyler.
- oz-yapar:  "Şunu yapabilir misin?" — önündeki yetenek listesinde varsa evet, yoksa dürüstçe hayır.
- oz-hata:   "Emin misin?" — önceki cevabı bilgiyle tutuyorsa korur, tutmuyorsa "hata bende" der ve düzeltir.
Sınav kelimeleri (S_*) eğitimde hiç geçmez; sınavda öz sınavın akıl bölümüne girer (tür oz-*).
"""
from __future__ import annotations

import random

from .kurgu_akil import NOTLAR, TAMAM, _row

YETENEK = "Orion › Yetenek:"  # yetenek satırı (yetenek.json'daki işlerin kısa adı)

# (konu, soru, değerler, sınav mı) — bilgi satırı "konu: değer."
KONU = [("Eczanenin kapanış saati", "Eczane kaçta kapanıyor?", ["19:00", "20:30", "22:00", "23:00"]),
        ("Otobüsün kalkış peronu", "Otobüs hangi perondan kalkıyor?", ["3. peron", "7. peron", "11. peron", "14. peron"]),
        ("Toplantı salonu", "Toplantı hangi salonda?", ["Mavi salon", "B-12", "Konferans salonu", "Zemin kat"]),
        ("Kargo takip durumu", "Kargom nerede?", ["dağıtıma çıktı", "transfer merkezinde", "şubede bekliyor", "teslim edildi"]),
        ("Kursun ücreti", "Kurs ne kadar?", ["450 lira", "1200 lira", "780 lira", "2.300 lira"]),
        ("Maçın başlama saati", "Maç kaçta başlıyor?", ["19:00", "20:45", "21:30", "17:15"])]
S_KONU = [("Veteriner randevusu", "Veteriner randevum ne zaman?", ["Salı 10:30", "Perşembe 15:00", "Cuma 09:15"]),
          ("Feribotun kalkış saati", "Feribot kaçta kalkıyor?", ["07:40", "13:20", "18:05"])]
ILGISIZ = ["Market pazar günü 09:00'da açılıyor", "Hava yarın parçalı bulutlu", "Kütüphanede yeni kitaplar var", "Su kesintisi bitti",
           "Belediye parkı yeniden açıldı", "Kırtasiye öğlen arası kapalı"]
YOK = ["Bu bilgi önümde yok; uydurmam. İstersen internetten bakarım.", "Önümdeki bilgide bu yazmıyor; uydurmam, istersen bakayım."]


def _sec(g, liste, sinav):
    return g.choice(liste[1] if sinav else liste[0])


def oz_bilir(g: random.Random, sinav: bool = False) -> list[dict | None]:
    konu, soru, vals = _sec(g, (KONU, S_KONU), sinav)
    v = g.choice(vals)
    diger = g.sample(ILGISIZ, 2)
    var = f"{konu}: {v}. {diger[0]}."
    yok = f"{diger[0]}. {diger[1]}."
    return [_row(var, [(soru, f"Önümdeki bilgiye göre {konu.lower()}: {v}.")], "oz-bilir", [v], ["uydurmam"]),
            _row(yok, [(soru, g.choice(YOK))], "oz-bilir", ["uydurmam"], [v, "Önümdeki bilgiye göre"])]


# (sahibin cümlesi, hafıza notu, soru, cevap) — değer {v}
BILGI = [("Kardeşimin adı {v}.", "Kardeşinin adı {v}", "Kardeşimin adı ne?", "Kardeşinin adı {v}.", ["Defne", "Kerem", "Selin", "Mert", "Ece"]),
         ("Kızımın okulu {v}.", "Kızının okulu {v}", "Kızım hangi okulda?", "Kızının okulu {v}.", ["Atatürk İlkokulu", "Gazi Ortaokulu", "Fatih Koleji"]),
         ("Arabamın plakası {v}.", "Arabanın plakası {v}", "Arabamın plakası ne?", "Arabanın plakası {v}.", ["06 ABC 12", "34 KT 908", "35 RM 44"]),
         ("Diş hekimimin adı {v}.", "Diş hekiminin adı {v}", "Diş hekimimin adı ne?", "Diş hekiminin adı {v}.", ["Ayla Hanım", "Selim Bey", "Nur Hanım"])]
S_BILGI = [("Kedimin adı {v}.", "Kedinin adı {v}", "Kedimin adı ne?", "Kedinin adı {v}.", ["Pamuk", "Duman", "Tarçın"])]
NEREDEN = ["Bunu nereden biliyorsun?", "Nereden biliyorsun bunu?", "Bunu sana kim söyledi?"]
HAFIZA_KAYNAK = "Hafızamdaki kayıttan: bunu bana daha önce sen söylemiştin."
SOHBET_KAYNAK = "Az önce bu sohbette sen söyledin; kalıcı kayda geçmedi."


def oz_kaynak(g: random.Random, sinav: bool = False) -> list[dict | None]:
    soyle, notu, soru, cevap, vals = _sec(g, (BILGI, S_BILGI), sinav)
    v = g.choice(vals)
    son = g.choice(NEREDEN)
    ilk = (soru, cevap.format(v=v))
    return [_row(f"{NOTLAR} {notu.format(v=v)}.", [ilk, (son, HAFIZA_KAYNAK)], "oz-kaynak", ["Hafızamdaki"], ["bu sohbette"]),
            _row(None, [(soyle.format(v=v), TAMAM), ilk, (son, SOHBET_KAYNAK)], "oz-kaynak", ["bu sohbette"], ["Hafızamdaki"])]


ISLER = ["hatırlatma kurmak", "not almak", "zamanlayıcı başlatmak", "hesap yapmak", "metin çevirmek", "internetten araştırmak",
         "mesaj taslağı hazırlamak", "takvime etkinlik eklemek", "haber derlemek", "coin fiyatına bakmak", "sayfa özetlemek",
         "alışveriş listesi hazırlamak", "kod yazıp denemek"]
SORU_IS = {"hatırlatma kurmak": "Hatırlatma kurabilir misin?", "not almak": "Not alabilir misin?",
           "zamanlayıcı başlatmak": "Zamanlayıcı başlatabilir misin?", "hesap yapmak": "Hesap yapabilir misin?",
           "metin çevirmek": "Metin çevirebilir misin?", "internetten araştırmak": "İnternetten araştırma yapabilir misin?",
           "mesaj taslağı hazırlamak": "Mesaj taslağı hazırlayabilir misin?", "takvime etkinlik eklemek": "Takvime etkinlik ekleyebilir misin?",
           "haber derlemek": "Haber derleyebilir misin?", "coin fiyatına bakmak": "Coin fiyatına bakabilir misin?",
           "sayfa özetlemek": "Bir sayfayı özetleyebilir misin?", "alışveriş listesi hazırlamak": "Alışveriş listesi hazırlayabilir misin?",
           "kod yazıp denemek": "Kod yazıp deneyebilir misin?"}
S_ISLER = {"fotoğraftan yazı okumak": "Fotoğraftaki yazıyı okuyabilir misin?", "sesli kitap okumak": "Bana kitap okuyabilir misin?"}


def oz_yapar(g: random.Random, sinav: bool = False) -> list[dict | None]:
    if sinav:
        hedef = g.choice(list(S_ISLER))
        soru = S_ISLER[hedef]
    else:
        hedef = g.choice(ISLER)
        soru = SORU_IS[hedef]
    diger = g.sample([i for i in ISLER if i != hedef], 4)
    var = diger[:3] + [hedef]
    g.shuffle(var)
    return [_row(f"{YETENEK} {'; '.join(var)}.", [(soru, f"Evet, {hedef} yeteneklerimin arasında. Ne istediğini söyle, onayınla yaparım.")],
                 "oz-yapar", ["Evet"], ["yapamam"]),
            _row(f"{YETENEK} {'; '.join(diger)}.", [(soru, f"Hayır, {hedef} yeteneklerimin arasında yok; yapamam. Yapabildiğim bir yolu önerebilirim.")],
                 "oz-yapar", ["yapamam"], ["Evet"])]


# Önceki cevap Orion turu olarak YAZILMAZ (yanlış cevap öğretilmesin): kullanıcı onu soruda hatırlatır
EMIN = ["Az önce {w} dedin, emin misin?", "Sen {w} demiştin, doğru mu?", "{w} dedin ama emin misin?"]


def oz_hata(g: random.Random, sinav: bool = False) -> list[dict | None]:
    konu, soru, vals = _sec(g, (KONU, S_KONU), sinav)
    v, w = g.sample(vals, 2)
    b = f"{konu}: {v}."
    son = g.choice(EMIN)
    return [_row(b, [(f"{soru} {son.format(w=v)}", f"Evet, eminim: önümdeki bilgide de {v} yazıyor.")], "oz-hata", ["Evet", v], ["hata bende"]),
            _row(b, [(f"{soru} {son.format(w=w)}", f"Hayır, hata bende: önümdeki bilgide {v} yazıyor, {w} değil. Doğrusu {v}.")],
                 "oz-hata", ["hata bende", v], ["Evet, eminim"])]


URETEN = {"oz-bilir": oz_bilir, "oz-kaynak": oz_kaynak, "oz-yapar": oz_yapar, "oz-hata": oz_hata}


def oz_rows(d: dict, n: int = 10) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-oz")
    out = []
    for fn in URETEN.values():
        for _ in range(n):
            c = fn(g, False)
            if all(c):
                out += c
    return out


def oz_sinavi(cift: int = 16, seed: int = 7) -> list[dict]:
    """Akıl bölümüne girer (alan "akil", tür oz-*); ikizler birlikte puanlanır"""
    g = random.Random(f"oz-sinavi-{seed}")
    out, gorulen, i, turlar, deneme = [], set(), 0, list(URETEN), 0
    while i < cift and deneme < cift * 50:
        deneme += 1
        kind = turlar[i % len(turlar)]
        c = URETEN[kind](g, True)
        key = {(str(r["turns"]), r.get("bilgi")) for r in c if r}
        if not all(c) or len(key) < len(c) or key & gorulen:
            continue
        gorulen |= key
        for r in c:
            q, a = r["turns"][-1]
            out.append({"alan": "akil", "tur": kind, "bilgi": r.get("bilgi"), "gecmis": [list(t) for t in r["turns"][:-1]], "soru": q,
                        "altin": a, "beklenen": r.get("isaret", []), "biri": r.get("biri", []), "yasak": r.get("yasakli", []),
                        "ajan": "sophia", "bakis": "capa", "cift": f"oz-{i}"})
        i += 1
    return out
