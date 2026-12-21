"""Sinyal defteri ve isabet ölçümü.

Bot tahmin üretir; defter bu tahminin ne olduğunu yazar ve
sonradan gerçekleşen fiyatla karşılaştırır:

  tuttu        -> hedef bölgesine, senaryo sınırından önce değdi
  tutmadı      -> önce senaryo sınırına değdi
  süresi doldu -> vade bitti, ikisi de olmadı

Böylece "bot ne kadar isabetli" sorusu tahmine değil ölçüme
dayanır. Olasılık kovaları ile gerçekleşen oran karşılaştırılır
(kalibrasyon); model yapay zekâ değil, sayım ve oran.

Bu dosya `web/engine/journal.js` ile aynı davranışı verir.
Uygulama defteri telefonun kendi deposunda, sunucu ise
`data/journal.json` içinde tutar; karar veren kod ikisinde de
aynıdır.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from pathlib import Path

from config import (
    HORIZON_ORDER,
    INTERVAL_MINUTES,
    JOURNAL_MAX_ENTRIES,
    JOURNAL_MAX_EVALUATIONS,
    JOURNAL_PATH,
    JOURNAL_RECENT,
    JOURNAL_TIMELINE,
)

OPEN = "open"
HIT = "hit"
MISS = "miss"
EXPIRED = "expired"


def interval_ms(interval: str) -> int:
    """Bir mumun milisaniye cinsinden uzunluğu."""

    return INTERVAL_MINUTES.get(interval, 15) * 60_000


def bucket_of(probability: float) -> str:
    """Olasılığı kalibrasyon kovasına yerleştirir."""

    if probability >= 80:
        return "80-95"
    if probability >= 65:
        return "65-80"
    if probability >= 50:
        return "50-65"
    if probability >= 35:
        return "35-50"

    return "0-35"


def build_entries(detail: dict, now: int) -> list[dict]:
    """Bir analiz sonucundan defter kayıtları üretir.

    Saf fonksiyon: depoya bakmaz, yalnızca kaydın nasıl
    görüneceğini söyler. Hangisinin yazılacağına `record` karar
    verir.
    """

    if not detail or not detail.get("forecast"):
        return []

    forecast = detail["forecast"]
    horizons = forecast.get("horizons") or {}

    entries: list[dict] = []

    for key in HORIZON_ORDER:
        horizon = horizons.get(key)

        if not horizon or horizon.get("error"):
            continue

        targets = horizon.get("primary_targets") or []

        if not targets:
            continue

        target = targets[0]
        rules = detail.get("rules") or None

        # Giriş bölgesi kayda da girer.
        #
        # Defter şimdiye kadar yalnızca "tuttu" diyordu; hangi
        # fiyattan girilseydi tutacağı yazmıyordu. Sonucu
        # sağlaması olmayan bir karne, karne değildir: giriş
        # bölgesi ile çıkış fiyatı yan yana durunca kayıt tek
        # başına doğrulanabilir hâle gelir.
        zone = horizon.get("entry_zone") or {}

        entries.append({
            "id": f"{detail['symbol']}:{key}:{now}",
            "symbol": detail["symbol"],
            "base_asset": detail.get("base_asset", ""),
            "horizon": key,
            "horizon_title": horizon.get("title", ""),
            "interval": horizon.get("interval", ""),
            "direction": horizon.get("primary_direction", ""),
            "price": horizon.get("price", 0),
            "target": target.get("price", 0),
            "target_zone_low": target.get("zone_low", 0),
            "target_zone_high": target.get("zone_high", 0),
            "entry_low": zone.get("low", 0),
            "entry_high": zone.get("high", 0),
            "probability": target.get("probability", 0),
            "confidence": horizon.get("confidence", 0),
            "invalidation": (horizon.get("invalidation") or {}).get(
                "price",
                0,
            ),
            "rule_action": (
                rules["verdict"]["action"] if rules else ""
            ),
            "rule_score": rules["score"] if rules else 0,
            "created_at": now,
            "deadline": now
            + interval_ms(horizon.get("interval", ""))
            * horizon.get("horizon_candles", 0),
            "status": OPEN,
            "resolved_at": 0,
            "outcome_price": 0,
            # Sonucun nedeni ve kanıtlanabilirliği kayda girer;
            # ekran "tutmadı" derken neyin kapattığını da söyler.
            "outcome_reason": "",
            "outcome_unproven": False,
            # Hangi ölçüm kuralıyla kapandığı kayda yazılır.
            "rule_version": RULE_VERSION,
            "entered": False,
            "notified_at": 0,
            "checked_at": 0,
        })

    return entries


def was_enterable(entry: dict) -> bool:
    """Bu işleme girilebilir miydi?

    İki yoldan biri yeter: sinyal doğduğu anda fiyat zaten giriş
    bölgesindeydi (bölge fiyatın etrafına kurulur), ya da
    sonrasındaki bir mum bölgeye uğradı.

    Okuma anında hesaplanır, kayda yazılan bayrağa mahkûm
    değildir. Sebep: `evaluate` yalnızca **açık** kayıtlara bakar;
    bir kayıt kapandıktan sonra bayrağı bir daha güncellenmez. Bu
    düzeltme yazılmadan önce kapanmış kayıtlar "girilemedi" diye
    donmuştu ve karne yanlış konuşmaya devam ederdi. İkisi de
    kaydın kendi alanlarından okunur; tahmin değil, aritmetik.
    """

    return bool(entry.get("entered")) or price_in_zone(entry)


def price_in_zone(entry: dict) -> bool:
    """Kaydın üretildiği fiyat giriş bölgesinin içinde miydi?

    Tahmin değil kayıt: `price` ile `entry_low`/`entry_high`
    kaydın kendisinde yazılıdır, sonradan yeniden hesaplanmaz.
    """

    low = entry.get("entry_low") or 0
    high = entry.get("entry_high") or 0
    price = entry.get("price") or 0

    if high <= low or price <= 0:
        return False

    return low <= price <= high


def touches_entry(entry: dict, candle: dict) -> bool:
    """Mum, giriş bölgesinin içine girdi mi?"""

    low = entry.get("entry_low") or 0
    high = entry.get("entry_high") or 0

    if high <= low:
        return False

    # Mumun aralığı bölgeyle kesişiyorsa fiyat oradan geçmiştir.
    return candle["low"] <= high and candle["high"] >= low


# Ölçüm kuralının sürümü.
#
# Vade sonrası temas artık sayılmıyor (bkz. `resolve`). Eski
# kuralla kapanmış kayıtlar silinmez; `rule_version` ile
# işaretlenir ve yeterli mum geçmişi bulunabilirse yeniden
# ölçülür. Bulunamazsa kayıt "doğrulanamadı" diye durur —
# ölçülmemiş bir sonucu ölçülmüş gibi göstermek, yanlış sonucu
# göstermekten daha kötüdür.
RULE_VERSION = 2

# Sonucun **nedeni**. Ekran "tutmadı" derken hangi olayın
# kapattığını da söyleyebilsin diye kaydın içinde durur.
REASON_TARGET = "hedef"
REASON_INVALIDATION = "stop"
REASON_BOTH = "ayni_mum"
REASON_DEADLINE = "vade"
REASON_DEADLINE_NO_DATA = "vade_veri_yok"
REASON_DEADLINE_BOUNDARY = "vade_siniri"
REASON_LEGACY_UNVERIFIED = "eski_kural_dogrulanamadi"


def in_window(entry: dict, candle: dict) -> bool:
    """Mum, tahminin geçerli zaman aralığının **tamamen** içinde mi?

    İki sınır da dışarıda bırakılır ve ikisinin de sebebi aynı:
    OHLC bir mumun içindeki **olay sırasını kanıtlamaz**.

    Baştaki sınır: tahmin bir mumun ortasında doğar. O mumun
    yükseği tahminden önce de sonra da görülmüş olabilir; mum
    `open_time >= created_at` koşuluyla elenir.

    Sondaki sınır: vade de bir mumun ortasında biter. Vadeyi
    kesen mumun hedefe değmesi, vade **dolmadan** değdiğini
    göstermez. Eskiden bu mum — ve ondan sonraki bütün mumlar —
    sayılıyordu: vadesi çoktan dolmuş bir tahmin, günler sonra
    hedefe değdiği için "tuttu" yazılabiliyordu. Artık yalnızca
    `close_time <= deadline` olan mumlar sayılır.
    """

    return (
        candle["open_time"] >= entry["created_at"]
        and candle["close_time"] <= entry["deadline"]
    )


def covers_window(entry: dict, candles: list[dict]) -> bool:
    """Eldeki mumlar tahminin aralığını baştan kapsıyor mu?

    Yeniden ölçüm ancak geçmiş yeterliyse yapılabilir. İlk mum
    tahminin doğduğu andan **sonra** başlıyorsa aradaki hareket
    görülmüyordur ve "hedefe değmedi" demek bir ölçüm değil,
    veri eksikliğidir. Eksik mum geçmişi tam ölçülmüş sonuç gibi
    kabul edilmez.
    """

    if not candles:
        return False

    first = min(candle["open_time"] for candle in candles)

    # Tahmin bir mumun ortasında doğar; o mumun başlangıcı
    # `created_at`ten önce olabilir. Bir mum payı tolerans.
    return first <= entry["created_at"] + interval_ms(
        entry.get("interval", "")
    )


def resolve(entry: dict, candles: list[dict], now: int) -> dict:
    """Tek bir kaydın sonucunu mumlardan çıkarır. Saf fonksiyon.

    Değerlendirme tahminin geçerli aralığıyla sınırlıdır
    (`in_window`): vade sonrasındaki temas sayılmaz, süre dolumu
    çıkışı vade sonrasındaki mumdan alınmaz.

    Sonuçla birlikte **giriş bölgesine değildi mi** de döner.
    Fiyat bölgeye hiç uğramadan hedefe giderse tahmin doğrudur
    ama o işleme girilemezdi; ikisini ayırmayan bir karne,
    gerçekte alınamayan sinyalleri de başarı sayar.

    `unproven`, sonucun eldeki veriyle kanıtlanamadığını söyler:
    mum geçmişi eksik ya da olay tam vade sınırındaki muma
    düşüyor. Ölçülmemiş bir sonuç ölçülmüş gibi gösterilmez.
    """

    supplied = [
        candle
        for candle in (candles or [])
        if candle["open_time"] >= entry["created_at"]
    ]

    relevant = [candle for candle in supplied if in_window(entry, candle)]

    # Vade sınırını kesen mum: içinde hedefe ya da stopa değmiş
    # olabilir ama vadeden önce mi sonra mı olduğu bilinemez.
    straddling = [
        candle
        for candle in supplied
        if candle["open_time"] <= entry["deadline"]
        and candle["close_time"] > entry["deadline"]
    ]

    up = entry["direction"] == "up"

    def reached(candle: dict) -> bool:
        return (
            candle["high"] >= entry["target"]
            if up
            else candle["low"] <= entry["target"]
        )

    def broke(candle: dict) -> bool:
        return (
            candle["low"] <= entry["invalidation"]
            if up
            else candle["high"] >= entry["invalidation"]
        )

    # Sinyal doğduğu an zaten girilebilirdi.
    #
    # Giriş bölgesi fiyatın **etrafına** kurulur
    # (`build_entry_zone`): yukarı senaryoda fiyatın biraz altına,
    # aşağı senaryoda biraz üstüne uzanır ama her iki durumda da
    # fiyatı içine alır. Yani sinyalin üretildiği anda o işleme
    # girmek mümkündü.
    entered = price_in_zone(entry)

    def result(
        status: str,
        at: int,
        price: float,
        reason: str,
        unproven: bool = False,
    ) -> dict:
        return {
            "status": status,
            "at": at,
            "price": price,
            "entered": entered,
            "reason": reason,
            "unproven": unproven,
        }

    for candle in relevant:
        reached_target = reached(candle)
        broke_invalidation = broke(candle)

        # Aynı mumda ikisi de olduysa, hangisinin önce olduğu
        # bilinemez; temkinli davranıp tutmadı sayılır. Politika
        # iki motorda da aynıdır ve nedeni kayda yazılır.
        if broke_invalidation:
            return result(
                MISS,
                candle["close_time"],
                entry["invalidation"],
                REASON_BOTH if reached_target else REASON_INVALIDATION,
            )

        if reached_target:
            # Hedefe değen mumda giriş de olmuş olabilir ama
            # sırası bilinemez: temkinli taraf "girilemedi"dir.
            return result(
                HIT,
                candle["close_time"],
                entry["target"],
                REASON_TARGET,
            )

        if not entered and touches_entry(entry, candle):
            entered = True

    if now > entry["deadline"]:
        # Vade sınırındaki mum bir seviyeye değdiyse sonuç
        # eldeki veriyle kanıtlanamaz: işaretlenir.
        boundary = any(
            reached(candle) or broke(candle) for candle in straddling
        )

        if not relevant:
            return result(
                EXPIRED,
                entry["deadline"],
                0,
                REASON_DEADLINE_NO_DATA,
                unproven=True,
            )

        return result(
            EXPIRED,
            entry["deadline"],
            relevant[-1]["close"],
            REASON_DEADLINE_BOUNDARY if boundary else REASON_DEADLINE,
            unproven=boundary,
        )

    return result(OPEN, 0, 0, "")


# Botun "işte sinyal" dediği kural kararları. Diğerleri
# (BEKLE, UZAK DUR) tahmin değil, okumadır.
SIGNAL_ACTIONS = ("ALIM İZLENEBİLİR", "SATIŞ BASKISI")


def is_signal(entry: dict) -> bool:
    """Kayıt botun sinyali mi, yoksa yalnızca bir okuma mı?

    Defter, kullanıcı bir coini her açtığında üç kayıt yazar —
    kurallar "BEKLE" ya da "UZAK DUR" dese bile. Karne bunları
    sinyalmiş gibi sayınca "botun isabeti" ölçülmüş olmuyor;
    "her ekrana bakışta ne olurdu" ölçülmüş oluyor.

    Kayıt atılmaz: veri değerlidir ve coin piyasasında veri
    beklemek en pahalı hatadır. Yalnızca ayrılır — karne ikisini
    ayrı gösterir.
    """

    return entry.get("rule_action", "") in SIGNAL_ACTIONS


def wilson_interval(hits: int, total: int) -> tuple[float, float]:
    """Oranın gerçekte nerede olabileceği (%95 Wilson aralığı).

    Bir tahminden çıkan "%100" karneyi olduğundan iyi gösterir —
    ama oranı **saklamak** da doğru değil: çok değişkenli bir
    piyasada veri birikmesini beklemek en pahalı hatadır, karar o
    arada verilir.

    Çözüm beklemek değil, belirsizliği yazmak: 1/1 için oran %100
    ama aralık %21–%100'dür. Sayı hemen görünür, ne kadar
    güvenilir olduğu da yanında durur.

    Wilson aralığı küçük örneklemde normal yaklaşımdan doğrudur
    ve 0 ile 1'in dışına taşmaz.
    """

    if total <= 0:
        return (0.0, 100.0)

    z = 1.96
    phat = hits / total

    denominator = 1 + z * z / total
    center = (phat + z * z / (2 * total)) / denominator

    spread = (
        z
        * math.sqrt(
            phat * (1 - phat) / total + z * z / (4 * total * total)
        )
        / denominator
    )

    low = max(0.0, center - spread) * 100
    high = min(1.0, center + spread) * 100

    return (round(low, 1), round(high, 1))


def record_return(entry: dict) -> float | None:
    """Bir kaydın yüzde getirisi.

    Ölçü **giriş bölgesinin ortasıdır**: bölgenin en iyi ucundan
    ölçmek karneyi kendi lehine çevirirdi. Çıkış, kaydı kapatan
    fiyattır — hedef, geçersizleme ya da süre dolduysa son
    kapanış. Yani sayı "her sinyale bölgenin ortasından girip
    hedefte ya da sınırda çıksaydım" sorusunun cevabıdır.
    """

    exit_price = entry.get("outcome_price") or 0

    if exit_price <= 0:
        return None

    low = entry.get("entry_low") or 0
    high = entry.get("entry_high") or 0

    mid = (low + high) / 2 if high > low else (entry.get("price") or 0)

    if mid <= 0:
        return None

    change = (exit_price - mid) / mid * 100

    return change if entry.get("direction") == "up" else -change


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def expectancy(signals: list[dict]) -> dict:
    """Varsayımsal ortalama getiri ve belirsizliği.

    İsabet oranı tek başına yanıltır: %42 tutturan bir bot, ödülü
    riskinden büyükse kazandırır. Ekranda yalnızca oran durursa
    kullanıcı her bakışında yanlış sonuç çıkarır.

    Birim **tahmindir**, kayıt değil — başlıktaki oranla aynı
    birim. Bir tahminin getirisi kayıtlarının ortalamasıdır: üç
    vade aynı okumadan doğar, üçüne birden girmek tek karardır.

    Getirisi ölçülemeyen tahmin **sıfır sayılmaz**, dışarıda
    bırakılır; kaç tahminin kapsandığı `count` ile `total`
    arasındaki farktan okunur.

    Bölüşüm üç parçalıdır — artı, eksi ve **tam sıfır**. Sıfır
    getiriler kendi paylarında durur ve ortalamaya sıfır katkı
    verir, böylece özdeşlik kesindir:

        ortalama = artı payı × artı ortalaması
                 + eksi payı × eksi ortalaması

    Sıfırları "kaybettiren" tarafa saymak da tutarlı bir seçim
    olurdu ama ekranda "kaybettiren %40" yazıp o tahminlerin
    hiçbirinin kaybettirmediği bir tabloya yol açıyordu.

    Sayılar burada **yuvarlanmaz**; oranlar adetlerden okunsun
    diye `wins`/`losses`/`zeros` da döner. Yuvarlama yalnızca
    gösterimde yapılır.

    Aralık ortalamanın standart hatasından gelir ve **en az iki
    örnek** ister. Tek örnekte standart hata tanımsızdır; eskiden
    sıfır kabul ediliyor, `low == high == ortalama` çıkıyor ve
    tek bir kayıt "aralık sıfırın bir tarafında" diye kesinlik
    iddiasına dönüşüyordu.
    """

    values = [
        signal["return_percent"]
        for signal in signals
        if signal.get("return_percent") is not None
    ]

    empty = {
        "count": 0,
        "total": len(signals),
        "average": None,
        "low": None,
        "high": None,
        "wins": 0,
        "losses": 0,
        "zeros": 0,
        "win_rate": None,
        "loss_rate": None,
        "zero_rate": None,
        "average_win": None,
        "average_loss": None,
        "sign_clear": False,
    }

    if not values:
        return empty

    average = mean(values)

    wins = [value for value in values if value > 0]
    losses = [value for value in values if value < 0]
    zeros = [value for value in values if value == 0]

    # Aralık iki örnekten önce kurulamaz.
    if len(values) > 1:
        variance = sum(
            (value - average) ** 2 for value in values
        ) / (len(values) - 1)

        error = math.sqrt(variance / len(values))

        low: float | None = average - 1.96 * error
        high: float | None = average + 1.96 * error

        # Aralık sıfırın bir tarafına düşmediyse işaret bile
        # ayrışmamıştır; renk ancak o zaman verilir.
        sign_clear = bool(low > 0 or high < 0)
    else:
        low = None
        high = None
        sign_clear = False

    total = len(values)

    return {
        "count": total,
        # Kapsam: kaç tahminin getirisi ölçülebildi.
        "total": len(signals),
        "average": average,
        "low": low,
        "high": high,
        "wins": len(wins),
        "losses": len(losses),
        "zeros": len(zeros),
        # Bölüşüm **getirinin işaretine** göredir, kaydın "tuttu /
        # tutmadı" durumuna göre değil. İkisi aynı şey değildir:
        # bir tahmin çoğunlukla tutmasa da getirisi artıda
        # kapanabilir (bir kayıt büyük kazanır, ikisi az kaybeder).
        "win_rate": len(wins) / total * 100,
        "loss_rate": len(losses) / total * 100,
        "zero_rate": len(zeros) / total * 100,
        "average_win": mean(wins) if wins else None,
        "average_loss": mean(losses) if losses else None,
        "sign_clear": sign_clear,
    }


# Bir kaydın sonucunun **ne kadar kanıtlanmış** olduğu.
#
# Üç ayrı durum, üç ayrı nedenle:
#
#   VERIFIED  — güncel ölçüm kuralıyla, yeterli mumla ölçüldü.
#   LEGACY    — eski ölçüm kuralıyla kapanmış; yeterli mum
#               geçmişi bulundukça yeniden ölçülecek.
#   UNPROVEN  — sonucu eldeki mum verisiyle kanıtlanamıyor
#               (eksik geçmiş ya da tam vade sınırındaki temas).
#
# Bunları tek bir "kapandı" kovasına atmak, ölçülemeyen bir
# sonucu ölçülmüş gibi gösterir. Kayıt **silinmez**: veri
# değerlidir ve ayrı bir süzgeçte erişilebilir kalır. Ama ana
# isabet ve getiri hesabına yalnızca VERIFIED girer.
VERIFIED = "verified"
LEGACY = "legacy"
UNPROVEN = "unproven"

# Kötü olan kazanır: karma bir grup sessizce küçültülüp
# kalanlardan başarı üretilmez.
VERIFICATION_ORDER = {VERIFIED: 0, LEGACY: 1, UNPROVEN: 2}


def verification_of(entry: dict) -> str:
    """Tek bir kaydın doğrulama durumu.

    Açık kayıtların sonucu yoktur; çağıran yalnızca kapalı
    kayıtlar için sorar.
    """

    if entry.get("outcome_unproven"):
        return UNPROVEN

    if (entry.get("rule_version") or 1) < RULE_VERSION:
        return LEGACY

    return VERIFIED


def group_verification(closed: list[dict]) -> str:
    """Grubun doğrulama durumu: en kötü kaydınki.

    Bir tahminin üç vadesinden biri doğrulanamıyorsa tahmin
    "doğrulandı" sayılamaz. Doğrulanamayan vadeyi atıp kalan
    ikisinden sonuç üretmek, ölçülemeyen bir şeyi ölçülmüş
    göstermektir.
    """

    if not closed:
        return VERIFIED

    return max(
        (verification_of(item) for item in closed),
        key=lambda name: VERIFICATION_ORDER[name],
    )


def group_signals(entries: list[dict]) -> list[dict]:
    """Aynı anda üretilen kayıtları tek bir tahminde toplar.

    Bir coini analiz etmek üç kayıt üretir (kısa, orta, uzun).
    Üçü de aynı mumları, aynı yönü ve aynı hareketi okur; üçünü
    ayrı saymak bir doğru tahmini üç isabet gibi gösterir ve
    karneyi şişirir. Ölçüm birimi kayıt değil **tahmindir**:
    coin + üretim anı.

    Grup, kayıtlarının tamamı kapanınca sonuçlanır. Sonucu
    **çoğunluk** verir; berabere kalırsa tutmadı sayılır —
    defterin her yerinde olduğu gibi belirsizlikte temkinli
    taraf kazanır. Bu yüzden grup sonucu tek bir vadenin hedef
    başarısı **değildir**; tek vadenin oranı için defter o vadeye
    süzülür (ekranda "Kısa/Orta/Uzun" seçimi bunu yapar).

    Gruplar **tam veri** üzerinden kurulmalıdır. Kırpılmış bir
    listede bir grubun üçüncü kaydı dışarıda kalır; kalan ikisi
    kapalıysa grup yanlışlıkla "sonuçlandı" sayılır. Çağıranın
    işi: önce grupla, sonra göstereceğin kadarını kes.
    """

    groups: dict[str, list[dict]] = {}

    for entry in entries:
        key = f"{entry['symbol']}:{entry['created_at']}"
        groups.setdefault(key, []).append(entry)

    signals = []

    for key, group in groups.items():
        closed = [item for item in group if item["status"] != OPEN]

        base = {
            "key": key,
            "symbol": group[0]["symbol"],
            "base_asset": group[0].get("base_asset", ""),
            "created_at": group[0]["created_at"],
            "records": len(group),
            "records_closed": len(closed),
            # Ayrıntı panelini açabilmek için kayıt kimlikleri.
            "ids": [item.get("id", "") for item in group],
            "entered": any(was_enterable(item) for item in group),
            "signal": any(is_signal(item) for item in group),
            # Sonucu eldeki veriyle kanıtlanamayan kayıt varsa
            # tahmin de işaretli kalır.
            "unproven": any(
                item.get("outcome_unproven") for item in group
            ),
            # Üç durumlu doğrulama: karma grup sessizce
            # küçültülmez, durumu açıkça yazılır.
            "verification": group_verification(closed),
            "horizons": sorted(
                {item.get("horizon", "") for item in group}
            ),
        }

        if len(closed) < len(group):
            signals.append({
                **base,
                "status": OPEN,
                "resolved_at": 0,
                "return_percent": None,
            })

            continue

        hits = len([item for item in closed if item["status"] == HIT])
        expired = len(
            [item for item in closed if item["status"] == EXPIRED]
        )

        if hits * 2 > len(closed):
            status = HIT
        elif expired == len(closed):
            status = EXPIRED
        else:
            status = MISS

        # Tahminin getirisi kayıtlarının ortalamasıdır: üç vade
        # aynı okumadan doğar, üçüne birden girmek tek karardır.
        returns = [
            value
            for value in (record_return(item) for item in closed)
            if value is not None
        ]

        signals.append({
            **base,
            "status": status,
            "resolved_at": max(
                (item.get("resolved_at") or 0) for item in closed
            ),
            "return_percent": (mean(returns) if returns else None),
        })

    return signals


def stats(entries: list[dict]) -> dict:
    """Ölçülen isabet: vade, yön ve olasılık kovası bazında."""

    entries = list(entries or [])

    closed_all = [
        entry for entry in entries if entry["status"] != OPEN
    ]

    # Kayıt düzeyinde de ölçü **doğrulanmış** olandır: vadeye
    # göre tablo ve kalibrasyon da buradan beslenir, yoksa
    # ekranın bir yeri doğrulanmış kümeyi, başka bir yeri ham
    # kümeyi sayar ve iki sayı birbirini tutmaz.
    closed = [
        entry
        for entry in closed_all
        if verification_of(entry) == VERIFIED
    ]

    hits = [entry for entry in closed if entry["status"] == HIT]

    # Karnenin başlığı tahmin başınadır, kayıt başına değil.
    signals = group_signals(entries)

    signals_closed_all = [
        signal for signal in signals if signal["status"] != OPEN
    ]

    # Ana isabet ve getiri **yalnızca doğrulanmış** tahminlerden
    # çıkar.
    #
    # Eskiden eski kuralla kapanmış ve sonucu kanıtlanamayan
    # kayıtlar da orana giriyordu: ekran "ölçüldü" diyordu ama
    # ölçüm kanıtlanamıyordu. İki durum da **silinmez** — ayrı
    # süzgeçte durur, sayıları aşağıda yazılır — ama doğrulanmış
    # oranın paydasına girmez. Doğrulanamayan bir kaydı
    # "tutmadı" saymak da, sıfır getirili saymak da, açık kayda
    # çevirmek de aynı hatanın üç ayrı hâlidir.
    signals_closed = [
        signal
        for signal in signals_closed_all
        if signal.get("verification", VERIFIED) == VERIFIED
    ]

    signals_pending = [
        signal
        for signal in signals_closed_all
        if signal.get("verification") == LEGACY
    ]

    signals_unproven = [
        signal
        for signal in signals_closed_all
        if signal.get("verification") == UNPROVEN
    ]

    signal_hits = [
        signal for signal in signals_closed if signal["status"] == HIT
    ]

    # Gerçekten alınabilir sinyaller: fiyat giriş bölgesine
    # uğramadan hedefe gittiyse tahmin doğrudur ama o işleme
    # girilemezdi. İkisini ayırmayan karne, alınamayan sinyalleri
    # de başarı sayar.
    entered = [
        signal for signal in signals_closed if signal["entered"]
    ]

    entered_hits = [
        signal for signal in entered if signal["status"] == HIT
    ]

    flagged = [
        signal for signal in signals_closed if signal["signal"]
    ]

    flagged_hits = [
        signal for signal in flagged if signal["status"] == HIT
    ]

    summary = {
        "total": len(entries),
        "expectancy": expectancy(signals_closed),
        "open": len(entries) - len(closed_all),
        "closed": len(closed),
        # Kapanmış ama henüz doğrulanmamış kayıtlar da sayılır:
        # toplam açıklanabilir kalmalı.
        "resolved_all": len(closed_all),
        "hits": len(hits),
        "misses": len(
            [entry for entry in closed if entry["status"] == MISS]
        ),
        "expired": len(
            [entry for entry in closed if entry["status"] == EXPIRED]
        ),
        "hit_rate": (
            len(hits) / len(closed) * 100 if closed else None
        ),
        "signals": {
            "total": len(signals),
            # Açık = hiç kapanmamış. Doğrulanmayı bekleyenler
            # açık değildir; kendi kovalarında sayılır.
            "open": len(signals) - len(signals_closed_all),
            "closed": len(signals_closed),

            # Doğrulama kovaları: toplam kayıt sayımı bu üçüyle
            # açıklanabilir olmalı, veri görünmez biçimde
            # kaybolmamalı.
            "resolved_all": len(signals_closed_all),
            "pending": len(signals_pending),
            "unproven_signals": len(signals_unproven),
            "hits": len(signal_hits),
            "misses": len([
                signal
                for signal in signals_closed
                if signal["status"] == MISS
            ]),
            "expired": len([
                signal
                for signal in signals_closed
                if signal["status"] == EXPIRED
            ]),
            "hit_rate": (
                len(signal_hits) / len(signals_closed) * 100
                if signals_closed
                else None
            ),

            # Oran beklemeden gösterilir; ne kadar güvenilir
            # olduğu yanında durur.
            "hit_low": wilson_interval(
                len(signal_hits), len(signals_closed)
            )[0],
            "hit_high": wilson_interval(
                len(signal_hits), len(signals_closed)
            )[1],
            "entered": len(entered),
            "entered_hits": len(entered_hits),
            "entered_rate": (
                len(entered_hits) / len(entered) * 100
                if entered
                else None
            ),

            # Botun "işte sinyal" dediği tahminler ayrı ölçülür.
            # Kural "BEKLE" dediğinde de kayıt yazılır (veri
            # değerlidir) ama o kayıt botun isabetini ölçmez.
            "flagged": len(flagged),
            "flagged_hits": len(flagged_hits),
            "flagged_rate": (
                len(flagged_hits) / len(flagged) * 100
                if flagged
                else None
            ),
        },
        "horizons": {},
        "buckets": {},

        # Sonucu eldeki mumlarla kanıtlanamayan kayıtlar
        # (eksik geçmiş ya da tam vade sınırındaki temas) ve eski
        # ölçüm kuralıyla kapanmış kayıtlar ayrıca sayılır:
        # ekran bunları "ölçüldü" diye göstermemeli.
        "unproven": len(
            [
                entry
                for entry in closed_all
                if verification_of(entry) == UNPROVEN
            ]
        ),
        "legacy": len(
            [
                entry
                for entry in closed_all
                if verification_of(entry) == LEGACY
            ]
        ),

        # Zaman şeridi **tam veri** üzerinden gruplanır, sonra
        # kesilir. Tersi — önce kayıtları kesip sonra gruplamak —
        # eksik üçlü gruplar üretiyordu: grubun üçüncü kaydı
        # kırpılmanın dışında kalınca kalan ikisi kapalı sayılıyor
        # ve henüz açık bir tahmin şeritte "tuttu" diye
        # görünebiliyordu. Sıralama gerçek kronolojidir; açık
        # kayıtlar sona taşınmaz.
        "timeline": sorted(
            signals,
            key=lambda signal: signal["created_at"],
        )[-JOURNAL_TIMELINE:],

        # Kayıt listesi. Zaman şeridi artık buradan üretilmiyor,
        # bu yüzden kuyruğun uzunluğu yalnızca listeyi ilgilendirir.
        "recent": sorted(
            entries,
            key=lambda entry: entry["created_at"],
            reverse=True,
        )[:JOURNAL_RECENT],
    }

    for key in HORIZON_ORDER:
        group = [
            entry for entry in closed if entry["horizon"] == key
        ]

        group_hits = [
            entry for entry in group if entry["status"] == HIT
        ]

        summary["horizons"][key] = {
            "closed": len(group),
            "hits": len(group_hits),
            "hit_rate": (
                len(group_hits) / len(group) * 100 if group else None
            ),
        }

    # Kalibrasyon: botun dediği ile gerçekleşen aynı şey mi?
    #
    # İsabet oranı "kaçı tuttu" der; kalibrasyon "bot %76
    # dediğinde gerçekten 100'de 76'sı mı tutuyor" der. İkisi
    # ayrıdır: her tahmine %90 yazıp %60 tutturan bir bot iyi
    # bir isabet oranı gösterebilir, ama ağzından çıkan sayı
    # yalandır — ve kullanıcı pozisyonunu o sayıya göre seçer.
    #
    # Kova birimi kayıttır, çünkü olasılığı söyleyen kayıttır:
    # aynı gruptaki üç vade farklı yüzdeler söyler. Ama aralık
    # kayıt sayısına göre hesaplanamaz; aynı anda üretilen
    # kayıtlar birbirinden bağımsız değildir ve aralığı olduğundan
    # dar gösterir. Aralık, kovaya düşen **farklı tahmin
    # sayısıyla** hesaplanır.
    bucket_keys: dict[str, set[str]] = {}
    bucket_hit_keys: dict[str, set[str]] = {}

    for entry in closed:
        bucket = bucket_of(entry.get("probability") or 0)

        target = summary["buckets"].setdefault(
            bucket,
            {"closed": 0, "hits": 0, "predicted_total": 0},
        )

        target["closed"] += 1
        target["predicted_total"] += entry.get("probability") or 0

        group_key = f"{entry['symbol']}:{entry['created_at']}"
        bucket_keys.setdefault(bucket, set()).add(group_key)

        if entry["status"] == HIT:
            target["hits"] += 1
            bucket_hit_keys.setdefault(bucket, set()).add(group_key)

    for key, bucket in summary["buckets"].items():
        bucket["realized"] = bucket["hits"] / bucket["closed"] * 100
        bucket["predicted"] = (
            bucket["predicted_total"] / bucket["closed"]
        )

        # Etkin örneklem: kaç ayrı tahmin bu kovaya düştü.
        groups = len(bucket_keys.get(key, ()))
        group_hits = len(bucket_hit_keys.get(key, ()))

        low, high = wilson_interval(group_hits, groups)

        bucket["groups"] = groups
        bucket["low"] = low
        bucket["high"] = high

        # Kova hangi tarafa sapıyor? Aralık botun dediği yüzdeyi
        # kapsıyorsa bir şey söylemek için erken; kapsamıyorsa
        # sapma ölçülmüş demektir.
        if low <= bucket["predicted"] <= high:
            bucket["verdict"] = "belirsiz"
        elif bucket["realized"] < bucket["predicted"]:
            bucket["verdict"] = "iddialı"
        else:
            bucket["verdict"] = "mütevazı"

    return summary


def symbol_record(entries: list[dict], symbol: str) -> dict:
    """Bir coinde botun geçmişi.

    Odak ekranı yeni bir iddia gösterir ama o iddiayı söyleyenin
    aynı coindeki geçmişini göstermez. Aynı bot burada son yedi
    tahminin dördünü tutturduysa yeni tahmin bir anlam taşır,
    yedide birini tutturduysa başka bir anlam taşır.

    Ölçü birimi yine tahmindir; coin başına kayıt azdır, aralık
    geniş çıkar ve öyle de görünür.
    """

    mine = [
        entry
        for entry in (entries or [])
        if entry.get("symbol") == symbol
    ]

    signals = group_signals(mine)

    closed = [
        signal for signal in signals if signal["status"] != OPEN
    ]

    closed.sort(key=lambda signal: signal["created_at"])

    hits = [signal for signal in closed if signal["status"] == HIT]

    entered = [signal for signal in closed if signal["entered"]]

    low, high = wilson_interval(len(hits), len(closed))

    # Ortalama tutulma süresi: kapanmış kayıtların açık kaldığı
    # süre. Kullanıcı "bu coinde tahmin ne kadar sürüyor" diye
    # sorar; vade süresi değil, gerçekleşen süre yanıt verir.
    held = [
        entry["resolved_at"] - entry["created_at"]
        for entry in mine
        if entry["status"] != OPEN
        and entry.get("resolved_at")
        and entry["resolved_at"] > entry["created_at"]
    ]

    return {
        "symbol": symbol,
        "total": len(signals),
        "open": len(signals) - len(closed),
        "closed": len(closed),
        "hits": len(hits),
        "misses": len(
            [signal for signal in closed if signal["status"] == MISS]
        ),
        "hit_rate": (
            len(hits) / len(closed) * 100 if closed else None
        ),
        "hit_low": low,
        "hit_high": high,
        "entered": len(entered),
        "entered_hits": len(
            [signal for signal in entered if signal["status"] == HIT]
        ),
        "average_hold_ms": (
            int(sum(held) / len(held)) if held else 0
        ),
        # Son üç tahminin sonucu, eskiden yeniye.
        "last": [signal["status"] for signal in closed[-3:]],
    }


# --------------------------------------------------------------
# Seviye uyarıları
# --------------------------------------------------------------


def open_levels(entries: list[dict]) -> list[dict]:
    """Açık kayıtların izlenecek seviyeleri.

    Arka plan tarayıcısı tam analiz çalıştırmaz; yalnızca bu
    seviyelerle anlık fiyatı karşılaştırır.
    """

    return [
        {
            "id": entry["id"],
            "symbol": entry["symbol"],
            "base_asset": entry.get("base_asset", ""),
            "horizon": entry["horizon"],
            "horizon_title": entry.get("horizon_title", ""),
            "direction": entry["direction"],
            "target": entry["target"],
            "invalidation": entry["invalidation"],
            "deadline": entry["deadline"],
            "notified_at": entry.get("notified_at") or 0,
        }
        for entry in (entries or [])
        if entry.get("status") == OPEN
    ]


def signal_price(value: float) -> str:
    """Uyarı metnindeki fiyat: altı anlamlı basamak.

    Kuruşluk coinler ile üç haneli coinler aynı metni paylaşır;
    sabit basamak sayısı ikisine birden yetmez. `:.6g` doğru
    basamağı verir ama küçük sayılarda bilimsel gösterime düşer
    ("1.12e-05") — bildirimde okunmaz. Burada aynı basamak sayısı
    ondalık olarak yazılır ve iki motor aynı metni üretir.
    """

    if not math.isfinite(value):
        return str(value)

    if value == 0:
        return "0"

    digits = max(0, 6 - math.floor(math.log10(abs(value))) - 1)

    text = f"{value:.{min(20, digits)}f}"

    if "." in text:
        text = text.rstrip("0").rstrip(".")

    return text


def enterable_now(signals: dict, prices: dict) -> list[dict]:
    """Fiyatı şu anda giriş bölgesinin içinde olan coinler.

    Karnedeki "girilebilirdi" ölçüsü geçmişe bakar; bu ise **şu
    ana** bakar: hangi coine bu dakika girilebilir. Liste canlı
    fiyatla değişir — bölgeye giren düşer, bölgeden çıkan kalkar.

    Yeni analiz başlatmaz, ağa çıkmaz: açık tahminlerin bölgeleri
    zaten defterde, fiyatlar zaten elde.
    """

    found: list[dict] = []

    for symbol, signal in (signals or {}).items():
        price = float((prices or {}).get(symbol) or 0)

        low = float(signal.get("entry_low") or 0)
        high = float(signal.get("entry_high") or 0)

        if price <= 0 or high <= low:
            continue

        if not (low <= price <= high):
            continue

        invalidation = float(signal.get("invalidation") or 0)
        target = float(signal.get("target") or 0)
        up = signal.get("direction") == "up"

        # Senaryosu bozulmuş bir tahmine girilmez.
        if invalidation > 0:
            if up and price <= invalidation:
                continue

            if not up and price >= invalidation:
                continue

        found.append({
            "symbol": symbol,
            "base_asset": signal.get("base_asset", ""),
            "direction": signal.get("direction", ""),
            "horizon": signal.get("horizon", ""),
            "horizon_title": signal.get("horizon_title", ""),
            "price": price,
            "entry_low": low,
            "entry_high": high,
            "target": target,
            "invalidation": invalidation,
            # Fiyatın bölge içindeki yeri (0 = giriş kenarı,
            # 1 = bölgenin bittiği yer). Yukarı senaryoda bölgenin
            # altı ucuz taraftır; aşağıda tersi.
            "position": round(
                (price - low) / (high - low) if up else (high - price) / (high - low),
                4,
            ),
            "created_at": signal.get("created_at", 0),
        })

    # Ucuz taraftakiler önce: oran orada iyidir.
    found.sort(key=lambda item: item["position"])

    return found


def open_signals(entries: list[dict]) -> dict:
    """Coin başına **tek** açık tahmin: listede gösterilecek olan.

    `open_levels` bildirim içindir ve her kaydı ayrı verir; burada
    amaç farklı — kullanıcı listeye bakarken "bu coinin sinyali
    var mı, nereden girilir, nereye gider" sorusunun tek satırlık
    yanıtını istiyor. Bir coinde üç vade birden açık olabileceği
    için en kısa vadeli seçilir: en yakın, en somut olan odur.
    Eşitlikte en yeni kayıt kazanır.
    """

    order = {key: index for index, key in enumerate(HORIZON_ORDER)}

    best: dict[str, dict] = {}

    for entry in entries or []:
        if entry.get("status") != OPEN:
            continue

        symbol = entry["symbol"]
        current = best.get(symbol)

        if current is not None:
            rank = order.get(entry["horizon"], 99)
            rank_current = order.get(current["horizon"], 99)

            if rank > rank_current:
                continue

            if (
                rank == rank_current
                and entry["created_at"] <= current["created_at"]
            ):
                continue

        best[symbol] = entry

    return {
        symbol: {
            "symbol": symbol,
            "base_asset": entry.get("base_asset", ""),
            "horizon": entry["horizon"],
            "horizon_title": entry.get("horizon_title", ""),
            "direction": entry["direction"],
            "price": entry.get("price", 0),
            "entry_low": entry.get("entry_low", 0),
            "entry_high": entry.get("entry_high", 0),
            "target": entry["target"],
            "invalidation": entry["invalidation"],
            "probability": entry.get("probability", 0),
            "confidence": entry.get("confidence", 0),
            "created_at": entry["created_at"],
            "deadline": entry["deadline"],
        }
        for symbol, entry in best.items()
    }


def level_alerts(
    levels: list[dict],
    prices: dict[str, float],
    now: int,
    notified: set[str] | None = None,
) -> list[dict]:
    """Hedefe ya da geçersizlemeye değen sinyalleri uyarıya çevirir.

    Saf fonksiyon: ağa çıkmaz.

    Aynı sinyal için ikinci kez bildirim gönderilmez. Bunun izi
    kaydın kendisinde (`notified_at`) tutulur, böylece uygulama
    ya da sunucu yeniden başlasa da uyarı tekrarlanmaz. `notified`
    ek bir kimlik kümesidir: uygulama kapalıyken Android tarafının
    gönderdiği bildirimler buradan geçer.

    Süresi dolmuş kayıt uyarı üretmez: ölçümü `resolve` yapar,
    burada yalnızca "şu an değdi" durumu bildirilir.
    """

    seen = notified or set()
    alerts: list[dict] = []

    for level in levels or []:
        if level["id"] in seen or level.get("notified_at"):
            continue

        if level.get("deadline") and now > level["deadline"]:
            continue

        price = prices.get(level["symbol"], 0)

        if not price or price <= 0:
            continue

        up = level["direction"] == "up"

        reached_target = (
            price >= level["target"] if up else price <= level["target"]
        )

        broke_invalidation = (
            price <= level["invalidation"]
            if up
            else price >= level["invalidation"]
        )

        asset = level.get("base_asset") or level["symbol"]
        horizon_title = level.get("horizon_title") or ""

        # Geçersizleme önce bakılır: temkinli taraf.
        if broke_invalidation:
            alerts.append({
                "type": "invalidation",
                "symbol": level["symbol"],
                "base_asset": asset,
                "tone": "danger",
                "entry_id": level["id"],
                "title": f"{asset} senaryo bozuldu",
                "message": (
                    f"{horizon_title} sinyalinin geçersizleme "
                    f"seviyesi {signal_price(level['invalidation'])} "
                    f"kırıldı; fiyat {signal_price(price)}."
                ),
                "value": round(price, 8),
                "watched": True,
            })

            continue

        if reached_target:
            alerts.append({
                "type": "target",
                "symbol": level["symbol"],
                "base_asset": asset,
                "tone": "positive",
                "entry_id": level["id"],
                "title": f"{asset} hedefe ulaştı",
                "message": (
                    f"{horizon_title} sinyalinin hedefi "
                    f"{signal_price(level['target'])} görüldü; "
                    f"fiyat {signal_price(price)}."
                ),
                "value": round(price, 8),
                "watched": True,
            })

    return alerts


# --------------------------------------------------------------
# Depo — sunucu modunda defter diskte tutulur
# --------------------------------------------------------------


class Journal:
    """Defterin dosya üzerindeki hâli.

    Uygulamada bu işi tarayıcının kendi deposu yapar; sunucuda
    süreç yeniden başlasa da ölçüm kaybolmasın diye JSON dosyası
    kullanılır. Standart kütüphane dışında bir şey gerekmez.
    """

    def __init__(self, path: str | os.PathLike[str] = JOURNAL_PATH):
        self.path = Path(path)
        self._lock = threading.Lock()

    # ----------------------------------------------------------

    def entries(self) -> list[dict]:
        try:
            with self.path.open(encoding="utf-8") as handle:
                parsed = json.load(handle)
        except (OSError, ValueError):
            return []

        return parsed if isinstance(parsed, list) else []

    def _write(self, entries: list[dict]) -> None:
        trimmed = entries[-JOURNAL_MAX_ENTRIES:]

        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)

            # Yarıda kesilen yazma defteri bozmasın.
            handle = tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
            )

            with handle:
                json.dump(trimmed, handle, ensure_ascii=False)

            os.replace(handle.name, self.path)
        except OSError:
            # Disk yazılamıyorsa ölçüm yapılmaz; analiz durmaz.
            pass

    # ----------------------------------------------------------

    def record(self, detail: dict, now: int) -> list[dict]:
        """Analiz sonucunu deftere yazar.

        Aynı coin ve vade için açık kayıt varsa yenisi yazılmaz;
        kullanıcı ekranı her açtığında defter şişmesin.
        """

        candidates = build_entries(detail, now)

        if not candidates:
            return []

        with self._lock:
            entries = self.entries()

            open_keys = {
                (entry["symbol"], entry["horizon"])
                for entry in entries
                if entry["status"] == OPEN
            }

            created = [
                entry
                for entry in candidates
                if (entry["symbol"], entry["horizon"]) not in open_keys
            ]

            if created:
                entries.extend(created)
                self._write(entries)

        return created

    def evaluate(self, fetch_candles, now: int) -> dict:
        """Açık kayıtları gerçekleşen mumlarla kapatır.

        fetch_candles(symbol, interval, limit) -> mum listesi
        """

        with self._lock:
            entries = self.entries()

            # Ölçüm saate değil mum kapanışına bağlıdır: yeni bir
            # mum kapanmadan sonuç değişemez. Kayda en son ne
            # zaman bakıldığı tutulur ve o mumun süresi dolmadan
            # yeniden sorulmaz — yoksa bir günlük vadeli sinyal
            # her tarama turunda boşuna indirilir.
            pending = sorted(
                (
                    entry
                    for entry in entries
                    if entry["status"] == OPEN
                    and now
                    - max(
                        entry["created_at"],
                        entry.get("checked_at") or 0,
                    )
                    >= interval_ms(entry["interval"])
                ),
                key=lambda entry: entry["created_at"],
            )[:JOURNAL_MAX_EVALUATIONS]

            # Eski ölçüm kuralıyla kapanmış kayıtlar da sıraya
            # girer.
            #
            # `resolve` artık vade sonrasındaki temasi saymıyor;
            # o kuraldan önce kapanmış kayıtlar yanlış sonuç
            # taşıyor olabilir. Kayıt **silinmez**: yeterli mum
            # geçmişi bulunabilirse yeniden ölçülür, bulunamazsa
            # "doğrulanamadı" diye işaretlenir. Her kayıt en
            # fazla bir kez yeniden ölçülür (rule_version yazılır),
            # yoksa tur sonsuza kadar aynı kayıtları indirirdi.
            stale = sorted(
                (
                    entry
                    for entry in entries
                    if entry["status"] != OPEN
                    and (entry.get("rule_version") or 1) < RULE_VERSION
                ),
                key=lambda entry: entry["created_at"],
                reverse=True,
            )[: max(0, JOURNAL_MAX_EVALUATIONS - len(pending))]

            if not pending and not stale:
                return {"evaluated": 0, "closed": 0, "rechecked": 0}

            closed = 0
            rechecked = 0

            for entry in stale:
                span = -(
                    -(entry["deadline"] - entry["created_at"])
                    // interval_ms(entry["interval"])
                )

                try:
                    candles = fetch_candles(
                        entry["symbol"],
                        entry["interval"],
                        min(max(span + 5, 30), 500),
                    )
                except Exception:
                    # Bakılamadı: kayıt eski kalır, sıradaki
                    # turda yeniden denenir.
                    continue

                rechecked += 1
                entry["rule_version"] = RULE_VERSION

                # Geçmiş yeterli mi? İlk mum tahminin doğduğu
                # andan sonra başlıyorsa aradaki hareketi
                # görmüyoruz demektir; eldeki veri sonucu
                # kanıtlamaz.
                if not covers_window(entry, candles):
                    entry["outcome_unproven"] = True
                    entry["outcome_reason"] = REASON_LEGACY_UNVERIFIED

                    continue

                outcome = resolve(entry, candles, now)

                if outcome["status"] == OPEN:
                    # Vadesi dolmuş bir kayıt açığa dönmez;
                    # beklenmedik durum sessizce işaretlenir.
                    entry["outcome_unproven"] = True
                    entry["outcome_reason"] = REASON_LEGACY_UNVERIFIED

                    continue

                entry["status"] = outcome["status"]
                entry["resolved_at"] = outcome["at"]
                entry["outcome_price"] = outcome["price"]
                entry["outcome_reason"] = outcome["reason"]
                entry["outcome_unproven"] = outcome["unproven"]

            for entry in pending:
                span = -(
                    -(now - entry["created_at"])
                    // interval_ms(entry["interval"])
                )

                try:
                    candles = fetch_candles(
                        entry["symbol"],
                        entry["interval"],
                        min(max(span + 5, 30), 500),
                    )
                except Exception:
                    # Bakılamadı: sıradaki turda yeniden denenir.
                    continue

                entry["checked_at"] = now

                outcome = resolve(entry, candles, now)

                # Bölgeye değme bilgisi kayıt açıkken de
                # güncellenir: sonuç beklenirken kaybolmasın.
                #
                # Bir kez değdiyse bir daha silinmez. Kayıt
                # yaşlandıkça çekilen mum penceresi giriş anını
                # dışarıda bırakabilir; o zaman yeniden hesap
                # "değmedi" der ve olmuş bir şey olmamış olurdu.
                entry["entered"] = bool(entry.get("entered")) or bool(
                    outcome.get("entered")
                )

                if outcome["status"] != OPEN:
                    entry["status"] = outcome["status"]
                    entry["resolved_at"] = outcome["at"]
                    entry["outcome_price"] = outcome["price"]
                    entry["outcome_reason"] = outcome["reason"]
                    entry["outcome_unproven"] = outcome["unproven"]
                    entry["rule_version"] = RULE_VERSION
                    closed += 1

            self._write(entries)

            return {
                "evaluated": len(pending),
                "closed": closed,
                "rechecked": rechecked,
            }

    def alerts(self, prices: dict[str, float], now: int) -> list[dict]:
        """Hedefe ya da geçersizlemeye değen açık sinyaller.

        Haber verilen kayıt işaretlenir ve deftere yazılır; sunucu
        yeniden başlasa da aynı uyarı ikinci kez üretilmez.
        """

        with self._lock:
            entries = self.entries()

            produced = level_alerts(
                open_levels(entries),
                prices,
                now,
            )

            if not produced:
                return []

            stamped = {alert["entry_id"] for alert in produced}

            for entry in entries:
                if entry["id"] in stamped:
                    entry["notified_at"] = now

            self._write(entries)

        return produced

    def stats(self) -> dict:
        return stats(self.entries())

    def open_signals(self) -> dict:
        return open_signals(self.entries())

    def clear(self) -> None:
        with self._lock:
            self._write([])
