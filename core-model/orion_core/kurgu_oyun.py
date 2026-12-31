"""Kasabanın oyunları (2026-12-05; sahibin isteği: "kelime yarışması ya da yap-boz oyunları da eklesek faydalı olur mu").

Kaynak: ilçe kaydının `yasam` listesindeki `oyun` kayıtları (simulasyon yasam.ts): gazetenin bulmaca köşesi ve
kahvehanede oyun gecesi. Kayıt yalnız tür, tohum ve oyuncuları taşır; bulmaca burada tohumdan kurulur ve KODLA
denetlenir (tek çözüm, kural). Aileler:

  oyun-anagram   karışık harflerden kelime; yanlış tahminde hangi harfin fazla/eksik olduğu söylenir
  oyun-harf      harf sayısı, harfleri tek tek, sesli harfler (kelimenin iç yapısı)
  oyun-zincir    kelime zinciri: son harfle başlayan kelime; kurala uymayan söz nazikçe düzeltilir
  oyun-mantik    3–4 kişi, meslek/ev rengi; ipuçlarından eleme ile adım adım tek çözüm
  oyun-sira      yarış sırası: "X, Y'den önce geldi" ipuçları zincirlenir
  oyun-kategori  verilen harfle başlayan meyve/hayvan/eşya

Kelime listesi burada (gündelik Türkçe; lisans orion-kendi). Oyun türleri geneldir (belirli bir yarışmanın kopyası
değil). Hepsi KURGU.
"""
from __future__ import annotations

import itertools
import random

from .kurgu_asistan import _row
from .kurgu_yasam import date_of

WORDS = {
    "meyve": ["elma", "armut", "kiraz", "üzüm", "karpuz", "kavun", "muz", "portakal", "mandalina", "çilek", "erik", "ayva",
              "incir", "nar", "şeftali", "kayısı", "limon", "vişne", "dut", "hurma"],
    "sebze": ["domates", "patates", "biber", "soğan", "havuç", "ıspanak", "pırasa", "salatalık", "kabak", "patlıcan",
              "fasulye", "bezelye", "lahana", "marul", "turp", "enginar", "brokoli"],
    "hayvan": ["kedi", "köpek", "inek", "koyun", "keçi", "tavuk", "horoz", "ördek", "kaz", "eşek", "tavşan", "kurt", "tilki",
               "ayı", "geyik", "balık", "kartal", "serçe", "leylek", "kirpi", "sincap", "aslan", "zürafa", "yunus", "baykuş"],
    "eşya": ["masa", "sandalye", "kapı", "pencere", "kalem", "defter", "kitap", "çanta", "saat", "ayna", "yastık", "battaniye",
             "tencere", "tabak", "kaşık", "çatal", "bıçak", "bardak", "şemsiye", "anahtar", "lamba", "halı", "terlik", "makas"],
    "meslek": ["doktor", "öğretmen", "fırıncı", "berber", "terzi", "çiftçi", "aşçı", "şoför", "postacı", "hemşire", "avukat",
               "mimar", "marangoz", "kasap", "balıkçı", "eczacı", "itfaiyeci", "garson"],
    "doğa": ["dağ", "deniz", "nehir", "göl", "orman", "tarla", "bulut", "yağmur", "kar", "rüzgar", "güneş", "yıldız", "toprak",
             "taş", "ağaç", "çiçek", "yaprak", "çimen", "vadi", "kaya"],
}
VOWELS = set("aeıioöuü")
HOUSES = ["mavi", "sarı", "yeşil", "kırmızı"]


def up(s: str) -> str:
    return s.replace("i", "İ").replace("ı", "I").upper()


def _first(name: str) -> str:
    return name.split()[0]


def _abl(name: str) -> str:
    """Ayrılma eki: Ayşe'den, Kerem'den, Murat'tan, Ali'den"""
    last_v = next((c for c in reversed(name.lower()) if c in VOWELS), "e")
    e = "e" if last_v in "eiöü" else "a"
    d = "t" if name[-1].lower() in "fstkçşhp" else "d"
    return f"{name}'{d}{e}n"


def _gen(name: str) -> str:
    """İlgi eki: Ayşe'nin, Murat'ın, Kerem'in, Ufuk'un, Gül'ün"""
    last_v = next((c for c in reversed(name.lower()) if c in VOWELS), "e")
    i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[last_v]
    return f"{name}'{'n' if name[-1].lower() in VOWELS else ''}{i}n"


def _cat_of(w: str) -> str:
    return next(c for c, ws in WORDS.items() if w in ws)


ALL = sorted({w for ws in WORDS.values() for w in ws})


# ------------------------------------------------------------------ kelime oyunları

def anagram(rng: random.Random) -> tuple[str, list[tuple[str, str]]] | None:
    w = rng.choice([x for x in ALL if 4 <= len(x) <= 8])
    if [x for x in ALL if sorted(x) == sorted(w) and x != w]:
        return None  # tek cevap olmalı
    letters = list(w)
    for _ in range(10):
        rng.shuffle(letters)
        if "".join(letters) != w:
            break
    mixed, cat = up("".join(letters)), _cat_of(w)
    q = f"Bulmaca köşesinde karışık harfler var: {mixed}. İpucu: bir {cat}. Kelime ne?"
    turns = []
    wrong = [x for x in WORDS[cat] if len(x) == len(w) and x != w]
    if wrong and rng.random() < 0.5:
        g = rng.choice(wrong)
        extra = sorted(set(g) - set(w)) or sorted(c for c in set(g) if g.count(c) > w.count(c))
        sesli = [up(c) for c in w if c in "aeıioöuü"]
        turns.append((q, f"Birlikte bakalım: {len(w)} harf var; sesliler {', '.join(sesli) or 'yok'}. Sessizleri bunların "
                         "arasına yerleştirip dene. Aklına gelen bir kelime var mı?"))
        turns.append((f"{g} mi?", f"Olmadı: {g} kelimesinde {', '.join(up(c) for c in extra)} harfi var ama karışık "
                                  f"harflerde yok. Harf sayısı {len(w)}, bir daha dene."))
        turns.append((f"{w} mi?", f"Evet, doğru: {up(w)}. Harfler aynı: {'-'.join(up(c) for c in sorted(w))}."))
    else:
        turns.append((q, f"Cevap {up(w)}. Karışık harfleri sıraya dizince {'-'.join(up(c) for c in w)} çıkıyor; bu da bir {cat}."))
    return "Kasaba gazetesi, bulmaca köşesi.", turns


def harf(rng: random.Random) -> tuple[str, list[tuple[str, str]]]:
    w = rng.choice(ALL)
    vs = [c for c in w if c in VOWELS]
    spell = f": {'-'.join(c for c in w)}" if len(w) <= 6 else ""
    a = (f"Harfleri tek tek saydığımızda {w} kelimesinde {len(w)} harf olduğu görülüyor{spell}. Bunların {len(vs)} tanesi "
         f"ünlü yani sesli harf ({', '.join(sorted(set(vs)))}), geri kalan {len(w) - len(vs)} tanesi ünsüz yani sessiz harf.")
    if rng.random() < 0.5:
        # 2026-12-26 (paket ölçümü: Bilgi yalnız süstü, model "Bilgi'yi okumasam da olur" öğreniyordu): kelime Bilgi'de
        q = rng.choice(["Bu turun kelimesinde kaç harf var, kaçı sesli?", "Tahtadaki kelime kaç harfli, kaç sesli harf var?",
                        "Bu turun kelimesini sayar mısın: kaç harf, kaçı sesli?"])
        return f"Kahvehanede kelime oyunu gecesi. Bu turun kelimesi tahtada: {w}.", [(q, "Tahtadaki kelime " + w + ". " + a)]
    q = rng.choice([f"{w} kelimesinde kaç harf var, kaçı sesli?", f"{w} kaç harfli, içinde kaç sesli harf var?"])
    return "Kahvehanede kelime oyunu gecesi.", [(q, a)]


def zincir(rng: random.Random) -> tuple[str, list[tuple[str, str]]] | None:
    pool = [w for w in ALL if not w.endswith("ğ")]
    w1 = rng.choice(pool)
    used = {w1}

    def nxt(w: str) -> str | None:
        c = [x for x in ALL if x[0] == w[-1] and x not in used]
        return rng.choice(c) if c else None
    w2 = nxt(w1)
    if not w2:
        return None
    used.add(w2)
    turns = [(f"Kelime zinciri oynayalım mı? Ben başlıyorum: {w1}.",
              f"Olur! {w1} {up(w1[-1])} harfiyle bitiyor; benim kelimem {w2}. Sıra sende: {up(w2[-1])} ile başlayan bir kelime.")]
    if w2.endswith("ğ"):
        turns[0] = (turns[0][0], f"Olur! Benim kelimem {w2}. Ama dikkat: Türkçede Ğ ile başlayan kelime yok, zincir burada biter; "
                                 "bu el benim!")
        return "Kahvehanede kelime oyunu gecesi.", turns
    if rng.random() < 0.4:
        bad = rng.choice([x for x in ALL if x[0] != w2[-1] and x not in used])
        turns.append((f"{bad}!", f"Kural: kelime {up(w2[-1])} harfiyle başlamalı, {bad} ise {up(bad[0])} ile başlıyor. "
                                 "Başka bir tane dener misin?"))
    w3 = nxt(w2)
    if not w3:
        return None
    used.add(w3)
    w4 = nxt(w3)
    end = (f"Güzel, {w3} kurala uyuyor. Benim kelimem {w4}; sıra yine sende, {up(w4[-1])} ile." if w4 else
           f"Güzel, {w3} kurala uyuyor. {up(w3[-1])} ile başlayan aklıma kullanılmamış kelime gelmiyor; bu el senin!")
    turns.append((f"{w3}.", end))
    return "Kahvehanede kelime oyunu gecesi.", turns


def kategori(rng: random.Random) -> tuple[str, list[tuple[str, str]]] | None:
    cats = ["meyve", "hayvan", "eşya"]
    letters = [c for c in "abcçdefghıijklmnoöprsştuüvyz" if all(any(w[0] == c for w in WORDS[k]) for k in cats)]
    if not letters:
        return None
    h = rng.choice(letters)
    picks = [rng.choice([w for w in WORDS[k] if w[0] == h]) for k in cats]
    q = f"Oyun gecesi: {up(h)} harfiyle başlayan bir meyve, bir hayvan ve bir eşya söyler misin?"
    a = f"Meyve: {picks[0]}, hayvan: {picks[1]}, eşya: {picks[2]}. Üçü de {up(h)} ile başlıyor."
    return "Kahvehanede kelime oyunu gecesi.", [(q, a)]


# ------------------------------------------------------------------ mantık bulmacaları

def mantik(rng: random.Random, players: list[str]) -> tuple[str, list[tuple[str, str]]] | None:
    names = list(dict.fromkeys(_first(p) for p in players))[:rng.choice([3, 3, 4])]
    if len(names) < 3:
        return None
    n = len(names)
    kind = rng.choice(["meslek", "ev"])
    vals = rng.sample(WORDS["meslek"] if kind == "meslek" else HOUSES[:max(n, 3)] if n <= 4 else HOUSES, n)
    sol = dict(zip(names, rng.sample(vals, n)))

    def is_(p, v):
        return f"{p} {v}." if kind == "meslek" else f"{p} {v} evde oturuyor."

    def not_(p, v):
        return f"{p} {v} değil." if kind == "meslek" else f"{p} {v} evde oturmuyor."
    facts = [("eq", p, sol[p]) for p in names] + [("ne", p, v) for p in names for v in vals if v != sol[p]]
    rng.shuffle(facts)
    # İpucu seç: en az bir eşitlik, gerisi değil-ipucu; yalnız eleme ile çözülene dek ekle
    clues = [next(f for f in facts if f[0] == "eq")]
    for f in facts:
        if _solve(names, vals, clues)[0]:
            break
        if f not in clues and f[0] == "ne":
            clues.append(f)
    ok, steps = _solve(names, vals, clues)
    if not ok or len(clues) > 6 or all(c[0] == "eq" for c in clues):
        return None
    rng.shuffle(clues)
    text = " ".join(f"{i + 1}) " + (is_(p, v) if t == "eq" else not_(p, v)) for i, (t, p, v) in enumerate(clues))
    what = "kimin hangi meslekte olduğunu" if kind == "meslek" else "kimin hangi renk evde oturduğunu"
    q = f"Bulmaca: {', '.join(names)}. {text} Buna göre {what} bulur musun?"
    res = ", ".join(f"{p} {sol[p]}" if kind == "meslek" else f"{p} {sol[p]} evde" for p in names)
    a = "Adım adım gidelim. " + " ".join(steps) + f" Sonuç: {res}."
    return "Kasaba gazetesi, mantık bulmacası.", [(q, a)]


def _solve(names: list[str], vals: list[str], clues: list) -> tuple[bool, list[str]]:
    """Eleme ile çözüm ve sırasıyla gerekçe; yalnız eleme yetmiyorsa (tahmin gerekirse) False"""
    opts = {p: set(vals) for p in names}
    why: dict[str, list[str]] = {p: [] for p in names}  # kişiden düşen seçeneklerin gerekçesi
    done, steps = set(), []
    for t, p, v in clues:
        if t == "eq":
            opts[p] = {v}
            done.add(p)
            steps.append(f"{p} için {v} kesin (ipucu).")
        else:
            opts[p].discard(v)
            why[p].append(f"{v} değil")
    progress = True
    while progress:
        progress = False
        for p in [x for x in names if x in done]:
            v = next(iter(opts[p]))
            for o in names:
                if o != p and v in opts[o]:
                    opts[o].discard(v)
                    why[o].append(f"{v} {_gen(p)}")
        for p in names:
            if p not in done and len(opts[p]) == 1:
                done.add(p)
                steps.append(f"{p}: {', '.join(why[p])}; geriye yalnız {next(iter(opts[p]))} kalıyor.")
                progress = True
                break
        if progress:
            continue
        for v in vals:
            who = [p for p in names if v in opts[p]]
            if len(who) == 1 and who[0] not in done:
                opts[who[0]] = {v}
                done.add(who[0])
                steps.append(f"{v} başka kimseye kalmadı, demek ki {who[0]}.")
                progress = True
                break
    return all(len(o) == 1 for o in opts.values()), steps


def sira(rng: random.Random, players: list[str]) -> tuple[str, list[tuple[str, str]]] | None:
    names = list(dict.fromkeys(_first(p) for p in players))[:4]
    if len(names) < 3:
        return None
    order = rng.sample(names, len(names))
    pairs = list(zip(order, order[1:]))
    rng.shuffle(pairs)
    clues = " ".join(f"{a}, {_abl(b)} önce geldi." for a, b in pairs)
    q = f"Kasabanın koşu yarışında {', '.join(names)} yarıştı. {clues} Sıralama nasıl oldu?"
    chain = "; ".join(f"{a} → {b}" for a, b in zip(order, order[1:]))
    a = (f"İpuçlarını zincirleyelim: {chain}. Kimseden sonra gelmeyen {order[0]} birinci, kimseden önce gelmeyen "
         f"{order[-1]} sonuncu. Sıralama: " + ", ".join(f"{i + 1}. {p}" for i, p in enumerate(order)) + ".")
    return "Kasaba gazetesi, yarış haberi.", [(q, a)]


# ------------------------------------------------------------------

def oyun_rows(d: dict, rng: random.Random) -> list[dict]:
    out = []
    for r in d.get("yasam") or []:
        if r.get("sys") != "oyun":
            continue
        v = r["v"]
        g = random.Random(v["seed"])
        k = v["kind"]
        got = (anagram(g) if k == "anagram" else harf(g) if k == "harf" else zincir(g) if k == "zincir" else
               kategori(g) if k == "kategori" else mantik(g, v["players"]) if k == "mantik" else sira(g, v["players"]))
        if not got:
            continue
        ctx, turns = got
        out.append(_row(f"{ctx} {date_of(r['day'])}.", turns, f"oyun-{k}"))
    return [x for x in out if x]
