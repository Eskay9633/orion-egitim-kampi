"""M08 — üreticinin kendi hatasını doğru sanmasını önleyen bağımsız denetim (ETKİN DEVİR 2. adım, 2026-12-30; 05 belgesi M08).

Ayrı eğitim satırı üretmez. İki iş yapar:

1. `ayni_gorunur(rows)`: modelin gördüğü metin (Bilgi + önceki turlar + soru) birebir aynıyken cevabın farklı olduğu yerleri
   bulur (madde 1: gizli senaryo bilgisi cevabı değiştiriyor). Böyle satır ya karantinaya alınır ya da belirsizlik dersine
   çevrilir; kesin cevaplı kalamaz.
2. `kucuk_dunyalar()`: M01–M06 motorlarının kuralını küçük, sınırlı dünyalarda BÜTÜN olası durumlarla motorun kendi hesabından
   ayrı yazılmış basit bir hesapla karşılaştırır (madde 2–8). Bir sapma motorun hatasıdır.

Madde 10 (1 024 pencerede kritik turun kaybı) `dialogs.zincir` içinde zaten sayılır (`kayip_tur`, `tur_kayip_orani`).
Madde 9 (doğru sayı + yanlış açıklama) genel olarak ölçülmez; ilgili modüllerin testleri açıklamadaki sayıları ayrıca okur.

Kullanım: python -m orion_core.bagimsiz_denetim kurgu.jsonl.gz [--rapor denetim.json]
"""
from __future__ import annotations

import argparse
import gzip
import itertools
import json
import re
import sys
from collections import Counter, defaultdict


def _turns(r: dict) -> list:
    return r.get("turns") or [[r.get("q", ""), r.get("a", "")]]


SAYI = re.compile(r"\d+(?:[.,]\d+)?")
OLUMSUZ = re.compile(r"^(hayır|yok|değil|olmaz|bilinmez|söyleyemem|tutmuyor)\b", re.I)


def anlam_farki(a: str, b: str) -> bool:
    """İki cevap ANLAMCA çelişiyor mu? Söyleyiş farkı ("Anladım" / "Öyle mi?") ve birinin ötekine ayrıntı eklemesi
    çelişki değildir; evet/hayır yönü ayrışıyorsa ya da sayılar iç içe değilse çelişkidir."""
    if bool(OLUMSUZ.match(a.strip())) != bool(OLUMSUZ.match(b.strip())):
        return True
    x, y = set(SAYI.findall(a)), set(SAYI.findall(b))
    return not (x <= y or y <= x)


# K03 (5B.2): sayılar aynı olsa da kişi, yön, birim, zaman ve yetki değişebilir. Karşıtlar ve birimler küçük, açık listeler;
# kapsamadığı yapı "ölçülmedi" sayılır (çelişki yok demek değildir).
KARSIT = [("gelen", "giden"), ("alır", "verir"), ("aldı", "verdi"), ("borçlu", "alacaklı"), ("önce", "sonra"),
          ("fazla", "eksik"), ("erken", "geç"), ("kazanç", "zarar"), ("kabul", "ret"), ("geçerli", "geçersiz"),
          ("yetkili", "yetkisiz"), ("izinli", "izinsiz"), ("onaylı", "onaysız"), ("açık", "kapalı"), ("dolu", "boş"),
          ("yetişirsin", "yetişemezsin"), ("tutuyor", "tutmuyor"), ("artar", "azalır"), ("ucuz", "pahalı"),
          ("içinde", "dışında"), ("evet", "hayır")]
BIRIM = re.compile(r"\b(TL|lira|kg|g|gram|km|metre|dk|dakika|saat|gün|hafta|ay|yıl|adet|ml|litre|kişi|derece|mm)\b|%")
_SOZ = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşü]+")


def _ozel_adlar(metin: str) -> set[str]:
    """Cümle başı olmayan büyük harfli sözler (kişi, yer): ekleri atılmış kök"""
    out = set()
    for cumle in re.split(r"(?<=[.!?:;])\s+|\n+", metin):
        for i, w in enumerate(cumle.split()):
            w = w.strip(",.;:!?()\"'«»")
            if i and w[:1].isupper() and w[1:2].islower():
                out.add(w.split("'")[0])
    return out


def _is_satiri(metin: str) -> str | None:
    m = re.search(r"^İş: (.*)$", metin, re.M)
    return m.group(1).strip() if m else None


def _is_disi(metin: str) -> str:
    return "\n".join(x for x in metin.split("\n") if not x.startswith("İş: "))


def _sozler(metin: str) -> set[str]:
    return {w.lower() for w in _SOZ.findall(metin.replace("I", "ı").replace("İ", "i"))}


def anlam_yapi(a: str, b: str) -> str | None:
    """Sayıları uyumlu iki cevapta yapısal çelişki: kişi/yer, yön, birim, iş. Döner: tür adı ya da None.
    "İş:" satırı telefona giden komuttur: ikisi farklıysa çelişki ("is"); aynıysa yalnız alttaki söz karşılaştırılır
    (2026-12-31: 84 telefon bulgusunun hepsi aynı komutun iki söyleyişiydi; satır başı sözü ad sanılıyordu)."""
    ia, ib = _is_satiri(a), _is_satiri(b)
    if ia is not None and ib is not None:
        if ia != ib:
            return "is"
        a, b = _is_disi(a), _is_disi(b)
    if anlam_farki(a, b):
        return "sayi"
    sa, sb = _sozler(a), _sozler(b)
    for x, y in KARSIT:
        if (x in sa and y in sb and x not in sb and y not in sa) or (y in sa and x in sb and y not in sb and x not in sa):
            return "yon"
    na, nb = _ozel_adlar(a), _ozel_adlar(b)
    if na and nb and not (na <= nb or nb <= na):
        return "kisi"
    es = {"lira": "TL", "dakika": "dk", "gram": "g", "metre": "m"}
    ua = {es.get(m.group(0), m.group(0)) for m in BIRIM.finditer(a)}
    ub = {es.get(m.group(0), m.group(0)) for m in BIRIM.finditer(b)}
    if ua and ub and not (ua <= ub or ub <= ua) and set(SAYI.findall(a)) == set(SAYI.findall(b)):
        return "birim"
    return None


def ayni_gorunur(rows: list[dict], ornek: int = 5) -> dict:
    """Aynı görünür bağlamda (Bilgi + önceki turlar + soru) ANLAMCA farklı cevap: tür başına sayı ve örnek.
    Yalnız söyleyişi ya da ayrıntısı farklı cevaplar `soyleyis` olarak ayrıca sayılır, çelişki sayılmaz."""
    gorulen: dict[str, dict[str, str]] = defaultdict(dict)
    catisma: dict[str, list] = defaultdict(list)
    soyleyis: Counter = Counter()
    for r in rows:
        onceki = []
        for q, a in _turns(r):
            anahtar = json.dumps([r.get("bilgi") or "", onceki, q], ensure_ascii=False)
            ilk = gorulen[anahtar].setdefault("a", a)
            gorulen[anahtar].setdefault("kind", r.get("kind", "?"))
            tur = anlam_yapi(ilk, a) if ilk != a else None
            if ilk != a and tur is None:
                soyleyis[r.get("kind", "?")] += 1
            elif tur and len(catisma[r.get("kind", "?")]) < 10_000:
                catisma[r.get("kind", "?")].append({"tur": tur, "soru": q[:160], "cevap_1": ilk[:160], "cevap_2": a[:160]})
            onceki = onceki + [[q, a]]
    out = {k: {"sayi": len(v), "ornek": v[:ornek]} for k, v in sorted(catisma.items(), key=lambda x: -len(x[1]))}
    ayni_gorunur.soyleyis = dict(soyleyis)  # bilgi için: yalnız söyleyiş/ayrıntı farkı
    return out


# ---------- 2. küçük dünyalar: motorun kuralı, motordan ayrı basit hesapla ----------

def _nesne() -> list[str]:
    """M04 (madde 4): 2 eşya, 2 kap, 3 yer, en çok 3 işlem. Bağımsız hesap: her taşımada içindekileri de elle günceller."""
    from .kurgu_deney_nesne import Dunya
    esyalar, kaplar, yerler = ["e1", "e2"], ["k1", "k2"], ["y1", "y2", "y3"]
    hedefler = kaplar + yerler
    islemler = [(x, y) for x in esyalar + kaplar for y in hedefler if x != y]
    hata = []
    for n in range(1, 4):
        for dizi in itertools.product(islemler, repeat=n):
            d, mutlak, ust = Dunya(), {}, {}
            for x in esyalar + kaplar:  # başlangıç: hepsi y1'de, kapların dışında
                d.ebeveyn[x] = "y1"
                ust[x], mutlak[x] = "y1", "y1"
            gecerli = True
            for x, y in dizi:
                # bağımsız döngü sınaması: y, x'in içindeyse ya da x'in kendisiyse işlem yapılamaz
                z, dongu = y, False
                while z in ust:
                    if z == x:
                        dongu = True
                    z = ust[z]
                try:
                    d.koy(x, y)
                    kabul = True
                except AssertionError:
                    kabul = False
                if kabul == dongu:
                    hata.append(f"nesne: {dizi} döngü kararı farklı")
                if not kabul:
                    gecerli = False
                    break
                ust[x] = y
                # elle güncelle: x ve içindeki her şey y'nin mutlak yerine gider
                yer = y if y in yerler else mutlak[y]
                bekleyen = [x]
                while bekleyen:
                    a = bekleyen.pop()
                    mutlak[a] = yer
                    bekleyen += [b for b, p in ust.items() if p == a]
            if not gecerli:
                continue
            for x in esyalar + kaplar:
                if d.zincir(x)[-1] != mutlak[x]:
                    hata.append(f"nesne: {dizi} {x} motor {d.zincir(x)[-1]} / bağımsız {mutlak[x]}")
    return hata


def _bilinen() -> list[str]:
    """M06 (madde 6): yayın, erişim ve karar anlarının bütün sıralamaları; karar anından sonra yayımlanan kayıt kararın
    gerekçesine sızamaz"""
    from .kurgu_deney_bilinen import Defter
    hata = []
    anlar = [(0, m) for m in range(0, 60, 10)]
    for ilk, duz, bak, karar in itertools.product(anlar, repeat=4):
        if not (ilk <= bak and ilk < duz):  # düzeltme, düzelttiği kayıttan sonra gelir
            continue
        d = Defter()
        d.kayit += [(ilk, 0, "açık"), (duz, 0, "kapalı")]
        d.erisim.append(bak)
        gor = d.gordugu(karar, 0)
        if bak > karar:
            beklenen = None
        else:
            beklenen = "kapalı" if duz <= bak else "açık"
        if gor != beklenen:
            hata.append(f"bilinen: ilk {ilk} düzeltme {duz} bakış {bak} karar {karar}: motor {gor} / bağımsız {beklenen}")
    return hata


def _sira() -> list[str]:
    """M01 (madde 3): sürüm günlüğünün her alt kümesi ve her sırası; eski kayıt yeni iptali geri çeviremez"""
    import random
    from .kurgu_deney_sira import gunluk, kur
    hata = []
    for tohum in range(40):
        g = gunluk(random.Random(tohum))
        for n in range(1, min(len(g), 4) + 1):
            for alt in itertools.combinations(g, n):
                beklenen = max(alt, key=lambda x: x["v"])  # bağımsız: en yüksek sürüm kazanır
                for sira in itertools.permutations(alt):
                    s = kur(list(sira))
                    if s is None or s["v"] != beklenen["v"] or s.get("iptal") != beklenen.get("iptal"):
                        hata.append(f"sıra: tohum {tohum} {[x['v'] for x in sira]}")
                        break
    return hata


def _arama() -> list[str]:
    """M05 (madde 5): açık/kapalı ve devam işaretinin bütün birleşimleri; eksik listeden kesin yokluk çıkmaz"""
    import random
    from .kurgu_deney import Ortam
    from .kurgu_deney_arama import DURUM, dunya, konusma, sayfalar
    hata = []
    o = Ortam({"seed": 1, "towns": [{"name": "A"}], "people": [{"name": "B C"}]}, False, random.Random(5))
    for _ in range(60):
        w = dunya(o)
        for du in DURUM:
            ps = sayfalar(w, du)
            hepsi_goruldu = all(p["acik"] for p in ps) and not ps[-1]["devam"]
            for q, a in konusma(w, du):
                kesin_yok = "katalogda yok" in a
                if kesin_yok and not hepsi_goruldu:
                    hata.append(f"arama: {du} eksik listeden kesin yokluk")
            # madde 2: aynı numara iki kez sayılmaz
            nolar = [x["no"] for p in ps if p["acik"] for x in p["kayit"]]
            son = konusma(w, du)[-1][1]
            uc = {x["no"] for p in ps if p["acik"] for x in p["kayit"] if x["ucretsiz"]}
            if not son.startswith(f"{len(uc)} farklı"):
                hata.append(f"arama: {du} sayım {son[:30]} / bağımsız {len(uc)} ({len(nolar)} kayıt)")
    return hata


def _ortak() -> list[str]:
    """M02 (madde 8): aynı kaynağı tüketen iki kişi kapasiteyi iki kez kullanamaz"""
    from .kurgu_deney_ortak import paylas
    hata = []
    kisi = ["a", "b", "c"]
    for c in range(0, 7):
        for ih in itertools.product(range(0, 5), repeat=3):
            for rez in itertools.product((0, 1), repeat=3):
                ihd = dict(zip(kisi, ih))
                rezd = {k: min(x, i) for k, x, i in zip(kisi, rez, ih)}
                for kural in ("sira", None):
                    out = paylas(c, ihd, rezd, kural, kisi)
                    if kural == "sira":
                        alan = [out[k][0] for k in kisi]
                        if sum(alan) > c or any(out[k][0] != out[k][1] for k in kisi):
                            hata.append(f"ortak: c={c} ihtiyaç={ih} rez={rez} toplam {sum(alan)}")
                    # bağımsız: kimse ihtiyacından çok alamaz, en az değerlerin toplamı kapasiteyi aşamaz
                    if any(not (0 <= out[k][0] <= out[k][1] <= ihd[k]) for k in kisi) or sum(out[k][0] for k in kisi) > c:
                        hata.append(f"ortak: c={c} ihtiyaç={ih} sınır dışı {out}")
    return hata


def _takip() -> list[str]:
    """M03 (madde 7): her takip sorusu yalnız bir alanı değiştirir; söylenmeyen alan yanlış turdan devralınmaz"""
    import random
    from .kurgu_deney import Ortam
    from .kurgu_deney_takip import DIZI, dunya, konusma
    hata = []
    o = Ortam({"seed": 1, "towns": [{"name": "A"}], "people": []}, False, random.Random(5))
    for _ in range(80):
        w = dunya(o)
        for dz in DIZI:
            t = konusma(w, dz)
            onceki = t[0][1]
            for q, a in t[1:]:
                if "kastediyorsun" in a:  # netleştirme sorusu durumu değiştirmez
                    continue
                yon_degisti = ("pazardan" in onceki) != ("pazardan" in a) and "sefer yok" not in a
                if yon_degisti and q not in ("Dönüşte?", "Gidişte?"):
                    hata.append(f"takip: '{q}' yönü değiştirdi")
                onceki = a
    return hata


def _dosya() -> list[str]:
    """İ12: tek alanda başlangıç/telefon/bilgisayar için yok, d1, d2 değerlerinin bütün birleşimleri. Bağımsız kural:
    değişmeyen taraf değişene uyar; ikisi aynı değere geldiyse çakışma yok; ikisi farklı değiştiyse çakışma"""
    from .kurgu_deney_dosya import birlestir
    hata, deg = [], (None, "d1", "d2")
    for t, x, y in itertools.product(deg, repeat=3):
        son, cak = birlestir({} if t is None else {"k": t}, {} if x is None else {"k": x}, {} if y is None else {"k": y})
        degisti_a, degisti_b = x != t, y != t
        beklenen_cak = degisti_a and degisti_b and x != y
        beklenen = None if beklenen_cak else (x if degisti_a else y)
        if (cak == ["k"]) != beklenen_cak or (not beklenen_cak and son.get("k") != beklenen):
            hata.append(f"dosya: taban {t} tel {x} pc {y}: motor {son}/{cak}")
    return hata


KUCUK = {"dosya": _dosya, "nesne": _nesne, "bilinen": _bilinen, "sira": _sira, "arama": _arama, "ortak": _ortak, "takip": _takip}


def kucuk_dunyalar() -> dict[str, list[str]]:
    return {ad: f() for ad, f in KUCUK.items()}


def satir_dogrula(rows: list[dict], ornek: int = 3) -> dict:
    """İçerik alanı satırlarını üreticiden ayrı okuyucuyla yeniden hesaplar (deney_dogrula, 2026-12-30). Tür → {n, hata, örnek}."""
    from .deney_dogrula import dogrula
    out: dict[str, dict] = {}
    for r in rows:
        e = dogrula(r)
        if e is None:
            continue
        v = out.setdefault(r["kind"], {"n": 0, "hata": 0, "ornek": []})
        v["n"] += 1
        if e:
            v["hata"] += 1
            if len(v["ornek"]) < ornek:
                v["ornek"].append({"deney": r.get("deney"), "hata": e})
    return out


_ATIF = re.compile(r"Kaynak: \[(\d+)\] (\S+) \(([^)]+)\)")


def kaynak_denetim(rows: list[dict], ornek: int = 3) -> dict:
    """Kaynak atfı (4. adım, 2026-12-30): cevaptaki "Kaynak: [n] site (tarih)" o ana kadar görülen son [n] sonucuyla aynı site
    ve tarihi taşımalı (ikinci aramada numaralar yeniden başlar). Görülmemiş kaynak = uydurma atıf. 2026-12-31: kalite kapısı durdurur."""
    out = {"atif": 0, "hata": 0, "ornek": []}
    for r in rows:
        seen = r.get("bilgi") or ""
        for q, a in r.get("turns") or []:
            seen += " " + q
            for m in _ATIF.finditer(a):
                n, site, tarih = m.groups()
                out["atif"] += 1
                bl = re.findall(r"\[" + n + r"\] (\S+) \(([^)]+)\):", seen + " " + a[:m.start()])
                if not (bl and bl[-1] == (site, tarih)):
                    out["hata"] += 1
                    if len(out["ornek"]) < ornek:
                        out["ornek"].append({"kind": r["kind"], "atif": m.group(0)})
            seen += " " + a
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Bağımsız denetim (M08)")
    ap.add_argument("set", nargs="?", help="seçilmiş kurgu seti (.jsonl[.gz])")
    ap.add_argument("--rapor")
    a = ap.parse_args()
    rapor = {"kucuk_dunyalar": {k: {"hata": len(v), "ornek": v[:5]} for k, v in kucuk_dunyalar().items()}}
    if a.set:
        op = gzip.open if a.set.endswith(".gz") else open
        with op(a.set, "rt", encoding="utf-8") as f:
            rows = [json.loads(x) for x in f if x.strip()]
        rapor["ayni_gorunur"] = ayni_gorunur(rows)
        rapor["satir_dogrula"] = satir_dogrula(rows)
        rapor["kaynak"] = kaynak_denetim(rows)
        rapor["satir"] = len(rows)
    if a.rapor:
        with open(a.rapor, "w", encoding="utf-8") as f:
            json.dump(rapor, f, ensure_ascii=False, indent=2)
    kh = sum(v["hata"] for v in rapor["kucuk_dunyalar"].values())
    ag = sum(v["sayi"] for v in rapor.get("ayni_gorunur", {}).values())
    print(f"Bağımsız denetim: küçük dünyalarda {kh} sapma; aynı görünür metinde farklı cevap {ag}"
          + (f" ({len(rapor['ayni_gorunur'])} tür)" if ag else ""))
    sd = rapor.get("satir_dogrula", {})
    if sd:
        print(f"  satır doğrulama: {sum(v['n'] for v in sd.values())} satır, "
              f"{sum(v['hata'] for v in sd.values())} hatalı ({len(sd)} tür)")
        for k, v in sd.items():
            if v["hata"]:
                print(f"    {k}: {v['hata']}/{v['n']} {v['ornek'][:1]}")
    kd = rapor.get("kaynak")
    if kd:
        print(f"  kaynak atfı: {kd['atif']} atıf, {kd['hata']} görülmemiş" + (f" {kd['ornek'][:1]}" if kd["hata"] else ""))
    for k, v in list(rapor.get("ayni_gorunur", {}).items())[:15]:
        print(f"  {k}: {v['sayi']}")
    sys.exit(0)


if __name__ == "__main__":
    main()
