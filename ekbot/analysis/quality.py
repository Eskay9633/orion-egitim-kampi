"""Veriye ne kadar güvenilebileceğini ölçen araçlar.

İki iş yapar:

1. **Aykırı baskı tespiti.** Borsadan gelen tek bir hatalı tik ya
   da anlık bir fitil, ortalamaya dayalı ölçüleri savurur. Bir
   mumun gerçek aralığı serinin medyanının aşırı katıysa
   işaretlenir. Mum **silinmez**: gerçek bir çöküş de olabilir,
   onu görmemek daha kötüdür. İşaretlenir, raporlanır ve
   oynaklık ölçüsü ona teslim olmaz.

2. **Dayanıklı oynaklık.** ATR aritmetik ortalamadır; tek bir
   uçuk mum onu katlar. Burada her gerçek aralık, medyan ve
   medyan mutlak sapmadan çıkan bir tavana kırpılır (winsorize)
   ve öyle ortalanır. Piyasa gerçekten oynaklaşırsa medyan da
   yükselir ve kırpma kendiliğinden gevşer; yalnızca tek tük
   uçuklar bastırılır.

Bu dosya `web/engine/quality.js` ile aynı davranışı verir.
"""

from __future__ import annotations

from analysis.indicators import sma, true_ranges
from config import (
    DATA_CLOCK_SKEW_SECONDS,
    DATA_MIN_CANDLES,
    DATA_PENALTY_GAP,
    DATA_PENALTY_OUTLIER,
    DATA_PENALTY_STALE,
    DATA_PENALTY_CORRUPT,
    DATA_PENALTY_CROSSED,
    DATA_PENALTY_THIN,
    DATA_QUOTE_SPREAD,
    OUTLIER_FACTOR,
    OUTLIER_WINDOW,
)

# Medyan mutlak sapmayı standart sapma ölçeğine çeviren sabit
# (normal dağılım için 1 / 0.6745).
MAD_TO_SIGMA = 1.4826


def median(values: list[float]) -> float:
    if not values:
        return 0.0

    ordered = sorted(values)
    middle = len(ordered) // 2

    if len(ordered) % 2:
        return ordered[middle]

    return (ordered[middle - 1] + ordered[middle]) / 2


def median_absolute_deviation(values: list[float]) -> float:
    """Medyandan sapmaların medyanı.

    Standart sapmanın aksine tek bir uçuk değerden etkilenmez;
    bu yüzden "neyin aykırı olduğunu" ölçmek için kullanılır.
    """

    if not values:
        return 0.0

    center = median(values)

    return median([abs(value - center) for value in values])


def outlier_ceiling(values: list[float], factor: float) -> float:
    """Aykırı sayılmanın başladığı eşik.

    Medyan mutlak sapma sıfırsa (seri neredeyse düz) medyanın
    katına düşülür; yoksa hiçbir şey aykırı görünmez.
    """

    center = median(values)
    spread = median_absolute_deviation(values) * MAD_TO_SIGMA

    if spread <= 0:
        return center * max(factor, 1.0) if center > 0 else 0.0

    return center + spread * factor


def local_ceilings(
    values: list[float],
    factor: float,
    window: int,
) -> list[float]:
    """Her değer için komşularından çıkarılan eşik.

    Eşik tüm seriden değil, değerin **komşularından** hesaplanır
    ve değerin kendisi hesaba katılmaz. Ayırt edici olan şey
    büyüklük değil sürekliliktir:

    - Tek başına fırlayan bir mum: komşuları sakin, eşik düşük
      kalır, mum aykırı görünür.
    - Gerçek bir oynaklık patlaması: komşular da genişlemiştir,
      eşik onlarla birlikte yükselir, mumlar aykırı sayılmaz.

    Böylece bot gerçek hareketi bastırmaz; yalnızca yalnız
    kalan uçuk baskıyı dizginler.
    """

    total = len(values)
    half = max(window // 2, 4)

    ceilings: list[float] = []

    for index in range(total):
        start = max(0, index - half)
        end = min(total, index + half + 1)

        # Değerin kendisi eşiğini yükseltmesin.
        neighbours = values[start:index] + values[index + 1:end]

        if len(neighbours) < 8:
            ceilings.append(0.0)
            continue

        ceilings.append(outlier_ceiling(neighbours, factor))

    return ceilings


def true_range_outliers(
    candles: list[dict],
    factor: float,
    window: int = OUTLIER_WINDOW,
) -> dict:
    """Serideki aykırı mumları bulur.

    Dönen `indices` mum listesindeki konumlardır; `max_ratio`
    en uçuk mumun eşiğine oranıdır — 1'e yakınsa sınırda,
    büyükse gerçekten uçuk.
    """

    ranges = true_ranges(candles)

    if len(ranges) < 9:
        return {
            "count": 0,
            "indices": [],
            "max_ratio": 0.0,
            "median_true_range": round(median(ranges), 10),
            "share": 0.0,
        }

    ceilings = local_ceilings(ranges, factor, window)

    indices: list[int] = []
    max_ratio = 0.0

    for index, value in enumerate(ranges):
        ceiling = ceilings[index]

        if ceiling > 0 and value > ceiling:
            # true_ranges ilk mumu atlar; konumu geri kaydır.
            indices.append(index + 1)
            max_ratio = max(max_ratio, value / ceiling)

    return {
        "count": len(indices),
        "indices": indices,
        "max_ratio": round(max_ratio, 3),
        "median_true_range": round(median(ranges), 10),
        "share": round(len(indices) / len(ranges), 4),
    }


def winsorized_true_ranges(
    candles: list[dict],
    factor: float,
    window: int = OUTLIER_WINDOW,
) -> list[float]:
    """Gerçek aralıklar, yalnız kalan uçuklar eşiğe kırpılmış."""

    ranges = true_ranges(candles)

    if len(ranges) < 9:
        return ranges

    ceilings = local_ceilings(ranges, factor, window)

    return [
        min(value, ceilings[index]) if ceilings[index] > 0 else value
        for index, value in enumerate(ranges)
    ]


def robust_atr(
    candles: list[dict],
    period: int = 14,
    factor: float = OUTLIER_FACTOR,
    window: int = OUTLIER_WINDOW,
) -> float:
    """Tek bir uçuk mumun katlayamadığı ATR.

    Normal piyasada ve gerçek oynaklık patlamasında klasik ATR
    ile aynı sonucu verir; fark yalnızca seride yalnız kalan
    aykırı bir baskı varken ortaya çıkar.
    """

    if len(candles) < 2:
        return 0.0

    return sma(winsorized_true_ranges(candles, factor, window), period)


# --------------------------------------------------------------
# Veri güveni
# --------------------------------------------------------------
#
# Botun ürettiği güven, verinin güveninden büyük olamaz. Ölçüm
# tek bir sayıya indirilir (0-100) ve tahmin bunun üstüne
# çıkamaz. Amaç sinyali susturmak değil, abartılı bir olasılığı
# gerçek dayanağına çekmek.


def data_confidence(
    quality_reports: list[dict],
    quotes: dict | None = None,
    clock: dict | None = None,
    order_book: dict | None = None,
) -> dict:
    """Veriye ne kadar güvenilebileceğini 0-100 ile söyler.

    Saf fonksiyon: ağa çıkmaz, yalnızca toplanmış raporları okur.
    Gerekçeler kullanıcıya gösterilir; puan tek başına bir şey
    anlatmaz, neden düştüğü anlatır.
    """

    score = 100.0
    reasons: list[dict] = []

    def dus(amount: float, code: str, text: str) -> None:
        nonlocal score

        score -= amount
        reasons.append({
            "code": code,
            "text": text,
            "penalty": round(amount, 1),
        })

    if not quality_reports:
        return {
            "score": 0,
            "level": "yok",
            "reasons": [{
                "code": "veri_yok",
                "text": "Mum verisi alınamadı.",
                "penalty": 100.0,
            }],
        }

    for report in quality_reports:
        interval = report.get("interval", "?")

        if report.get("stale"):
            dus(
                DATA_PENALTY_STALE,
                "eski",
                f"{interval} verisi güncel değil.",
            )

        gaps = report.get("gaps", 0)

        if gaps:
            dus(
                min(gaps * DATA_PENALTY_GAP, DATA_PENALTY_GAP * 3),
                "delik",
                f"{interval} serisinde {gaps} boşluk var.",
            )

        outliers = report.get("outliers") or {}
        count = outliers.get("count", 0)

        if count:
            # Ceza hem sayıya hem uçukluğun derecesine bakar:
            # sınırda bir mum ile 12 katı bir baskı aynı değildir.
            severity = min(outliers.get("max_ratio", 1.0) / 3.0, 1.0)

            dus(
                min(count * DATA_PENALTY_OUTLIER, 18.0) * severity,
                "aykiri",
                f"{interval} serisinde {count} aykırı baskı var.",
            )

        closed = report.get("closed_count", 0)

        if closed < DATA_MIN_CANDLES:
            dus(
                DATA_PENALTY_THIN,
                "az_mum",
                f"{interval} için yalnızca {closed} kapanmış mum var.",
            )

        # Atılan bozuk satır sessiz kalmamalı. Temizlik iyidir ama
        # temizlemek zorunda kalmak, kaynağın o an sağlıksız
        # olduğunun kanıtıdır.
        dropped = report.get("dropped", 0)

        if dropped:
            dus(
                min(dropped * DATA_PENALTY_CORRUPT, 18.0),
                "bozuk_mum",
                f"{interval} serisinde {dropped} bozuk mum atıldı.",
            )

    if order_book:
        if order_book.get("crossed"):
            dus(
                DATA_PENALTY_CROSSED,
                "capraz_defter",
                "Emir defteri çapraz: en iyi alış en iyi satışın "
                "üstünde, anlık görüntü güvenilmez.",
            )

        levels = order_book.get("dropped_levels", 0)

        if levels:
            dus(
                min(levels * DATA_PENALTY_CORRUPT / 2, 10.0),
                "bozuk_kademe",
                f"Emir defterinde {levels} bozuk kademe atıldı.",
            )

    if quotes:
        spread = quotes.get("spread_percent") or 0.0

        if spread >= DATA_QUOTE_SPREAD:
            dus(
                min(spread / DATA_QUOTE_SPREAD * 6, 15.0),
                "borsa_ayrisma",
                f"Borsalar arası fiyat farkı %{spread:.2f}.",
            )

    if clock:
        skew = abs(clock.get("skew_ms") or 0) / 1000

        if skew >= DATA_CLOCK_SKEW_SECONDS:
            dus(
                min(skew / DATA_CLOCK_SKEW_SECONDS * 5, 12.0),
                "saat",
                f"Cihaz saati borsadan {skew:.0f} saniye sapıyor.",
            )

    score = max(0.0, min(100.0, score))

    if score >= 85:
        level = "yüksek"
    elif score >= 65:
        level = "orta"
    elif score >= 40:
        level = "düşük"
    else:
        level = "çok düşük"

    return {
        "score": int(round(score)),
        "level": level,
        "reasons": reasons,
    }


def confidence_ceiling(score: int) -> int:
    """Tahmin güveni veri güvenini aşamaz."""

    return int(max(0, min(100, score)))


def probability_ceiling(score: int) -> float:
    """Olasılık tavanı.

    Veri güveni tamsa tavan değişmez (95). Düştükçe tavan yazı
    turaya (50) doğru iner: az bilgi, az iddia. Olasılık asla
    yükseltilmez, yalnızca gerekiyorsa kısılır.
    """

    trust = max(0.0, min(100.0, score)) / 100

    return 50.0 + 45.0 * trust


def repair_candles(
    candles: list[dict],
    factor: float = OUTLIER_FACTOR,
    window: int = OUTLIER_WINDOW,
) -> tuple[list[dict], dict]:
    """Analize girecek seriyi onarır.

    Yalnız kalan aykırı bir mumun **yalnızca fitili** komşularından
    çıkan eşiğe çekilir. Açılış ve kapanış hiç dokunulmadan kalır:

    - Kapanışlar el değmeden kaldığı için trend, momentum ve
      hareketli ortalamalar aynen okunur.
    - Yalnızca aralığa dayalı ölçüler (ATR, ADX, Bollinger,
      salınım noktaları) tek bir hatalı tike teslim olmaz.

    Mum silinmez, aralığı sıfırlanmaz: sınırlanır. Gerçek bir
    çöküşte komşular da genişlediği için eşik yükselir ve
    onarım kendiliğinden devre dışı kalır.

    Ham seri değişmez; grafik ve canlı fiyat onu kullanmaya
    devam eder.
    """

    ranges = true_ranges(candles)

    if len(ranges) < 9:
        return candles, {"count": 0, "indices": [], "max_ratio": 0.0}

    ceilings = local_ceilings(ranges, factor, window)

    repaired = list(candles)
    touched: list[int] = []
    max_ratio = 0.0

    for offset, value in enumerate(ranges):
        ceiling = ceilings[offset]

        if ceiling <= 0 or value <= ceiling:
            continue

        index = offset + 1
        candle = candles[index]

        body_high = max(candle["open"], candle["close"])
        body_low = min(candle["open"], candle["close"])

        # Gövde eşikten genişse dokunulmaz: bu bir fitil değil,
        # gerçekten yaşanmış bir hareket.
        if body_high - body_low >= ceiling:
            continue

        allowance = (ceiling - (body_high - body_low)) / 2

        new_high = min(candle["high"], body_high + allowance)
        new_low = max(candle["low"], body_low - allowance)

        if new_high >= candle["high"] and new_low <= candle["low"]:
            continue

        repaired[index] = {
            **candle,
            "high": new_high,
            "low": new_low,
            "repaired": True,
        }

        touched.append(index)
        max_ratio = max(max_ratio, value / ceiling)

    return repaired, {
        "count": len(touched),
        "indices": touched,
        "max_ratio": round(max_ratio, 3),
    }


def contiguous_tail(
    candles: list[dict],
    step_ms: int,
    minimum: int,
) -> tuple[list[dict], dict]:
    """Delikli serinin **kesintisiz son parçasını** ayırır.

    Borsa bakıma girdiğinde ya da ağ bir dilimi düşürdüğünde mum
    listesinde delik kalır. Şimdiye kadar bu delik yalnızca
    *ölçülüyordu*: veri güveni düşüyordu ama göstergeler seriyi
    hâlâ kesintisiz sanıp deliğin iki yakasını yan yana
    okuyordu. EMA, ATR ve salınım noktaları için bu, olmamış bir
    sıçramayı gerçek sanmak demektir.

    Burada seri, sondan geriye doğru delik çıkana kadar yürünür.
    Kalan parça göstergeler için yeterliyse (``minimum``) analiz
    onunla yapılır — kısa ama dürüst bir seri, uzun ama uydurma
    bir seriden iyidir. Yeterli değilse tam seri korunur ve
    kararı veri güveni verir: eldeki tek şey delikli seriyse
    onu atmak sinyali büsbütün susturur.

    Ham seri değişmez; grafik yine tam listeyi gösterir.
    """

    report = {
        "dropped": 0,
        "kept": len(candles),
        "applied": False,
    }

    if step_ms <= 0 or len(candles) < 2:
        return candles, report

    limit = step_ms * 1.5
    start = 0

    for index in range(len(candles) - 1, 0, -1):
        distance = candles[index]["open_time"] - candles[index - 1]["open_time"]

        if distance > limit:
            start = index
            break

    if start == 0:
        return candles, report

    tail = candles[start:]

    # Kalan parça göstergeleri besleyemiyorsa delikli seri
    # yine de daha az kötüdür: kararı veri güveni verir.
    if len(tail) < minimum:
        return candles, report

    return tail, {
        "dropped": start,
        "kept": len(tail),
        "applied": True,
    }
