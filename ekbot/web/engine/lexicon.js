/* Haber sözlüğü — tek kaynak.

   Bu dosya hem uygulama (JavaScript) hem sunucu (Python)
   tarafından okunur. `news/translate.py` dosyayı okuyup
   süslü parantezler arasındaki JSON'u ayrıştırır; böylece
   sözlük iki yerde ayrı ayrı tutulmaz ve sapamaz.

   Bu yüzden aşağıdaki nesne **geçerli JSON** olmalıdır:
   yorum satırı, tek tırnak ve sondaki virgül kullanılamaz. */

(function (root) {
    "use strict";

    root.SBLexicon = {
    "assets": {
        "bitcoin": "BTC",
        "btc": "BTC",
        "ethereum": "ETH",
        "ether": "ETH",
        "eth": "ETH",
        "solana": "SOL",
        "ripple": "XRP",
        "xrp": "XRP",
        "cardano": "ADA",
        "dogecoin": "DOGE",
        "binance coin": "BNB",
        "bnb": "BNB",
        "avalanche": "AVAX",
        "polkadot": "DOT",
        "chainlink": "LINK",
        "polygon": "POL",
        "litecoin": "LTC",
        "tron": "TRX",
        "toncoin": "TON",
        "shiba inu": "SHIB",
        "usdc": "USDC",
        "tether": "USDT",
        "usdt": "USDT"
    },

    "events": [
        {
            "tag": "hack",
            "tone": "danger",
            "any": ["hack", "hacked", "exploit", "breach", "stolen", "drained"]
        },
        {
            "tag": "yaptırım",
            "tone": "danger",
            "any": ["sanction", "sanctions", "sanctioned", "blacklist"]
        },
        {
            "tag": "dava",
            "tone": "danger",
            "any": ["lawsuit", "sues", "sued", "charges", "indicted", "fraud"]
        },
        {
            "tag": "düzenleme",
            "tone": "neutral",
            "any": ["regulation", "regulator", "regulatory", "sec ", "cftc", "mica", "compliance"]
        },
        {
            "tag": "iflas",
            "tone": "danger",
            "any": ["bankruptcy", "insolvent", "collapse", "shuts down", "winding down"]
        },
        {
            "tag": "çekim durdu",
            "tone": "danger",
            "any": ["withdrawal-only", "halts withdrawals", "pause withdrawals", "freeze"]
        },
        {
            "tag": "tasfiye",
            "tone": "danger",
            "any": ["liquidation", "liquidated", "margin call"]
        },
        {
            "tag": "satış",
            "tone": "danger",
            "any": ["selloff", "sell-off", "plunge", "plunges", "crash", "slump", "tumble", "dump"]
        },
        {
            "tag": "ralli",
            "tone": "positive",
            "any": ["rally", "rallies", "surge", "surges", "soar", "soars", "jumps", "breakout", "all-time high", "record high"]
        },
        {
            "tag": "ETF",
            "tone": "positive",
            "any": ["etf", "spot etf"]
        },
        {
            "tag": "kurumsal giriş",
            "tone": "positive",
            "any": ["institutional", "inflow", "inflows", "accumulates", "buys the"]
        },
        {
            "tag": "kesinti",
            "tone": "danger",
            "any": ["cut", "cuts", "slashes", "reduces", "downgrade", "layoffs"]
        },
        {
            "tag": "uyarı",
            "tone": "danger",
            "any": ["warned", "warns", "warning", "risk", "alert"]
        },
        {
            "tag": "çıkış",
            "tone": "danger",
            "any": ["outflow", "outflows", "withdraw", "redemptions"]
        },
        {
            "tag": "ortaklık",
            "tone": "positive",
            "any": ["partnership", "partners with", "integrates", "teams up", "distribute"]
        },
        {
            "tag": "listeleme",
            "tone": "positive",
            "any": ["listing", "lists", "listed on"]
        },
        {
            "tag": "listeden çıkarma",
            "tone": "danger",
            "any": ["delist", "delisting", "delisted"]
        },
        {
            "tag": "yükseltme",
            "tone": "positive",
            "any": ["upgrade", "mainnet", "hard fork", "launch", "launches"]
        },
        {
            "tag": "stake",
            "tone": "neutral",
            "any": ["staking", "stakers", "validator", "yield"]
        },
        {
            "tag": "hedef fiyat",
            "tone": "neutral",
            "any": ["price target", "forecast", "predicts", "projection"]
        },
        {
            "tag": "faiz / makro",
            "tone": "neutral",
            "any": ["federal reserve", "fed ", "interest rate", "inflation", "cpi", "jobs report", "dollar"]
        },
        {
            "tag": "madencilik",
            "tone": "neutral",
            "any": ["mining", "miner", "miners", "hashrate"]
        },
        {
            "tag": "balina",
            "tone": "neutral",
            "any": ["whale", "whales", "large holder"]
        },
        {
            "tag": "stablecoin",
            "tone": "neutral",
            "any": ["stablecoin", "depeg", "peg"]
        }
    ],

    "patterns": [
        {
            "match": "^why (.+) looks like (.+)$",
            "build": "{1} neden {2} gibi görünüyor"
        },
        {
            "match": "^why (.+)$",
            "build": "{1} — nedeni"
        },
        {
            "match": "^(.+) plans to (.+)$",
            "build": "{1}, {2} planlıyor"
        },
        {
            "match": "^(.+) sees (.+)$",
            "build": "{1}, {2} öngörüyor"
        },
        {
            "match": "^(.+) expects (.+)$",
            "build": "{1}, {2} bekliyor"
        },
        {
            "match": "^(.+) says (.+)$",
            "build": "{1}: {2}"
        },
        {
            "match": "^(.+) warns (.+)$",
            "build": "{1} uyardı: {2}"
        },
        {
            "match": "^(.+) warned to (.+) as (.+)$",
            "build": "{3} nedeniyle {1} için uyarı: {2}"
        },
        {
            "match": "^(.+) face (.+) as (.+)$",
            "build": "{3} nedeniyle {1} {2} ile karşı karşıya"
        },
        {
            "match": "^(.+) faces (.+)$",
            "build": "{1}, {2} ile karşı karşıya"
        },
        {
            "match": "^(.+) face (.+)$",
            "build": "{1}, {2} ile karşı karşıya"
        },
        {
            "match": "^(.+) launches (.+)$",
            "build": "{1}, {2} başlattı"
        },
        {
            "match": "^(.+) announces (.+)$",
            "build": "{1}, {2} duyurdu"
        },
        {
            "match": "^(.+) partners with (.+)$",
            "build": "{1}, {2} ile ortaklık kurdu"
        },
        {
            "match": "^(.+) sets (.+)$",
            "build": "{1}, {2} belirledi"
        },
        {
            "match": "^(.+) hits (.+)$",
            "build": "{1}, {2} seviyesine ulaştı"
        },
        {
            "match": "^(.+) jumps (.+)$",
            "build": "{1} yükseldi: {2}"
        },
        {
            "match": "^(.+) falls (.+)$",
            "build": "{1} geriledi: {2}"
        },
        {
            "match": "^(.+) after (.+)$",
            "build": "{2} sonrası {1}"
        },
        {
            "match": "^(.+) as (.+)$",
            "build": "{2} nedeniyle {1}"
        },
        {
            "match": "^(.+) amid (.+)$",
            "build": "{2} ortamında {1}"
        },
        {
            "match": "^how (.+)$",
            "build": "{1} — nasıl"
        },
        {
            "match": "^(.+) to (.+)$",
            "build": "{1}, {2}"
        }
    ],

    "phrases": {
        "all-time high": "tüm zamanların zirvesi",
        "record high": "rekor seviye",
        "price target": "hedef fiyat",
        "prediction market": "tahmin piyasası",
        "prediction markets": "tahmin piyasaları",
        "withdrawal-only mode": "yalnızca para çekme moduna",
        "withdrawal-only": "yalnızca para çekme",
        "pull funds": "paralarını çekmeleri",
        "pull their funds": "paralarını çekmeleri",
        "growth cycle": "büyüme döngüsü",
        "yield cuts": "getiri kesintisi",
        "interest rate": "faiz oranı",
        "interest rates": "faiz oranları",
        "federal reserve": "Merkez Bankası",
        "spot etf": "spot ETF",
        "market cap": "piyasa değeri",
        "trading volume": "işlem hacmi",
        "order book": "emir defteri",
        "hard fork": "sert çatallanma",
        "smart contract": "akıllı sözleşme",
        "private key": "özel anahtar",
        "crypto platform": "kripto platformu",
        "crypto exchange": "kripto borsası",
        "crypto market": "kripto piyasası",
        "digital asset": "dijital varlık",
        "digital assets": "dijital varlıklar",
        "asset manager": "varlık yöneticisi",
        "treasury firm": "hazine şirketi",
        "short squeeze": "açığa satış sıkışması",
        "bear market": "ayı piyasası",
        "bull market": "boğa piyasası",
        "sell-off": "satış dalgası",
        "buy the dip": "düşüşten alım",
        "profit taking": "kâr realizasyonu",
        "market maker": "piyasa yapıcı",
        "law enforcement": "kolluk kuvvetleri",
        "class action": "toplu dava",
        "vote against": "karşı oy"
    },

    "function_words": {
        "the": "",
        "a": "",
        "an": "",
        "of": "",
        "is": "",
        "are": "",
        "was": "",
        "were": "",
        "be": "",
        "been": "",
        "will": "",
        "its": "kendi",
        "their": "kendi",
        "his": "kendi",
        "her": "kendi",
        "and": "ve",
        "or": "veya",
        "but": "ama",
        "with": "ile",
        "without": "olmadan",
        "for": "için",
        "from": "kaynaklı",
        "in": "içinde",
        "on": "üzerinde",
        "at": "seviyesinde",
        "by": "tarafından",
        "over": "aşan",
        "under": "altında",
        "before": "öncesi",
        "during": "sırasında",
        "than": "göre",
        "more": "daha fazla",
        "less": "daha az",
        "not": "değil",
        "no": "yok",
        "it": "",
        "that": "",
        "this": "bu",
        "these": "bu",
        "those": "o",
        "has": "",
        "have": "",
        "had": "",
        "can": "olabilir",
        "could": "olabilir",
        "may": "olabilir",
        "might": "olabilir",
        "should": "gerekir",
        "would": "",
        "to": "",
        "as": "olarak",
        "into": "",
        "through": "üzerinden",
        "about": "hakkında",
        "after": "sonrası",
        "amid": "ortamında"
    },

    "words": {
        "crypto": "kripto",
        "cryptocurrency": "kripto para",
        "cryptocurrencies": "kripto paralar",
        "blockchain": "blok zinciri",
        "exchange": "borsa",
        "exchanges": "borsalar",
        "token": "token",
        "tokens": "tokenlar",
        "coin": "coin",
        "coins": "coinler",
        "wallet": "cüzdan",
        "wallets": "cüzdanlar",
        "users": "kullanıcılar",
        "user": "kullanıcı",
        "investors": "yatırımcılar",
        "investor": "yatırımcı",
        "traders": "yatırımcılar",
        "trader": "yatırımcı",
        "stakers": "stake edenler",
        "miners": "madenciler",
        "miner": "madenci",
        "whales": "balinalar",
        "whale": "balina",
        "regulators": "düzenleyiciler",
        "regulator": "düzenleyici",
        "government": "hükümet",
        "sanctions": "yaptırımlar",
        "sanction": "yaptırım",
        "lawsuit": "dava",
        "fraud": "dolandırıcılık",
        "hack": "saldırı",
        "hacked": "saldırıya uğradı",
        "exploit": "açık istismarı",
        "breach": "ihlal",
        "bankruptcy": "iflas",
        "collapse": "çöküş",
        "rally": "ralli",
        "surge": "sıçrayış",
        "surges": "sıçradı",
        "soars": "fırladı",
        "plunge": "sert düşüş",
        "plunges": "sert düştü",
        "crash": "çöküş",
        "slump": "gerileme",
        "tumble": "düşüş",
        "gains": "kazançlar",
        "losses": "kayıplar",
        "inflows": "girişler",
        "inflow": "giriş",
        "outflows": "çıkışlar",
        "outflow": "çıkış",
        "withdrawal": "para çekme",
        "withdrawals": "para çekme işlemleri",
        "deposit": "yatırma",
        "deposits": "yatırmalar",
        "liquidation": "tasfiye",
        "liquidations": "tasfiyeler",
        "leverage": "kaldıraç",
        "volatility": "oynaklık",
        "supply": "arz",
        "demand": "talep",
        "revenue": "gelir",
        "profit": "kâr",
        "loss": "zarar",
        "growth": "büyüme",
        "adoption": "benimsenme",
        "partnership": "ortaklık",
        "listing": "listeleme",
        "delisting": "listeden çıkarma",
        "upgrade": "yükseltme",
        "mainnet": "ana ağ",
        "testnet": "test ağı",
        "staking": "stake",
        "yield": "getiri",
        "validator": "doğrulayıcı",
        "validators": "doğrulayıcılar",
        "mining": "madencilik",
        "hashrate": "hesaplama gücü",
        "stablecoin": "stablecoin",
        "stablecoins": "stablecoinler",
        "depeg": "sabitin kopması",
        "inflation": "enflasyon",
        "recession": "resesyon",
        "dollar": "dolar",
        "billion": "milyar",
        "million": "milyon",
        "trillion": "trilyon",
        "million-dollar": "milyon dolarlık",
        "brokerages": "aracı kurumlar",
        "brokerage": "aracı kurum",
        "platform": "platform",
        "protocol": "protokol",
        "network": "ağ",
        "fund": "fon",
        "funds": "fonlar",
        "buy": "alım",
        "buys": "satın alıyor",
        "sell": "satış",
        "sells": "satıyor",
        "holds": "elinde tutuyor",
        "warned": "uyarıldı",
        "warns": "uyarıyor",
        "immediately": "acilen",
        "reportedly": "iddiaya göre",
        "approved": "onaylandı",
        "rejected": "reddedildi",
        "delayed": "ertelendi",
        "launch": "lansman",
        "new": "yeni",
        "first": "ilk",
        "biggest": "en büyük",
        "largest": "en büyük",
        "record": "rekor",
        "against": "karşı",
        "into": "",
        "force": "zorluyor",
        "forces": "zorluyor",
        "through": "üzerinden",
        "distribute": "dağıtacak",
        "protect": "korumak",
        "fights": "mücadele ediyor",
        "looks like": "gibi görünüyor",
        "cuts": "kesintileri",
        "institutional": "kurumsal",
        "hit": "ulaştı",
        "hits": "ulaştı",
        "sets": "belirledi",
        "set": "belirledi",
        "firm": "şirketi",
        "company": "şirketi",
        "revenue": "geliri",
        "vote": "oy",
        "demand": "talep",
        "market": "piyasası",
        "markets": "piyasaları",
        "plans": "planlıyor",
        "sees": "öngörüyor",
        "expects": "bekliyor",
        "faces": "karşı karşıya",
        "fights": "mücadele ediyor",
        "protect": "korumaya",
        "pull": "çekmek",
        "mode": "moduna",
        "eu": "AB",
        "us": "ABD",
        "uk": "Birleşik Krallık",
        "sec": "SEC",
        "etf": "ETF",
        "etfs": "ETF'ler",
        "report": "rapor",
        "study": "araştırma",
        "survey": "anket",
        "deal": "anlaşma",
        "bid": "teklif",
        "offer": "teklif",
        "cap": "tavan",
        "high": "zirve",
        "low": "dip",
        "top": "en üst",
        "amount": "tutar",
        "price": "fiyat",
        "prices": "fiyatlar",
        "value": "değer",
        "share": "pay",
        "shares": "paylar",
        "stock": "hisse",
        "stocks": "hisseler",
        "bank": "banka",
        "banks": "bankalar",
        "fed": "Merkez Bankası",
        "court": "mahkeme",
        "judge": "hâkim",
        "ban": "yasak",
        "bans": "yasaklıyor",
        "allows": "izin veriyor",
        "warning": "uyarı",
        "risk": "risk",
        "risks": "riskler",
        "cut": "kesinti",
        "boost": "artış",
        "drop": "düşüş",
        "rise": "yükseliş",
        "rises": "yükseliyor",
        "falls": "düşüyor",
        "climbs": "tırmanıyor",
        "slides": "geriliyor",
        "holders": "sahipler",
        "holder": "sahibi",
        "traders": "yatırımcılar",
        "team": "ekip",
        "founder": "kurucu",
        "ceo": "genel müdür"
    }
};
})(typeof globalThis !== "undefined" ? globalThis : this);
