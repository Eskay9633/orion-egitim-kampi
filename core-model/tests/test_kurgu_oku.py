"""Önce oku, sonra hesapla (2026-12-07): 1. tur Bilgi'deki sayıları aynen okur, 2. tur asıl soru; sınava girmez."""
import json
import random
import re
from pathlib import Path

from orion_core import kurgu_ilce, kurgu_k2
from orion_core.kurgu import FAMILY_SHARE
from orion_core.kurgu_oku import oku_rows
from orion_core.oz_sinav import ALAN_AJAN
from orion_core.sinav_salonu import build

DATA = Path(__file__).parent / "data"


def _rows():
    t = json.loads((DATA / "kasaba2-ornek.json").read_text())
    d = json.loads((DATA / "ilce-yeni-ornek.json").read_text())
    return kurgu_k2.k2_rows(t, random.Random(1)) + kurgu_ilce.ilce_rows(d, random.Random(2))


def test_oku_rows_read_numbers_from_bilgi():
    base = _rows()
    out = oku_rows(base)
    kinds = {r["kind"] for r in out}
    assert {"hava-oku", "lig-oku", "siparis-oku", "turizm-oku"} <= kinds
    orig = {(r["bilgi"], r["q"]): r["a"] for r in base if "q" in r}
    for r in out:
        fam = r["kind"].split("-")[0]
        assert fam in FAMILY_SHARE and fam in ALAN_AJAN and r["training_allowed"] is True
        (q1, a1), (q2, a2) = r["turns"][:2]
        if (r["bilgi"], q2) in orig:
            assert orig[(r["bilgi"], q2)] == a2  # asıl cevap değişmez
        _check_numbers(a1, r["bilgi"])


def _check_numbers(a1: str, bilgi: str):
    """1. turdaki her sayı Bilgi'de yazılı ya da 1. turdaki doğru bir işlemin sonucu (a − b = c, a × b = c, a + b + … = c)."""
    derived = set()
    for m in re.finditer(r"(\d+(?: [−×+] \d+)+) = (-?\d+)", a1):
        expr, res = m.group(1), int(m.group(2))
        val = eval(expr.replace("−", "-").replace("×", "*"))  # yalnız rakam ve işlem işareti
        assert val == res, (expr, res, a1)
        derived.add(str(res))
        derived.update(re.findall(r"\d+", expr))
    for n in re.findall(r"-?\d+", a1):
        if n in derived:
            continue
        assert re.search(rf"(?<![\d-]){re.escape(n)}(?!\d)", bilgi), (n, bilgi, a1)


def test_oku_deterministic_and_not_in_exam():
    base = _rows()
    a, b = oku_rows(base), oku_rows(list(base))
    assert a == b
    items = build(base + a, 50, random.Random(0))
    assert not any(it["tur"].endswith("-oku") for it in items)


def test_turizm_sure_variants_differ_and_are_read():
    """Oturum 1→2 setinde turizm-sure 9 satırdı (rotalar sabit): grup türü hızı değiştirir, cevap hesapla tutar."""
    import random
    from orion_core import kurgu_k2
    from orion_core.kurgu_oku import oku_rows
    town = {"regions": [{"id": "r1", "name": "Kızılkaya", "rules": ["Av yasak."]}],
            "turizm": [{"region": "r1", "type": "tur", "month": m, "day": d, "adults": a, "students": 0, "children": 0,
                        "route": {"name": "Şelale yolu", "km": 12, "pace": 4, "note": "yürüyüş"}, "hours": 3}
                       for m, d, a in [(3, 1, 2), (4, 5, 3), (5, 9, 4), (6, 2, 5), (7, 7, 6), (8, 8, 7)]]}
    rows = [r for r in kurgu_k2.turizm_rows(town, random.Random(1)) if r["kind"] == "turizm-sure"]
    texts = {r["bilgi"] for r in rows}
    assert len(texts) >= 3, texts
    for r in rows:
        km, pace = re.search(r"rotası (\d+(?:,\d+)?) km; .*? (\d+(?:,\d+)?) km ilerler", r["bilgi"]).groups()
        h = float(km.replace(",", ".")) / float(pace.replace(",", "."))
        got = float(re.search(r"[=≈] (\d+(?:,\d+)?) saat", r["a"]).group(1).replace(",", "."))
        assert abs(h - got) <= 0.05, (r["bilgi"], r["a"])
    oku = [o for o in oku_rows([dict(r) for r in rows] * 4) if o["kind"] == "turizm-oku"]
    assert oku and all("km" in o["turns"][0][1] for o in oku)


def test_oturum2_weak_kinds_show_the_arithmetic():
    """2026-12-08, Oturum 2 karnesi: tarih farkı, sepet çarpımı, gün farkı, pazar farkı, Zoe takvimi açık yazılır."""
    from orion_core.kurgu_oku import MAKERS, _span
    g = random.Random(0)
    assert _span((24, "Temmuz", None), (31, "Temmuz", None), 7) == "31 − 24 = 7 gün"
    assert _span((23, "Temmuz", None), (21, "Ağustos", None), 29).endswith("8 + 21 = 29 gün")
    assert _span((2, "Eylül", None), (16, "Kasım", None), 75).endswith("28 + 31 + 16 = 75 gün")
    assert _span((23, "Temmuz", None), (21, "Ağustos", None), 30) is None  # cevaptaki sayı tutmuyorsa adım yazılmaz
    cases = {
        "kutuphane-iade": ({"bilgi": "Ödünç kitap: X; son iade günü 31 Temmuz. Bugün 24 Temmuz.",
                            "turns": [["Gecikti mi?", "Gecikme yok: son gün 31 Temmuz, daha 7 gün var."]]}, "31 − 24 = 7"),
        "zaman-sira": ({"bilgi": "10. gün A karşı çıkıyor (muhatap: B). 241. gün A suçluyor (muhatap: B).",
                        "q": "Hangisi önce?", "a": "İlk satır."}, "241 − 10 = 231"),
        "ticaret-nereden": ({"bilgi": "24 Nisan pazar fiyatları: portakal kilosu Şafak pazarında 29 TL, Karabulak pazarında "
                             "26 TL. Şafak ile Karabulak arası otobüs gidiş-dönüş 44 TL.",
                             "turns": [["Kaç kilo alırsam kârlı?", "En az 15 kilo."]]}, "29 − 26 = 3"),
        "siparis-onay": ({"bilgi": "Sepet (Balıkçı): 2 kg elma (kilosu 30 TL). Kargo: 300 TL altına 30 TL, üstü ücretsiz.",
                          "q": "Bu siparişi hemen ver.", "a": "Onay gerekir: toplam 90 TL."}, "2 × 30 = 60"),
        "zoe-teyit": ({"bilgi": "Zoe › WhatsApp: Ayla yazdı. Sahip bugün bu kişiye yazmadı. Takvim: bugün 10:30 akşam yemeği, "
                       "19:00 banka işi; yarın boş.", "turns": [["akşam 10:30 hâlâ geçerli mi", "Akşam 10:30 gibi doluyum."]]},
                      "o saat dolu"),
        "kutuphane-oner": ({"bilgi": "Sevdiği türler: gezi. Kütüphane rafı: Kırık Değirmen (K, bilim kurgu); Eski Mektup "
                            "(R, gezi). Ödünç süresi 14 gün. Bugün 1 Kasım.",
                            "turns": [["Öneri?", "Sevdiğin türden Eski Mektup (R, gezi) rafta ve henüz okumadın."]]}, "Eski Mektup"),
    }
    for kind, (r, want) in cases.items():
        r["kind"] = kind
        x = MAKERS[kind](r, g)
        assert x and want in x["turns"][0][1], (kind, x)
        assert x["kind"] == kind.split("-")[0] + "-oku"
        assert x["turns"][1:] == ([[r["q"], r["a"]]] if "q" in r else r["turns"])  # asıl turlar aynen
        _check_numbers(x["turns"][0][1], r["bilgi"])


def test_library_suggestion_states_today_and_school_reopens_on_monday():
    """Öneri cevabındaki son iade günü Bilgi'den hesaplanabilir olmalı; ara tatil cuma biter, okul pazartesi açılır."""
    from datetime import date
    from orion_core import kurgu_olaylar
    d = json.loads((DATA / "ilce-yeni-ornek.json").read_text())
    seen = 0
    for seed in range(40):
        r = kurgu_olaylar.donem_okul(d, random.Random(seed))
        if not r:
            continue
        for _q, a in r["turns"]:
            m = re.search(r"Okul (\d+) (\S+) (\d{4}) pazartesi açılıyor", a)
            if m:
                from orion_core.kurgu_yasam import MONTHS
                assert date(int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1))).weekday() == 0
                seen += 1
    assert seen
    src = (Path(__file__).parents[1] / "orion_core" / "kurgu_yasam.py").read_text()
    assert 'Ödünç süresi {LOAN_DAYS} gün. Bugün {date_of(day)}.' in src


def test_oturum3_answers_carry_their_arithmetic():
    """2026-12-09, Oturum 3 karnesi: sınav tek soru sorar; hesap asıl cevabın içinde açık durur ve doğrudur."""
    from orion_core.kurgu import _delay_math
    from orion_core.kurgu_asistan import _tally
    from orion_core.kurgu_yasam import day_span
    assert day_span(66, 71) == "11 − 6 = 5 gün"  # 6 Mart → 11 Mart (2024)
    assert day_span(58, 64).endswith("= 6 gün") and "Şubat sonuna" in day_span(58, 64)
    assert _tally(["call", "take"], ["send"]).endswith("→ 2 doğru, 1 yanlış.")
    assert _delay_math({"decision": "teslim 4 gün ertelendi (B)", "reason": "Kalan iş 1.5 gün, kalan süre -2 gün; ekip"}).endswith(
        "+1 gün pay = 4 gün.")
    assert _delay_math({"decision": "teslim 9 gün ertelendi", "reason": "Kalan iş 4 gün, kalan süre 0 gün"}) == ""
    t = json.loads((DATA / "kasaba2-ornek.json").read_text())
    rows = [r for r in kurgu_k2.k2_rows(t, random.Random(1)) if r["kind"] in ("siparis-toplam", "siparis-onay")]
    assert rows
    for r in rows:
        for m in re.finditer(r"(\d+(?: [×+] \d+)+) = (\d+)", r["a"]):
            assert eval(m.group(1).replace("×", "*")) == int(m.group(2)), r["a"]
        assert " × " in r["a"] and "kargo 0 TL" not in r["a"]


def test_zoe_busy_share_is_balanced():
    """Takvimde dolu saate gelen davet/teyit payı ~%11'den yükseltildi (seçim kaydın kendi alanlarından)."""
    from orion_core.kurgu_zoe import _balance
    rec = {"contact": {"first": "Ayla"}, "day": 3, "busy": {"0": [{"hm": "20:00", "what": "toplantı"}], "1": []},
           "items": [{"from": "kisi", "k": "davet", "v": {"off": 0, "hm": "18:00"}}]}
    hits = 0
    for day in range(200):
        r = _balance(dict(rec, day=day))
        assert r["items"][0]["v"]["hm"] in ("18:00", "20:00")
        assert rec["items"][0]["v"]["hm"] == "18:00"  # asıl kayıt değişmez
        hits += r["items"][0]["v"]["hm"] == "20:00"
    assert 90 <= hits <= 160, hits
    assert _balance(dict(rec, day=5)) == _balance(dict(rec, day=5))
