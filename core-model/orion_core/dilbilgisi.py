"""Türkçe dilbilgisi dersleri (2026-11-30, sahibin isteği: "Türkçe öğretmeni; sıfırdan Türkçe").

Kurallı çekim motoru (ünlü uyumu, kaynaştırma, sertleşme) ile doğruluğu kesin ders soruları üretir: hâl ekini
bulma, kökü ekten ayırma, yanlış eki düzeltme, boşluk doldurma. Ölçülen ihtiyaç: komut beyni adı ekinden
ayıramıyordu ("zerrin'den" → "errin", "Üsküdar'ı"), eğitim verisinde bile "Melis'yı" gibi yanlış ekler vardı.

YANLIŞ ÖĞRETMEMEK İÇİN (emin olunmayan dışarıda):
- Ünsüz yumuşaması olan sözcükler (kitap → kitabı, ağaç → ağacı) cins adlarda alınmaz: p/ç/t/k ile biten cins ad yok.
- Ünlü uyumu istisnaları (saat, rol, alkol, hal, kalp, harf...) alınmaz.
- Özel adlar kesme işaretiyle ve yumuşamasız yazılır (Burak'ı, Mehmet'e) — Türkçenin kuralı budur.
Lisans: orion-kendi (kodla üretilir).
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
from pathlib import Path

FRONT = set("eiöü")
BACK = set("aıou")
VOWELS = FRONT | BACK
HARD = set("çfhkpsşt")  # sertleşme: bu seslerden sonra d → t
SOFTENING = set("pçtk")  # cins adda yumuşama riski → dışarıda
EXCEPTIONS = {"saat", "rol", "alkol", "hal", "kalp", "harf", "kabul", "gol", "petrol", "festival", "meal", "sual",
              "hayal", "lal", "seyahat", "dikkat", "zaman", "kemal", "hayat", "inkılap", "kontrol", "ideal", "mineral"}

COMMON = """ev okul araba telefon masa sandalye kapı pencere oda mutfak banyo bahçe şehir köy yol sokak cadde mahalle ülke
dünya deniz göl nehir dağ orman ağaç çiçek yaprak taş kum toprak su süt peynir yumurta tavuk balık sebze meyve elma
armut muz portakal limon domates biber soğan patates pirinç makarna çorba kahvaltı akşam sabah gece gün hafta ay yıl
dakika saniye program plan proje görev toplantı rapor sunum dosya belge not liste kart grafik para fiyat fatura kira
maaş bütçe banka kredi borç ödeme market mağaza ürün kargo adres numara mesaj haber bilgi soru cevap fikir konu
sorun çözüm anne baba kardeş abla çocuk bebek komşu müdür öğretmen öğrenci doktor hemşire mühendis yönetici müşteri
ekip takım şirket ofis aile insan kişi kadın erkek hastane ilaç randevu ateş spor yüzme bisiklet futbol oyun film
dizi müzik şarkı konser tiyatro sinema müze sergi tatil otel uçak tren otobüs metro taksi bavul plaj kamp gezi rota
harita hava yağmur kar rüzgar güneş bulut mevsim yaz kış ders sınav ödev kurs eğitim dil kitaplık defter kalem""".split()

NAMES = ["Ayşe", "Mehmet", "Zeynep", "Burak", "Selin", "Kaan", "Derya", "Emre", "Gizem", "Tolga", "Nesrin", "Oğuz",
         "Ali", "Can", "Ece", "Umut", "Deniz", "Elif", "Mert", "Melis", "Zerrin", "Sedat", "Ceren", "Yusuf", "Murat",
         "Ankara", "İzmir", "Bursa", "Kadıköy", "Üsküdar", "Beşiktaş", "Taksim", "Bodrum", "Trabzon", "Konya"]

CASES = {
    "belirtme": "belirtme hâli (-ı, -i, -u, -ü)",
    "yönelme": "yönelme hâli (-a, -e)",
    "bulunma": "bulunma hâli (-da, -de, -ta, -te)",
    "ayrılma": "ayrılma hâli (-dan, -den, -tan, -ten)",
}
# Boşluk cümlelerinde anlam tutsun diye sözcük türü: yer adları -e/-de/-den, nesne/kişi -i ile
PLACES = {"ev", "okul", "şehir", "köy", "ofis", "hastane", "market", "mağaza", "otel", "banka", "müze", "plaj", "kamp",
          "mahalle", "sokak", "cadde", "bahçe", "oda", "mutfak", "banyo", "sinema", "tiyatro", "deniz", "göl", "orman", "dağ"}
THINGS = {"defter", "kalem", "harita", "bavul", "film", "şarkı", "anne", "baba", "öğretmen", "doktor", "komşu", "kardeş",
          "çiçek", "elma", "araba", "kitaplık", "mesaj", "belge", "dosya", "konser", "dizi", "oyun"}

QUESTION = {"belirtme": "kimi/neyi", "yönelme": "kime/neye", "bulunma": "kimde/nerede", "ayrılma": "kimden/nereden"}
FILL = {
    "yönelme": ["Yarın {X} gideceğim.", "Bu mektubu {X} götür.", "Akşam {X} uğrayacağız."],
    "bulunma": ["Anahtarlar {X} kaldı.", "Toplantı {X} yapılacak.", "Bütün gün {X} bekledim."],
    "ayrılma": ["Az önce {X} döndüm.", "Bu haberi {X} duydum.", "Paket {X} geldi."],
    "belirtme": ["Dün {X} gördüm.", "Lütfen {X} unutma.", "Herkes {X} çok sevdi."],
}


def last_vowel(w: str) -> str | None:
    for ch in reversed(w.lower()):
        if ch in VOWELS:
            return ch
    return None


def ok_word(w: str, proper: bool) -> bool:
    lw = w.lower()
    if lw in EXCEPTIONS or not last_vowel(lw):
        return False
    return proper or lw[-1] not in SOFTENING


def inflect(w: str, case: str, proper: bool = False) -> str:
    """Kurallı hâl eki. Özel adda kesme işareti; cins adda yumuşamalı sözcükler ok_word ile zaten dışarıda."""
    lw = w.lower()
    v = last_vowel(lw)
    front = v in FRONT
    ends_vowel = lw[-1] in VOWELS
    four = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}[v]
    if case == "belirtme":
        suf = ("y" if ends_vowel else "") + four
    elif case == "yönelme":
        suf = ("y" if ends_vowel else "") + ("e" if front else "a")
    elif case == "bulunma":
        suf = ("t" if lw[-1] in HARD else "d") + ("e" if front else "a")
    elif case == "ayrılma":
        suf = ("t" if lw[-1] in HARD else "d") + ("en" if front else "an")
    else:
        raise ValueError(case)
    return f"{w}'{suf}" if proper else w + suf


def wrong_harmony(form: str, w: str, proper: bool) -> str | None:
    """Ünlü uyumunu bozan tipik yanlış ("Melis'yı", "evden" → "evdan"); değişmiyorsa None."""
    suf = form[len(w) + (1 if proper else 0):]
    swap = str.maketrans({"e": "a", "a": "e", "i": "ı", "ı": "i", "ü": "u", "u": "ü"})
    bad = suf.translate(swap)
    if bad == suf:
        return None
    return f"{w}'{bad}" if proper else w + bad


def _explain(w: str, case: str, form: str, proper: bool) -> str:
    lw = w.lower()
    v = last_vowel(lw)
    parts = [f"Son ünlü «{v}» {'ince' if v in FRONT else 'kalın'} olduğu için ekin ünlüsü de {'ince' if v in FRONT else 'kalın'} olur."]
    if case in ("belirtme", "yönelme") and lw[-1] in VOWELS:
        parts.append("Sözcük ünlüyle bittiği için araya kaynaştırma harfi «y» girer.")
    if case in ("bulunma", "ayrılma") and lw[-1] in HARD:
        parts.append(f"Sözcük sert ünsüzle («{lw[-1]}») bittiği için ekin «d»si «t» olur.")
    if proper:
        parts.append("Özel ada gelen ek kesme işaretiyle ayrılır.")
    return " ".join(parts)


def rows(rng: random.Random, n: int = 4000) -> list[dict]:
    out: list[dict] = []
    words = [(w, False) for w in COMMON if ok_word(w, False)] + [(w, True) for w in NAMES if ok_word(w, True)]
    for _ in range(n):
        w, proper = rng.choice(words)
        case = rng.choice(list(CASES))
        form = inflect(w, case, proper)
        r = rng.random()
        if r < 0.3:
            q = f"«{w}» sözcüğünün {CASES[case].split(' (')[0]} nasıl yazılır?"
            a = f"«{form}». {_explain(w, case, form, proper)}"
            kind = "dil-cekim"
        elif r < 0.55:
            q = f"«{form}» sözcüğünün kökü ve eki ne?"
            suf = form[len(w) + (1 if proper else 0):]
            ek = (f"«-{suf[1:]}» (araya kaynaştırma harfi «y» girmiş)" if suf.startswith("y") and w.lower()[-1] in VOWELS
                  else f"«-{suf}»")
            a = f"Kökü «{w}», eki {ek}: {CASES[case].split(' (')[0]}. «{QUESTION[case]}?» sorusuna cevap verir."
            kind = "dil-ayirma"
        elif r < 0.8:
            bad = wrong_harmony(form, w, proper)
            if bad and rng.random() < 0.65:
                q = f"Şu yazım doğru mu: «{bad}»?"
                a = f"Hayır, doğrusu «{form}». {_explain(w, case, form, proper)}"
            else:
                q = f"Şu yazım doğru mu: «{form}»?"
                a = f"Evet, doğru. {_explain(w, case, form, proper)}"
            kind = "dil-duzeltme"
        else:
            pool = [x for x in words if (x[0] in PLACES or x[1]) ] if case != "belirtme" else [x for x in words if x[0] in THINGS or x[1]]
            w, proper = rng.choice(pool)
            form = inflect(w, case, proper)
            sent = rng.choice(FILL[case])
            q = f"Boşluğu «{w}» sözcüğüyle doldur, gerekli eki ekle: {sent.replace('{X}', '___')}"
            a = f"{sent.replace('{X}', form)} Burada {CASES[case].split(' (')[0]} gerekir («{QUESTION[case]}?»)."
            kind = "dil-bosluk"
        out.append({"q": q, "a": a, "source": "kurgu-dilbilgisi", "kind": kind, "license": "orion-kendi",
                    "training_allowed": True})
    # Tekrarları at (aynı soru-cevap)
    seen, uniq = set(), []
    for r in out:
        k = (r["q"], r["a"])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    return uniq


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Türkçe dilbilgisi dersleri")
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--stats")
    a = ap.parse_args(argv)
    rs = rows(random.Random(a.seed), a.n)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        for r in rs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    st = {"toplam": len(rs), "turler": dict(Counter(r["kind"] for r in rs))}
    print(json.dumps(st, ensure_ascii=False))
    if a.stats:
        Path(a.stats).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
