"""Signal Bot yapılandırması.

Tüm ayarlar ortam değişkeni ile ezilebilir; böylece aynı kod
Termux'ta, masaüstünde ya da bir sunucuda değişiklik yapmadan
çalışır.
"""

from __future__ import annotations

import os


def env_str(name: str, default: str) -> str:
    return os.environ.get(name, default).strip() or default


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)

    if raw is None:
        return default

    return raw.strip().lower() in {"1", "true", "yes", "on", "evet"}


# --------------------------------------------------------------
# Sunucu
# --------------------------------------------------------------

HOST = env_str("SIGNALBOT_HOST", "127.0.0.1")
PORT = env_int("SIGNALBOT_PORT", 8000)


# --------------------------------------------------------------
# Veri kaynağı — Binance Global (public REST, anahtar gerektirmez)
# --------------------------------------------------------------

# İlk adres yanıt vermezse sıradaki denenir.
BINANCE_BASE_URLS = [
    url.strip()
    for url in env_str(
        "SIGNALBOT_BINANCE_URLS",
        ",".join([
            "https://api.binance.com",
            "https://api-gcp.binance.com",
            "https://api1.binance.com",
            "https://api2.binance.com",
            "https://data-api.binance.vision",
        ]),
    ).split(",")
    if url.strip()
]

REQUEST_TIMEOUT = env_float("SIGNALBOT_TIMEOUT", 8.0)

# Vadeli piyasa verisi yalnızca okunur; spot tahmini için bağlam
# üretir. İşlem yapılmaz, anahtar gerekmez.
FUTURES_BASE_URL = env_str(
    "SIGNALBOT_FUTURES_URL",
    "https://fapi.binance.com",
)

FUTURES_ENABLED = env_bool("SIGNALBOT_FUTURES", True)
REQUEST_RETRIES = env_int("SIGNALBOT_RETRIES", 2)


# --------------------------------------------------------------
# Çoklu borsa — fiyat karşılaştırması
# --------------------------------------------------------------
#
# Binance Global birincil kaynaktır; işlem orada yapılır ve analiz
# onun verisiyle çalışır. Diğer borsalar yalnızca "bu fiyat piyasa
# geneli mi, yoksa tek borsaya özgü bir sapma mı" sorusunu
# yanıtlamak için okunur. Hiçbiri analizi bloklamaz; yanıt vermeyen
# borsa sessizce atlanır.
#
# Tümü herkese açık uçtur, API anahtarı istemez.

QUOTES_ENABLED = env_bool("SIGNALBOT_QUOTES", True)

# Yan veridir: kısa tutulur ki 5 saniyelik bütçeyi yemesin.
QUOTES_TIMEOUT = env_float("SIGNALBOT_QUOTES_TIMEOUT", 1.5)
QUOTES_CACHE_SECONDS = env_int("SIGNALBOT_QUOTES_CACHE", 5)

# Borsalar arası fark yüzdesi: bu eşiklerin üstü ayrışma sayılır.
QUOTE_SPREAD_WARN = env_float("SIGNALBOT_QUOTE_SPREAD_WARN", 0.35)
QUOTE_SPREAD_ALERT = env_float("SIGNALBOT_QUOTE_SPREAD_ALERT", 0.90)

# En az kaç borsa yanıt verirse okuma anlamlı sayılır.
QUOTE_MIN_SOURCES = env_int("SIGNALBOT_QUOTE_MIN_SOURCES", 2)


# --------------------------------------------------------------
# Piyasa taraması
# --------------------------------------------------------------

DEFAULT_INTERVAL = env_str("SIGNALBOT_INTERVAL", "15m")
CANDLE_LIMIT = env_int("SIGNALBOT_CANDLE_LIMIT", 300)

# Liste satırındaki mini grafik. Analizi bekletmez, liste
# çizildikten sonra ayrıca istenir ve önbelleğe alınır.
SPARK_CACHE_SECONDS = env_float("SIGNALBOT_SPARK_CACHE", 300.0)
SPARK_MAX_SYMBOLS = env_int("SIGNALBOT_SPARK_MAX", 40)

# Emir akışı okuması için indirilen son işlem sayısı. Tek
# istekteki en büyük yüktür; okuma kalitesini bozmadan
# küçültmek analizi hızlandırır.
AGG_TRADE_LIMIT = env_int("SIGNALBOT_TRADE_LIMIT", 300)

TOP_LIMIT = env_int("SIGNALBOT_TOP_LIMIT", 20)
# Taramaya girme eşiği. Bu, "listede görünsün mü" sorusudur ve
# "sinyal üretilsin mi" sorusundan (kural K2,
# RULE_MIN_QUOTE_VOLUME) ayrıdır. İkisi aynı sayı olursa liste
# piyasayı olduğu gibi göstermez: gerçekten yükselen bir coin
# yalnızca hacmi düşük diye hiç taranmaz.
#
# Tarama geniş, sinyal sıkı. İnce piyasadaki coin listede
# görünür ve "ince" diye işaretlenir; açıldığında K2 sinyali
# yine de engeller.
SCAN_MIN_QUOTE_VOLUME = env_float("SIGNALBOT_SCAN_VOLUME", 1_000_000)

MARKET_CACHE_SECONDS = env_int("SIGNALBOT_MARKET_CACHE", 5)
FULL_ANALYSIS_CACHE_SECONDS = env_int("SIGNALBOT_DETAIL_CACHE", 45)
FORECAST_CACHE_SECONDS = env_int("SIGNALBOT_FORECAST_CACHE", 90)
NEWS_CACHE_SECONDS = env_int("SIGNALBOT_NEWS_CACHE", 600)
EXCHANGE_CACHE_SECONDS = env_int("SIGNALBOT_EXCHANGE_CACHE", 3600)

ALLOWED_INTERVALS = (
    "1m",
    "3m",
    "5m",
    "15m",
    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "12h",
    "1d",
)

INTERVAL_MINUTES = {
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "2h": 120,
    "4h": 240,
    "6h": 360,
    "12h": 720,
    "1d": 1440,
}


# --------------------------------------------------------------
# Vadeler — tahmin motoru bu tabloya göre çalışır
# --------------------------------------------------------------
#
# interval : hangi mum kullanılacak
# horizon  : kaç mum ileriye tahmin yapılacak
# lookback : yapı/hacim analizinde kaç mum geriye bakılacak

HORIZONS = {
    "short": {
        "key": "short",
        "title": "Kısa vade",
        "interval": env_str("SIGNALBOT_SHORT_INTERVAL", "15m"),
        "horizon": env_int("SIGNALBOT_SHORT_HORIZON", 16),
        "lookback": 160,
        "orderbook_weight": 1.0,
    },
    "medium": {
        "key": "medium",
        "title": "Orta vade",
        "interval": env_str("SIGNALBOT_MEDIUM_INTERVAL", "4h"),
        "horizon": env_int("SIGNALBOT_MEDIUM_HORIZON", 12),
        "lookback": 200,
        "orderbook_weight": 0.45,
    },
    "long": {
        "key": "long",
        "title": "Uzun vade",
        "interval": env_str("SIGNALBOT_LONG_INTERVAL", "1d"),
        "horizon": env_int("SIGNALBOT_LONG_HORIZON", 10),
        "lookback": 240,
        "orderbook_weight": 0.15,
    },
}

HORIZON_ORDER = ("short", "medium", "long")


# --------------------------------------------------------------
# Giriş bölgesi — "nereden girilir"
# --------------------------------------------------------------
#
# Hedef "nereye kadar gider" sorusunu yanıtlar, giriş bölgesi
# "nereden girilir" sorusunu. Trader fiyatın peşinden koşmaz,
# geri çekilmeyi bekler.

# Bölge en fazla ATR'nin bu katı kadar geriye uzanır.
# Hedef uzaklığı vadeye göre ölçeklenir.
#
# Ölçülen hata: on günlük bir sinyalin ilk hedefi %1,65 uzakta
# çıkıyordu — o mesafe saatler içinde geçilir. Sebep, en yakın
# yapısal seviyenin hedef sayılmasıydı: taban beklenen hareketin
# yalnızca %15'iydi. Bir hedef, o vadede beklenen tipik hareketin
# anlamlı bir bölümü kadar uzakta olmalı; yoksa "hedef" değil,
# gürültüdür ve karne %100 isabet gösterir.
TARGET_MIN_REACH = env_float("SIGNALBOT_TARGET_MIN_REACH", 0.5)
TARGET_MAX_REACH = env_float("SIGNALBOT_TARGET_MAX_REACH", 2.4)

# İki hedef arasındaki en az açıklık (beklenen hareketin katı).
TARGET_GAP = env_float("SIGNALBOT_TARGET_GAP", 0.35)

# Ödülün riske oranı bu değerin üstündeyse işlem "iyi oran"
# sayılır. Bot yine de emir göndermez; yalnızca oranı söyler.
RISK_REWARD_GOOD = env_float("SIGNALBOT_RISK_REWARD_GOOD", 1.5)

ENTRY_ZONE_ATR = env_float("SIGNALBOT_ENTRY_ATR", 0.6)

# Bölgenin fiyatın öbür yanına taşan payı (ATR katı).
ENTRY_ZONE_EDGE = env_float("SIGNALBOT_ENTRY_EDGE", 0.15)

# Senaryo sınırına bırakılan güvenlik payı (oran).
ENTRY_ZONE_MARGIN = env_float("SIGNALBOT_ENTRY_MARGIN", 0.001)


# --------------------------------------------------------------
# Veri kalitesi — aykırı baskı ve dayanıklı oynaklık
# --------------------------------------------------------------

# Bir mumun gerçek aralığı, komşularının medyanından kaç
# "dayanıklı sapma" uzaktaysa aykırı sayılır. Düşürmek daha çok
# mumu aykırı yapar; yükseltmek yalnızca uçukları yakalar.
OUTLIER_FACTOR = env_float("SIGNALBOT_OUTLIER_FACTOR", 4.0)

# Eşiğin hesaplandığı komşuluk penceresi (mum sayısı). Küçük
# pencere rejim değişimine daha hızlı uyum sağlar.
OUTLIER_WINDOW = env_int("SIGNALBOT_OUTLIER_WINDOW", 21)

# Veri güveni cezaları. Tahminin güveni ve olasılığı veri
# güveninin üstüne çıkamaz; bu sayılar "neyin ne kadar
# güvensizlik yarattığını" söyler.
DATA_PENALTY_STALE = env_float("SIGNALBOT_DATA_STALE_PENALTY", 45.0)
DATA_PENALTY_GAP = env_float("SIGNALBOT_DATA_GAP_PENALTY", 7.0)
DATA_PENALTY_OUTLIER = env_float("SIGNALBOT_DATA_OUTLIER_PENALTY", 6.0)
DATA_PENALTY_THIN = env_float("SIGNALBOT_DATA_THIN_PENALTY", 20.0)

# Bozuk satır atıldı: mum ya da derinlik kademesi kendi içinde
# tutarsız geldi. Sessiz kalırsa bot elindeki veriden daha emin
# olur.
DATA_PENALTY_CORRUPT = env_float("SIGNALBOT_DATA_CORRUPT_PENALTY", 6.0)

# Çapraz emir defteri: en iyi alış en iyi satışın üstünde. Anlık
# görüntü bayat ya da bozuk demektir.
DATA_PENALTY_CROSSED = env_float("SIGNALBOT_DATA_CROSSED_PENALTY", 14.0)

# --------------------------------------------------------------
# Piyasa lokomotifi (BTC)
# --------------------------------------------------------------
#
# Bir altcoinin kendi grafiği ne söylerse söylesin, BTC sert
# hareket ettiğinde çoğu parite onu takip eder.

# Korelasyon bunun altındaysa BTC'nin yönü bu coin için bilgi
# taşımaz; zorlama bir sinyal üretilmez.
MARKET_LINK_MIN = env_float("SIGNALBOT_MARKET_LINK_MIN", 0.35)

# BTC hareketi bunun altındaysa lokomotif bir yön dayatmıyordur.
MARKET_MOVE_MIN = env_float("SIGNALBOT_MARKET_MOVE_MIN", 0.4)

# Baskının tam sayıldığı hareket büyüklüğü (%).
MARKET_MOVE_FULL = env_float("SIGNALBOT_MARKET_MOVE_FULL", 3.0)

# Lokomotif olarak okunan parite.
MARKET_REFERENCE = env_str("SIGNALBOT_MARKET_REFERENCE", "BTCUSDT")

# Lokomotif okuması kapatılabilir olmalı.
MARKET_ENABLED = env_bool("SIGNALBOT_MARKET_ENABLED", True)

# Lokomotif hangi dilimden ve kaç mumla okunur.
MARKET_INTERVAL = env_str("SIGNALBOT_MARKET_INTERVAL", "15m")
MARKET_CANDLES = env_int("SIGNALBOT_MARKET_CANDLES", 120)

# --------------------------------------------------------------
# Piyasa yapısı ve likidite süpürmesi
# --------------------------------------------------------------
#
# Göstergeler fiyatın **değerini** okur; yapı fiyatın **davranışını**
# okur. Yükselen tepe/yükselen dip serisi ile düşen tepe/düşen dip
# serisi aynı RSI değerinde bile farklı şey anlatır.

# Yapı kaç mum geriye bakarak okunur.
STRUCTURE_LOOKBACK = env_int("SIGNALBOT_STRUCTURE_LOOKBACK", 90)

# Fraktal tepe/dip için sağ ve sol kanat uzunluğu.
STRUCTURE_STRENGTH = env_int("SIGNALBOT_STRUCTURE_STRENGTH", 3)

# Süpürme kaç mum geriye bakarak aranır ve kaç mum "taze" sayılır.
LIQUIDITY_LOOKBACK = env_int("SIGNALBOT_LIQUIDITY_LOOKBACK", 60)
LIQUIDITY_RECENT = env_int("SIGNALBOT_LIQUIDITY_RECENT", 3)

# Fitil seviyeyi en az bu kadar (ATR katı) delmelidir; daha azı
# seviyeye sürtünmedir, süpürme değildir.
LIQUIDITY_DEPTH_MIN = env_float("SIGNALBOT_LIQUIDITY_DEPTH_MIN", 0.15)

# Bu derinlikte süpürme tam güç sayılır.
LIQUIDITY_DEPTH_FULL = env_float("SIGNALBOT_LIQUIDITY_DEPTH_FULL", 0.8)


# Bu sayının altında kapanmış mum varsa seri "ince" sayılır.
DATA_MIN_CANDLES = env_int("SIGNALBOT_DATA_MIN_CANDLES", 60)

# Borsalar arası fiyat farkı bu yüzdeyi aşarsa güven düşer.
DATA_QUOTE_SPREAD = env_float("SIGNALBOT_DATA_QUOTE_SPREAD", 0.5)

# Cihaz saati borsadan bu kadar saniye saparsa güven düşer.
DATA_CLOCK_SKEW_SECONDS = env_float("SIGNALBOT_DATA_CLOCK_SKEW", 5.0)

# Borsa saatiyle senkron ne sıklıkla tazelenir (saniye).
CLOCK_SYNC_SECONDS = env_int("SIGNALBOT_CLOCK_SYNC", 300)


# --------------------------------------------------------------
# Sinyal defteri — üretilen tahminin sonucu ölçülür
# --------------------------------------------------------------

# Defterin dosya yolu. Uygulamada defter telefonun kendi
# deposundadır; bu ayar yalnızca sunucu modunu ilgilendirir.
JOURNAL_PATH = env_str("SIGNALBOT_JOURNAL", "data/journal.json")

# Karnede taşınan son kayıt sayısı: "Son kayıtlar" listesini
# besler.
JOURNAL_RECENT = env_int("SIGNALBOT_JOURNAL_RECENT", 90)

# Zaman şeridinde gösterilecek son tahmin sayısı. Birim
# **tahmindir**, kayıt değil: şerit tam veri üzerinden gruplanıp
# sonra kesilir, böylece eksik üçlü grup oluşmaz.
JOURNAL_TIMELINE = env_int("SIGNALBOT_JOURNAL_TIMELINE", 24)

# Defterde tutulacak en fazla kayıt; eskiler düşer.
JOURNAL_MAX_ENTRIES = env_int("SIGNALBOT_JOURNAL_MAX", 400)

# Bir ölçüm turunda en fazla kaç kayıt kapatılmaya çalışılır.
# Her kayıt bir ağ isteği demek; tur hız bütçesini aşmasın.
JOURNAL_MAX_EVALUATIONS = env_int("SIGNALBOT_JOURNAL_BATCH", 6)


# --------------------------------------------------------------
# Kağıt üzerinde al-sat — emir göndermez, yalnızca hesaplar
# --------------------------------------------------------------
#
# Botun sinyallerine otomatik girilseydi ne olurdu? Defterdeki
# kayıtlardan saf bir hesapla yanıtlanır: hiçbir emir borsaya
# gitmez, cüzdana ve API anahtarına dokunulmaz. Gerçek al-sat
# ancak bu karne komisyon sonrası da açıkça artıdaysa konuşulur
# (sahibin kararı 2026-12-18).
#
# Spot piyasada açığa satış yoktur: yalnızca yükseliş yönlü,
# kural onaylı ("ALIM İZLENEBİLİR") kayıtlara girilir.

# Sanal başlangıç bakiyesi (USDT).
PAPER_START_BALANCE = env_float("SIGNALBOT_PAPER_START", 1000.0)

# Her işleme o anki varlığın bu payı ayrılır.
PAPER_POSITION_FRACTION = env_float("SIGNALBOT_PAPER_FRACTION", 0.10)

# İşlem başına komisyon (alışta ve satışta ayrı ayrı). Binance
# spot standart oranı varsayılır; indirimler hesaba katılmaz.
PAPER_FEE_RATE = env_float("SIGNALBOT_PAPER_FEE", 0.001)

# Kayma: alış biraz pahalı, satış biraz ucuz gerçekleşir.
PAPER_SLIPPAGE = env_float("SIGNALBOT_PAPER_SLIPPAGE", 0.0005)

# Aynı anda en fazla açık işlem.
PAPER_MAX_OPEN = env_int("SIGNALBOT_PAPER_MAX_OPEN", 5)

# Bundan küçük işlem açılmaz (USDT).
PAPER_MIN_ORDER = env_float("SIGNALBOT_PAPER_MIN_ORDER", 10.0)

# Hangi vadenin kaydı işlem sayılır. Bir tahmin üç kayıt üretir;
# üçüne birden girmek aynı kararı üç kez almaktır.
PAPER_HORIZON = env_str("SIGNALBOT_PAPER_HORIZON", "short")


# --------------------------------------------------------------
# Sembol filtreleri
# --------------------------------------------------------------

EXCLUDED_BASE_ASSETS = {
    "USDT",
    "USDC",
    "FDUSD",
    "TUSD",
    "USDP",
    "DAI",
    "EUR",
    "TRY",
    "BRL",
    "BIDR",
    "AEUR",
    "USD1",
    "RLUSD",
    "PYUSD",
    "EURI",
    "XUSD",
    "USDE",
    "BFUSD",
}

EXCLUDED_SUFFIXES = (
    "UP",
    "DOWN",
    "BULL",
    "BEAR",
    "3L",
    "3S",
    "5L",
    "5S",
)


# --------------------------------------------------------------
# Yük kontrolü — telefonda aynı anda çalışan ağır istek sayısı
# --------------------------------------------------------------

MAX_HEAVY_REQUESTS = env_int("SIGNALBOT_MAX_HEAVY", 2)


# --------------------------------------------------------------
# Arka plan sinyal tarayıcı (bot tarafı)
# --------------------------------------------------------------

SCANNER_ENABLED = env_bool("SIGNALBOT_SCANNER", True)
SCANNER_INTERVAL_SECONDS = env_int("SIGNALBOT_SCANNER_PERIOD", 60)
SCANNER_MAX_ALERTS = env_int("SIGNALBOT_MAX_ALERTS", 60)

# Uyarı ne kadar durur. Uygulama kapanınca listenin sıfırlanması,
# gece gelen bir hedef bildirimini sabah görünmez yapıyordu:
# uyarı saklanır ve bu süre dolunca düşer.
ALERT_RETENTION_HOURS = env_float("SIGNALBOT_ALERT_RETENTION", 24.0)
ALERT_STORE_PATH = env_str("SIGNALBOT_ALERT_STORE", "data/alerts.json")

# Uyarı eşikleri
ALERT_PUMP_PERCENT = env_float("SIGNALBOT_ALERT_PUMP", 3.0)
ALERT_DUMP_PERCENT = env_float("SIGNALBOT_ALERT_DUMP", -3.0)
ALERT_VOLUME_RATIO = env_float("SIGNALBOT_ALERT_VOLUME", 3.0)


# --------------------------------------------------------------
# Sinyal kuralları
# --------------------------------------------------------------
#
# Bot bir coin için sinyal üretmeden önce bu kurallardan geçirir.
# Eşikler ortam değişkeni ile değiştirilebilir.

RULE_MIN_QUOTE_VOLUME = env_float("SIGNALBOT_RULE_VOLUME", 10_000_000)
RULE_MAX_SPREAD_PERCENT = env_float("SIGNALBOT_RULE_SPREAD", 0.35)
RULE_MIN_ADX = env_float("SIGNALBOT_RULE_ADX", 18.0)
RULE_MIN_VOLUME_RATIO = env_float("SIGNALBOT_RULE_VOLUME_RATIO", 1.05)
RULE_MIN_IMBALANCE = env_float("SIGNALBOT_RULE_IMBALANCE", 0.08)
RULE_OVEREXTENDED_PERCENT = env_float("SIGNALBOT_RULE_OVEREXTENDED", 18.0)
RULE_MAX_RSI = env_float("SIGNALBOT_RULE_MAX_RSI", 78.0)
RULE_MIN_RSI = env_float("SIGNALBOT_RULE_MIN_RSI", 22.0)
RULE_MIN_RISK_REWARD = env_float("SIGNALBOT_RULE_RR", 1.5)
RULE_MIN_CONFIDENCE = env_float("SIGNALBOT_RULE_CONFIDENCE", 55.0)
RULE_MIN_CLOSED_CANDLES = env_int("SIGNALBOT_RULE_MIN_CANDLES", 60)
RULE_MAX_GAPS = env_int("SIGNALBOT_RULE_MAX_GAPS", 3)

# Sinyalin "izlenebilir" sayılması için gereken kural puanı.
RULE_SIGNAL_SCORE = env_float("SIGNALBOT_RULE_SCORE", 62.0)

# Veri güveni bu puanın altındaysa K15 kuralı notu kırar.
RULE_DATA_TRUST_PASS = env_float("SIGNALBOT_RULE_DATA_TRUST", 70.0)


# --------------------------------------------------------------
# Hız bütçesi
# --------------------------------------------------------------

# Bir coinin tam analizi bu süreyi aşmamalı. Aşarsa eldeki
# veriyle kısmi sonuç döndürülür.
# Bir coinin tam analizi bu süreyi aşmamalı. İşin kendisi
# milisaniyeler sürer; süre neredeyse tamamen ağ beklemesidir.
# Bütçe sıkı tutulur ki yavaşlayan bir kaynak fark edilsin.
ANALYSIS_BUDGET_SECONDS = env_float("SIGNALBOT_BUDGET", 2.5)


# --------------------------------------------------------------
# Haber kaynakları (açık kaynak RSS)
# --------------------------------------------------------------

NEWS_FEEDS = (
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "https://cointelegraph.com/rss"),
    ("Decrypt", "https://decrypt.co/feed"),
    ("CryptoSlate", "https://cryptoslate.com/feed/"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/feed"),
    ("The Block", "https://www.theblock.co/rss.xml"),
    ("Binance Duyuru", "https://www.binance.com/en/support/announcement/rss"),
)

NEWS_LIMIT = env_int("SIGNALBOT_NEWS_LIMIT", 40)
