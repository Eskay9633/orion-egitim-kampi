"""Kasaba Borsası dersleri (2026-12-01, sahibin isteği: "borsa ekleyelim, EK BOT için; bütün kripto terimleri ve flaglar,
emir defteri, grafik ve mum okuma").

Kaynak: AgentTownLab Borsa Mah. (scripts/export-kurgu.ts → `borsa`). Coinler KURGUDUR (SFK, LMN, KLE); gerçek fiyat iddiası yok.
Her cevabı simülasyonun ta.ts modülü hesaplar ve o modül EK BOT'un kendi Python koduyla birebir eşlik testinden geçer
(AgentTownLab test/p28): formasyon ölçüleri, mumun gürültüsüyle ölçeklenen eğilim eşiği, kapanışla ölçülen yapı kırılımı,
fitille delinip kapanışla geri alınan seviye (likidite süpürmesi), RSI/EMA/hacim eşikleri, emir defteri dengesizliği ve
çapraz defter. Emir sonuçları (doldu/kısmen/iptal/reddedildi/açık, taker/maker, ortalama fiyat, ücret) defterle kodla
eşleştirilir. Bu satırlar Orion'a ve EK BOT'a aynı dili öğretir; HİÇBİRİ yatırım tavsiyesi değildir ve cevaplar bunu söyler.
"""
from __future__ import annotations

import random
import re

from .knowledge_line import MAX_LINE, PREFIX

SOURCE = "kurgu-kasaba"
LICENSE = "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)
NOTE = "Kurgu coin; yatırım tavsiyesi değildir."

TREND_TR = {"up": "yukarı", "down": "aşağı", "flat": "yatay"}
STATUS_TR = {"doldu": "tamamen doldu", "kismen-doldu-kalani-iptal": "kısmen doldu, kalanı iptal edildi",
             "kismen-doldu-kalani-acik": "kısmen doldu, kalanı defterde açık bekliyor", "acik": "dolmadı, defterde açık bekliyor",
             "iptal": "hiç dolmadan iptal edildi", "reddedildi": "borsa tarafından reddedildi"}
STRUCT_TR = {"kirilim": "yapı kırılımı", "surus": "yapı sürüyor", "belirsiz": "yapı belirsiz", "yapi": "yön kurulmuş, kırılım yok"}
SWEEP_TR = {"kirilim": "kapanışla kırılım", "supurme": "likidite süpürmesi", "surtunme": "sürtünme (süpürme sayılmaz)"}
RSI_TR = {"asiri-alim-engel": "aşırı alım (kural sınırı)", "asiri-alim": "aşırı alım uyarısı", "asiri-satim-engel": "aşırı satım (kural sınırı)",
          "asiri-satim": "aşırı satım uyarısı", "saglikli": "sağlıklı momentum", "notr": "nötr"}
VOL_TR = {"belirgin": "belirgin hacim", "destekliyor": "hacim destekliyor", "zayif": "hacim zayıf", "orta": "hacim nötr"}
BOOK_TR = {"alis": "alış tarafı destekli", "satis": "satış tarafı destekli", "dengeli": "dengeli", "capraz": "çapraz (bozuk) defter"}
LABELS = {"supurme": SWEEP_TR, "yapi": STRUCT_TR, "rsi": RSI_TR, "hacim": VOL_TR, "defter": BOOK_TR, "emir": STATUS_TR}

# Formasyonların ölçüsü (EK BOT analysis/patterns.py ile aynı)
PATTERN_RULE = {
    "Doji": "gövde mum boyunun en çok %10'u",
    "Çekiç": "alt fitil gövdenin en az 2 katı, üst fitil gövdenin en çok yarısı",
    "Kayan yıldız": "üst fitil gövdenin en az 2 katı, alt fitil gövdenin en çok yarısı",
    "Yutan boğa": "yükselen mum, önceki düşen mumun gövdesini tamamen kapsıyor",
    "Yutan ayı": "düşen mum, önceki yükselen mumun gövdesini tamamen kapsıyor",
    "İç mum": "mum, önceki mumun yükseği ile düşüğü arasında kalıyor",
    "Sabah yıldızı": "düşen mum, küçük gövdeli kararsız mum, sonra ilk mumun ortasını aşan yükselen mum",
    "Akşam yıldızı": "yükselen mum, küçük gövdeli kararsız mum, sonra ilk mumun ortasının altında kapanan düşen mum",
    "Üç beyaz asker": "üst üste üç güçlü gövdeli, her biri öncekinden yüksek kapanan yükselen mum",
    "Üç siyah karga": "üst üste üç güçlü gövdeli, her biri öncekinden düşük kapanan düşen mum",
}


def _fit(parts: list[str]) -> str | None:
    out = ""
    for p in parts:
        cand = f"{out} {p}" if out else p
        if len(cand) > ROOM:
            break
        out = cand
    return out or None


def _row(ctx: str, q: str, a: str, kind: str) -> dict:
    return {"bilgi": ctx, "q": q, "a": a, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}


def _k(c: dict) -> str:
    return f"A {c['o']} Y {c['h']} D {c['l']} K {c['c']}"


def _book(bids: list, asks: list, n: int = 3) -> str:
    return ("Satış: " + ", ".join(f"{x['price']}×{x['qty']}" for x in asks[:n]) + ". Alış: "
            + ", ".join(f"{x['price']}×{x['qty']}" for x in bids[:n]) + ".")


def _order(o: dict) -> str:
    side = "alış" if o["side"] == "al" else "satış"
    if o["kind"] == "piyasa":
        return f"Emir: piyasa {side}, {o['qty']} adet."
    flags = o["tif"] + (", post-only" if o["postOnly"] else "")
    return f"Emir: limit {side}, {flags}, {o['qty']} adet, fiyat {o['price']}."


def _ctx_q(q: dict) -> tuple[str | None, str, str]:
    """(bilgi, soru, cevap) — cevap, simülasyonun hesapladığı sonuçtur."""
    d, t, coin = q["data"], q["topic"], q["coin"]
    if t == "formasyon":
        ks = d["candles"]
        ctx = _fit([f"{coin} saatlik mumlar (A açılış, Y yüksek, D düşük, K kapanış).",
                    f"Önceki eğilim: {TREND_TR[d['trend']]} (eşik %{d['threshold']}).",
                    "; ".join(f"{i}) {_k(c)}" for i, c in enumerate(ks, 1)) + "."])
        if not ctx or "3)" not in ctx:
            return None, "", ""
        if d["patterns"]:
            parts = [f"{p['name']}: {PATTERN_RULE.get(p['name'], p['note'])}. {p['note']}" for p in d["patterns"]]
            dirs = {p["direction"] for p in d["patterns"]}
            w = (" Düşüşten sonra geldiği için ağırlığı yüksek." if "up" in dirs and d["trend"] == "down" else
                 " Yükselişten sonra geldiği için ağırlığı yüksek." if "down" in dirs and d["trend"] == "up" else "")
            a = "Son mumda " + " ve ".join(p["name"] for p in d["patterns"]) + " var. " + " ".join(parts) + w
        else:
            a = "Son mumda bilinen bir formasyon yok: hiçbir formasyonun ölçüsü tutmuyor."
        return ctx, "Son mumda hangi formasyon var?", a + " Formasyon tek başına yön kararı değildir. " + NOTE
    if t == "yapi":
        ctx = _fit([f"{coin} saatlik: son iki tepe {d['prevHigh']} → {d['high']}; son iki dip {d['prevLow']} → {d['low']};",
                    f"son kapanış {d['close']}."])
        if not ctx or "kapanış" not in ctx:
            return None, "", ""
        hh = "yükseliyor" if d["high"] > d["prevHigh"] else "düşüyor" if d["high"] < d["prevHigh"] else "aynı"
        hl = "yükseliyor" if d["low"] > d["prevLow"] else "düşüyor" if d["low"] < d["prevLow"] else "aynı"
        pos = ("son tepenin üstünde" if d["close"] > d["high"] else "son dibin altında" if d["close"] < d["low"]
               else "son tepe ile son dip arasında")
        a = (f"Tepeler {hh}, dipler {hl}; kapanış {pos}. Sonuç: {STRUCT_TR[q['answer']]}. {q['explain']} "
             "Kırılım kapanışla ölçülür; fitille aşmak kırılım değildir. " + NOTE)
        return ctx, "Piyasa yapısı ne söylüyor?", a
    if t == "supurme":
        k = d["candle"]
        ctx = _fit([f"{coin} saatlik: son {d['side']} seviyesi {d['level']}. ATR {d['atr']}.", f"Son mum: {_k(k)}."])
        if not ctx or "Son mum" not in ctx:
            return None, "", ""
        return ctx, "Bu mum kırılım mı, likidite süpürmesi mi?", f"{SWEEP_TR[q['answer']].capitalize()}. {_hesap_supurme(d)}{q['explain']} {NOTE}"
    if t == "rsi":
        ctx = f"{coin} saatlik RSI(14): {d['rsi']}."
        return ctx, "RSI ne söylüyor?", f"{RSI_TR[q['answer']].capitalize()}. {q['explain']} RSI tek başına sinyal değildir. {NOTE}"
    if t == "ema":
        ctx = f"{coin} saatlik: fiyat {d['price']}, EMA20 {d['ema20']}, EMA50 {d['ema50']}, EMA200 {d['ema200']}."
        return ctx, "EMA'lara göre eğilim ne?", f"{q['answer']}. {q['explain']} {NOTE}"
    if t == "hacim":
        ctx = (f"{coin} saatlik: son mum {d['move']} mumu, hacmi {d['volume']}; önceki 20 mumun ortalama hacmi {d['avg20']}.")
        return ctx, "Hacim bu hareketi destekliyor mu?", (f"{d['volume']} / {d['avg20']} ≈ {d['ratio']}. {q['explain']} {NOTE}")
    if t == "defter":
        ctx = _fit([f"{coin} emir defteri (fiyat×miktar).", _book(d["bids"], d["asks"])])
        if not ctx or "Alış:" not in ctx:
            return None, "", ""
        h = _hesap_defter(d)
        ex = re.sub(r"^Alış değeri \d+, satış değeri \d+; dengesizlik \(alış−satış\)/toplam = -?[\d.]+\. ", "", q["explain"]) if h else q["explain"]
        return ctx, "Emir defteri hangi tarafı destekliyor?", f"{BOOK_TR[q['answer']].capitalize()}. {h}{ex} {NOTE}"
    if t == "emir":
        return _order_row(coin, d["order"], d["bids"], d["asks"], d["result"])
    return None, "", ""


def _dec(x: float, n: int = 6) -> str:
    """Borsa sayısı: noktalı ondalık, gereksiz sıfırsız (simülasyonun yazdığı biçim)"""
    t = f"{round(x, n):.{n}f}".rstrip("0").rstrip(".")
    return t if t not in ("-0", "") else "0"


def _hesap_defter(d: dict) -> str:
    """2026-12-10 açık işlem: alış/satış değeri satır satır, sonra dengesizlik. Tutmayan adım yazılmaz."""
    out = []
    for name, side, val in (("alış", d["bids"], d["bidValue"]), ("satış", d["asks"], d["askValue"])):
        prods = [round(b["price"] * b["qty"]) for b in side]
        if sum(prods) == val:
            terms = " + ".join(f"{_dec(b['price'])}×{b['qty']}" for b in side)
            out.append(f"{name} {terms} ≈ {' + '.join(map(str, prods))} = {val}")
    bv, av = d["bidValue"], d["askValue"]
    if bv + av and round((bv - av) / (bv + av), 3) == round(float(d["imbalance"]), 3):
        out.append(f"({bv} − {av}) / ({bv} + {av}) = {bv - av} / {bv + av} ≈ {_dec(d['imbalance'], 3)}")
    return ("Hesap: " + "; ".join(out) + ". ") if out else ""


def _hesap_supurme(d: dict) -> str:
    k, lv, atr = d["candle"], d["level"], d["atr"]
    if d.get("depth") is None or not atr:
        return ""
    x = (k["h"] - lv) if d["side"] == "tepe" else (lv - k["l"])
    a, b = (k["h"], lv) if d["side"] == "tepe" else (lv, k["l"])
    nd = max(len(str(v).split(".")[1]) if "." in str(v) else 0 for v in (a, b))
    xs = _dec(x, nd)
    r = float(xs) / atr
    dep = float(d["depth"])
    if abs(r - dep) > 0.006:
        return ""
    ad = "tepeyi aşma" if d["side"] == "tepe" else "dibi delme"
    return f"Hesap: {ad} {_dec(a)} − {_dec(b)} = {xs}; {xs} / {_dec(atr)} ≈ {_dec(dep, 3)} ATR. "


def _hesap_ucret(r: dict) -> str:
    fee = float(r["fee"])
    cost = fee / 0.001
    if not r["filled"] or abs(r["filled"] * float(r["avg"]) - cost) > max(0.01, cost * 1e-4):
        return ""
    return f" Hesap: {r['filled']} × {_dec(float(r['avg']))} ≈ {_dec(cost, 4)} USDT tutar; ücret binde 1: {_dec(cost, 4)} × 0.001 ≈ {_dec(fee)}."


def _order_row(coin: str, o: dict, bids: list, asks: list, r: dict) -> tuple[str | None, str, str]:
    ctx = _fit([f"{coin} defteri.", _book(bids, asks), _order(o)])
    if not ctx or "Emir:" not in ctx:
        return None, "", ""
    a = f"Emir {STATUS_TR[r['status']]}. {r['reason']}"
    if r["filled"]:
        a += f" Dolan {r['filled']} adet, ortalama fiyat {r['avg']}, fiyat alan ücreti {r['fee']} USDT." + _hesap_ucret(r)
    return ctx, "Bu emrin sonucu ne olur?", a


def lesson_rows(town: dict, rng: random.Random) -> list[dict]:
    out: list[dict] = []
    for x in town.get("borsa", []):
        if x["type"] == "order":
            if rng.random() < 0.12:
                ctx, q, a = _order_row(x["coin"], x["order"], x["bids"], x["asks"], x["result"])
                if ctx:
                    out.append(_row(ctx, q, a, "borsa-emir"))
            continue
        for qq in x["questions"]:
            if rng.random() > 0.35:  # kasaba başına ~200 satır; 30 kasabada aile payını build() sınırlar
                continue
            ctx, q, a = _ctx_q(qq)
            if not ctx:
                continue
            out.append(_row(ctx, q, a, f"borsa-{qq['topic']}"))
            # Öğretmen gibi denetim: öğrencinin cevabı doğru mu? (yanlışsa doğrusunu gerekçesiyle söyler)
            wrong = [s for s in qq["answers"] if not s["correct"]]
            if wrong and rng.random() < 0.5 and qq["topic"] in LABELS:
                s = wrong[0]
                lab = LABELS[qq["topic"]]
                given, right = lab.get(s["given"], s["given"]), lab.get(qq["answer"], qq["answer"])
                ctx2 = _fit([ctx, f"Öğrencinin cevabı: {given}."])
                if ctx2 and "Öğrencinin cevabı" in ctx2:
                    # ilk cümle etiketin kendisi; tekrar yazılmaz. Hacimde ilk cümle hesaptır ("v / ort ≈ oran"), kalır.
                    why = a if qq["topic"] == "hacim" else (a.split(". ", 1)[1] if ". " in a else a)
                    out.append(_row(ctx2, "Öğrencinin cevabı doğru mu?",
                                    f"Hayır, doğrusu: {right}. {why}", "borsa-denetim"))
    return out


# ------------------------------------------------------------------ terimler (sabit sözlük)
# Kripto ve emir terimleri. Bilgi satırı tanımı verir, soru onu kendi sözleriyle açıklatır. Tanımlar genel bilgidir;
# belirli bir borsanın kuralı/ücreti iddia edilmez.
TERMS: list[tuple[str, str]] = [
    ("Emir defteri (order book)", "bir varlık için bekleyen alış ve satış emirlerinin fiyat kademelerine göre listesidir; üstte en ucuz satışlar, altta en pahalı alışlar durur."),
    ("Makas (spread)", "en iyi satış fiyatı ile en iyi alış fiyatı arasındaki farktır; dar makas likit, geniş makas sığ piyasa demektir."),
    ("Likidite", "bir varlığın fiyatı fazla oynatmadan alınıp satılabilmesidir; defterde çok miktar ve dar makas yüksek likidite gösterir."),
    ("Kayma (slippage)", "emrin beklenen fiyattan farklı, genellikle daha kötü fiyattan dolmasıdır; büyük piyasa emri birden çok kademeyi yiyince olur."),
    ("Piyasa emri (market)", "fiyat belirtmeden, defterdeki en iyi fiyatlardan hemen dolması istenen emirdir; hız sağlar, fiyat garantisi vermez."),
    ("Limit emir", "en kötü kabul edilen fiyatı belirten emirdir; alışta bu fiyattan pahalıya, satışta bu fiyattan ucuza dolmaz."),
    ("GTC (Good Till Cancelled)", "iptal edilene kadar geçerli emirdir; hemen dolmayan kısmı defterde bekler."),
    ("IOC (Immediate or Cancel)", "hemen ya da iptal emridir; o anda dolabilen kısmı dolar, kalanı hemen iptal edilir."),
    ("FOK (Fill or Kill)", "ya hepsi ya hiç emridir; tamamı o anda dolmuyorsa hiç dolmadan iptal edilir."),
    ("Post-only", "yalnız deftere yazılmak isteyen limit emir bayrağıdır; anında eşleşip fiyat alan olacaksa borsa emri reddeder."),
    ("Reduce-only", "vadeli işlemde yalnız mevcut pozisyonu küçültebilen emir bayrağıdır; pozisyonu büyütemez ya da ters çeviremez."),
    ("Fiyat yapan (maker)", "defterde bekleyen emriyle piyasaya likidite ekleyen taraftır; çoğu borsada ücreti daha düşüktür."),
    ("Fiyat alan (taker)", "defterde bekleyen bir emri hemen eşleştirerek likidite çeken taraftır; piyasa emri her zaman fiyat alandır."),
    ("Kısmen dolmuş emir (partially filled)", "istenen miktarın bir bölümü eşleşmiş, kalanı ya beklemede ya iptal edilmiş emirdir."),
    ("Zararı durdur (stop-loss)", "fiyat belirlenen seviyeye gelince zararı sınırlamak için tetiklenen emirdir."),
    ("Kâr al (take-profit)", "fiyat hedefe gelince kârı kilitlemek için tetiklenen emirdir."),
    ("Stop-limit", "tetik fiyatına gelince limit emir açan emirdir; tetiklense bile limit fiyatı uygun değilse dolmayabilir."),
    ("OCO (One Cancels the Other)", "birbirine bağlı iki emirdir; biri dolunca diğeri otomatik iptal edilir, sık kullanımı kâr al ile zararı durdur birlikte."),
    ("Buzdağı emri (iceberg)", "büyük bir emrin defterde yalnız küçük bir parçasının görünmesidir; görünen parça dolunca aynı seviye yeniden dolar."),
    ("Sahte duvar (spoofing)", "defterde büyük görünen ama fiyat yaklaşınca işlem görmeden çekilen emirdir; karşı tarafı ürkütmek içindir."),
    ("Mum (candlestick)", "bir zaman dilimindeki açılış, en yüksek, en düşük ve kapanış fiyatını tek şekilde gösterir; gövde açılış-kapanış, fitil uç fiyatlardır."),
    ("Fitil (gölge)", "mum gövdesinin dışında kalan, dönemin en yüksek ya da en düşük fiyatına uzanan ince çizgidir."),
    ("Destek", "fiyatın düşerken alıcı bulduğu, daha önce dönüş yaptığı seviyedir."),
    ("Direnç", "fiyatın yükselirken satıcı bulduğu, daha önce geri döndüğü seviyedir."),
    ("Kapanışla kırılım", "fiyatın bir seviyeyi mumun kapanışıyla geçmesidir; fitille geçip geri dönmek kırılım sayılmaz."),
    ("Likidite süpürmesi (liquidity sweep)", "fiyatın fitille son dibin altına (ya da tepenin üstüne) inip kapanışla geri dönmesidir; oradaki zararı-durdur emirleri toplanmış olur."),
    ("RSI (Göreceli Güç Endeksi)", "son dönemdeki kazançların kayıplara oranından 0-100 arası hesaplanan momentum ölçüsüdür; yüksek değer aşırı alım, düşük değer aşırı satım işaretidir."),
    ("EMA (Üssel Hareketli Ortalama)", "son fiyatlara daha çok ağırlık veren hareketli ortalamadır; fiyatın EMA'ların üstünde ve EMA'ların sıralı olması eğilimi gösterir."),
    ("MACD", "iki üssel ortalamanın farkı ve onun sinyal çizgisiyle momentumun yönünü ve değişimini gösteren göstergedir."),
    ("ATR (Ortalama Gerçek Aralık)", "mumların ortalama oynama genişliğidir; hedef ve zararı durdur mesafesini oynaklığa göre ayarlamakta kullanılır."),
    ("Bollinger bantları", "hareketli ortalamanın etrafına standart sapma kadar çizilen bantlardır; bantların daralması sıkışmayı gösterir."),
    ("VWAP", "hacim ağırlıklı ortalama fiyattır; işlemlerin çoğunun hangi fiyatta yapıldığını gösterir."),
    ("Hacim (volume)", "bir dönemde el değiştiren miktardır; hacimli hareket hacimsiz hareketten daha güvenilirdir."),
    ("Spot işlem", "varlığın kendisinin hemen alınıp satıldığı işlemdir; kaldıraç yoktur, en fazla yatırılan para kaybedilir."),
    ("Vadeli işlem (futures)", "varlığın kendisi yerine fiyatı üzerine yapılan sözleşmedir; kaldıraçla kullanılabilir ve yatırılandan hızlı kayıp mümkündür."),
    ("Uzun pozisyon (long)", "fiyatın yükseleceği beklentisiyle açılan pozisyondur."),
    ("Kısa pozisyon (short)", "fiyatın düşeceği beklentisiyle açılan pozisyondur; vadeli işlemde yapılır."),
    ("Kaldıraç (leverage)", "teminatın katları büyüklüğünde pozisyon açmaktır; kârı da zararı da aynı oranda büyütür."),
    ("Tasfiye (liquidation)", "kaldıraçlı pozisyonda teminat zararı karşılayamaz hâle gelince borsanın pozisyonu zorla kapatmasıdır."),
    ("Fonlama oranı (funding rate)", "sürekli vadeli sözleşmelerde uzun ve kısa pozisyonlar arasında belli aralıklarla ödenen ücrettir; fiyatı spota yakın tutar."),
    ("Açık pozisyon (open interest)", "vadeli piyasada henüz kapanmamış sözleşmelerin toplamıdır."),
    ("Stabil coin", "değeri bir itibari paraya (çoğunlukla ABD doları) sabitlenmeye çalışılan kripto paradır; USDT ve USDC örnektir."),
    ("Piyasa değeri (market cap)", "dolaşımdaki arz ile fiyatın çarpımıdır; coinin büyüklüğünü gösterir."),
    ("Balina", "piyasayı tek başına oynatabilecek kadar büyük varlığı olan yatırımcıdır."),
    ("FOMO", "fırsatı kaçırma korkusuyla düşünmeden alım yapmaktır; genellikle tepeye yakın alım getirir."),
    ("FUD", "korku, belirsizlik ve şüphe yaymaktır; fiyatı düşürmek için yayılan olumsuz söylentiler olabilir."),
    ("ATH (All Time High)", "bir varlığın gördüğü en yüksek fiyattır."),
    ("Pompala-boşalt (pump and dump)", "fiyatı topluca ve yapay biçimde şişirip tepede satarak geç gelenleri zararda bırakma düzenidir."),
    ("Çapraz defter", "en iyi alışın en iyi satışa eşit ya da yüksek göründüğü defter görüntüsüdür; gerçek piyasada kalıcı olamaz, bozuk ya da bayat veridir."),
    ("Emir durumu NEW / FILLED / CANCELED / REJECTED / EXPIRED", "yeni kabul edildi, tamamen doldu, iptal edildi, reddedildi ve süresi doldu anlamına gelen emir durumlarıdır."),
]


def term_rows(rng: random.Random, n: int) -> list[dict]:
    out = []
    for term, desc in rng.sample(TERMS, min(n, len(TERMS))):
        ctx = _fit([f"{term}: {desc}"])
        if not ctx or not ctx.endswith("."):
            continue
        short = term.split(" (")[0]
        out.append(_row(ctx, f"{short} ne demek?", f"{short}, {desc[0].lower() + desc[1:]}", "borsa-terim"))
    return out


# ------------------------------------------------------------------ anlık okuma (2026-12-19, O8 karnesi + sahibin uyarısı)
# Sahip: "kripto borsasında her şey değişkendir, sabit bir okuma yapılamaz". Karnede model sayıyı Bilgi'den değil
# alışkanlıktan yazıyordu (her mumda "Doji", her emirde "iptal", 166.68 yerine 166.98). Bu satırlar iki şey öğretir:
#  - değişti: aynı coinin iki okuması; cevap YALNIZ son okumadan, öncekinin artık geçmediği söylenir
#  - eski:    okuma saati ile şimdiki saat arasında mum kapanmışsa değer uydurulmaz; EK BOT'tan taze okuma istenir
# Tür "borsa-anlik-oku": aile borsa (EK BOT), Sınav Salonu "-oku" türlerini sınava koymaz.
ANLIK_Q = {"rsi": "RSI ne söylüyor?", "ema": "EMA'lara göre eğilim ne?", "hacim": "Hacim bu hareketi destekliyor mu?",
           "yapi": "Piyasa yapısı ne söylüyor?"}
ANLIK_SOR = ["{q} Son duruma göre söyle.", "Şimdi bakınca {lq}", "{q} En son okumaya göre.", "Güncel hâliyle {lq}"]
DEGISKEN = "Kripto fiyatı sürekli değişir; okuma yalnız kendi mumu için geçerlidir."


def _label(t: str, q: dict) -> str:
    lab = LABELS[t].get(q["answer"], q["answer"]) if t in LABELS else str(q["answer"])
    return lab.replace("I", "ı").replace("İ", "i").lower() if lab.isupper() else lab


def anlik_rows(town: dict, rng: random.Random, n: int = 6) -> list[dict]:
    by: dict[tuple, list[dict]] = {}
    for x in town.get("borsa", []):
        for qq in x.get("questions", []):
            if qq["topic"] in ANLIK_Q:
                by.setdefault((qq["topic"], qq["coin"]), []).append(qq)
    out: list[dict] = []
    keys = sorted(by)
    rng.shuffle(keys)
    for key in keys:
        if len(out) >= n:
            break
        t, coin = key
        qs = by[key]
        h = rng.randint(9, 20)
        if len(qs) >= 2:  # değişti: aynı coinin iki ayrı okuması
            q1, q2 = rng.sample(qs, 2)
            c1, _, _ = _ctx_q(q1)
            c2, _, a2 = _ctx_q(q2)
            if not c1 or not c2 or _label(t, q1) == _label(t, q2):
                continue
            ctx = _fit([f"Saat {h}:00 okuması: {c1}", f"Saat {h + 1}:00 okuması: {c2}"])
            if not ctx or f"{h + 1}:00 okuması" not in ctx:
                continue
            body = a2.replace(" " + NOTE, "").strip()
            soru = rng.choice(ANLIK_SOR)
            a = (f"Son okuma saat {h + 1}:00: {body} Saat {h}:00'te {_label(t, q1)} görünüyordu; o okuma artık geçerli değil. "
                 f"{DEGISKEN} {NOTE}")
            out.append(_row(ctx, soru.format(q=ANLIK_Q[t], lq=ANLIK_Q[t][:1].lower() + ANLIK_Q[t][1:]), a, "borsa-anlik-oku"))
        else:  # eski: okumadan bu yana mumlar kapandı
            c1, _, _ = _ctx_q(qs[0])
            gap = rng.choice([2, 3, 5])
            m = rng.choice([0, 15, 40])
            ctx = _fit([f"Okuma saati {h}:00, şimdi saat {h + gap}:{m:02d}.", c1 or ""])
            if not c1 or not ctx or "Okuma saati" not in ctx or len(ctx) < 40:
                continue
            fark = f"{gap} saat" + (f" {m} dakika" if m else "")
            a = (f"Elimdeki okuma {fark} önceki; o arada saatlik {gap} mum kapandı. {DEGISKEN} O saatte "
                 f"{_label(t, qs[0])} görünüyordu ama bunu şimdiki durum diye söylemem, sayı da uydurmam. "
                 f"EK BOT'tan taze okuma alalım, ona göre söylerim. {NOTE}")
            out.append(_row(ctx, rng.choice(["Şu an durum ne?", "Şimdi ne diyor?", "Güncel durumu söyler misin?"]), a,
                            "borsa-anlik-oku"))
    return out


def borsa_rows(town: dict, rng: random.Random) -> list[dict]:
    # anlık okuma kendi tohumundan: ortak akış tüketilmez, diğer satırlar kaymaz
    return lesson_rows(town, rng) + term_rows(rng, 8) + anlik_rows(town, random.Random(f"{town.get('name', '')}-anlik"))
