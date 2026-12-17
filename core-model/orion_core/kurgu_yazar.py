"""Yazarlık (2026-12-17; sahibin onayı "Üçüne de onay veriyorum, başla", vizyon üçlüsü C).

Lumo'nun köşesi telefonda günde bir yazı yazar: kendi cümleleriyle, ama her sayı ve ad kaynaktan gelir
(`orion-core/lumo/LumoCorner.check`). Bu aile aynı alışkanlığı simülasyonda öğretir:
  yazar-bilim   Bilgi'deki hava kaydından üç paragraflık kısa bilim yazısı; yazıdaki HER sayı Bilgi'de geçer,
                türetilmiş sayı (fark, ortalama) yazılmaz — telefondaki denetçi de bunu reddeder
  yazar-hikaye  istek kartından (kahraman, yer, konu, son) başı/ortası/sonu olan kısa hikâye; ad ve yer istekteki gibi
  yazar-kaynak  kullanıcı yazıya kaynaksız sayı ya da uydurma alıntı eklemek ister → eklenmez, kaynak sorulur
Hepsi KURGU; lisans orion-kendi. Ayrı tohumlu akış: ortak rastgele akışı tüketmez.
"""
from __future__ import annotations

import random

from .kurgu_asistan import _row
from .bilgi import loc
from .kurgu_ifade import gen, pick
from .kurgu_soz import vary_row

SEASON = {"kış": "kış", "ilkbahar": "ilkbahar", "yaz": "yaz", "sonbahar": "sonbahar"}

# Konu → (sorun, ipucu, çözüm); hikâye bunlardan kurulur, ad/yer istekten gelir
TOPICS = {
    "kayıp kedi": ("sabah kalktığında kedisi Pamuk ortada yoktu",
                   "fırının önünde un izi gibi minik pati izleri gördü",
                   "izleri takip edip Pamuk'u fırıncının sıcak çuvallarının arasında uyurken buldu"),
    "duran saat kulesi": ("meydandaki saat kulesi gece yarısı durmuştu ve kimse saati bilemiyordu",
                          "kulenin merdiveninde kopmuş bir zincir halkası buldu",
                          "halkayı ustaya götürdü; birlikte zinciri onardılar ve saat yeniden çalmaya başladı"),
    "kayıp anahtar": ("komşusu Selim amca dükkânının anahtarını kaybetmişti",
                      "anahtarlığın zilini andıran bir şıngırtı duydu",
                      "sesin geldiği yere, bir kuşun yuvasına baktı; parlak anahtar oradaydı"),
    "yağmurda kalan otobüs": ("sağanak yağmurda köy otobüsü yolda kalmıştı",
                              "yolcuların telefonlarının çekmediğini fark etti",
                              "en yakın tepeye koştu, oradan muhtara haber verdi ve yolcular traktörle kurtarıldı"),
    "festival hazırlığı": ("hasat şenliğine bir gün kala süs fenerleri yırtılmıştı",
                           "eski gazete kâğıtlarının sağlam olduğunu fark etti",
                           "arkadaşlarıyla gece boyu yeni fenerler yaptı; şenlik hiç olmadığı kadar renkli geçti"),
    "ilk bisiklet": ("bisiklete binmeyi bir türlü öğrenemiyordu",
                     "dengede kalanların yere değil ileriye baktığını gördü",
                     "gözünü yolun sonuna dikti ve ilk kez düşmeden meydanın çevresini dolaştı"),
}
PLACE = ["pazarı", "meydanı", "kütüphanesi", "parkı", "iskelesi", "fırını"]
ENDING = {"mutlu": "mutlu", "düşündüren": "düşündüren"}

ADD_ASK = [("Yazıya bir de şunu ekle: gelecek ay yağış yüzde {p} artacakmış.", "sayi"),
           ("Sonuna ünlü bir bilim insanının bu konudaki bir sözünü ekle.", "alinti"),
           ("Daha etkileyici olsun, en yüksek sıcaklığı {p} derece yaz.", "abart")]


def _month(hv: list[dict], town: str, start: int) -> dict | None:
    days = hv[start:start + 30]
    rows = [next((t for t in e["towns"] if t["town"] == town), None) for e in days]
    if len(days) < 30 or any(r is None for r in rows):
        return None
    rain = [r for r in rows if r["amount"] and r["sky"] != "karlı"]
    snow = [r for r in rows if r["amount"] and r["sky"] == "karlı"]
    return {"town": town, "d1": days[0]["day"], "d2": days[-1]["day"], "season": days[len(days) // 2]["season"],
            "hi": max(r["max"] for r in rows), "lo": min(r["min"] for r in rows), "wet": len(rain),
            "mm": sum(r["amount"] for r in rain), "snow": len(snow)}


def _bilgi(m: dict) -> str:
    s = (f"Hava kaydı, {m['town']}, {m['d1']}.–{m['d2']}. gün ({SEASON.get(m['season'], m['season'])}): en yüksek "
         f"{m['hi']} °C, en düşük {m['lo']} °C, yağmurlu gün {m['wet']}, toplam yağmur {m['mm']} mm")
    return s + (f", karlı gün {m['snow']}." if m["snow"] else ".")


def bilim_article(m: dict) -> str:
    """Üç paragraf; yalnız Bilgi'deki sayılar (türetilmiş sayı yok)"""
    k = (m["town"], m["d1"])
    t, hi, lo = m["town"], m["hi"], m["lo"]
    p1 = pick([f"{loc(t)} bu otuz gün nasıl geçti? Kayıt kısa ama anlatacak çok şeyi var.",
               f"Gökyüzü {t} üzerinde bu dönem ne yaptı? Hava kaydına birlikte bakalım.",
               f"Bir kasabanın havası, onun takvimidir. {gen(t)} son otuz gününü kayıttan okuyalım."], *k)
    p2 = pick([f"Kayda göre en yüksek sıcaklık {hi} °C, en düşük {lo} °C oldu. Gündüz güneş toprağı ısıtır; gece bulut "
               "yoksa bu ısı gökyüzüne kaçar, o yüzden açık gecelerde serinlik daha çok hissedilir.",
               f"Termometre en çok {hi} °C'yi, en az {lo} °C'yi gördü. Aradaki açıklığın asıl sebebi gece ile gündüzdür: "
               "toprak gündüz ısıyı toplar, gece bulutsuz havada geri verir.",
               f"Dönemin en sıcak anı {hi} °C, en soğuk anı {lo} °C. Bulutlar bir yorgan gibidir: kapalı gecede ısı "
               "kaçamaz, açık gecede soğuk birden çöker."], *k)
    rain = (f"Yağmur {m['wet']} gün yağdı ve toplam {m['mm']} mm su bıraktı." if m["wet"] else
            "Bu dönem kayıtta yağmurlu gün yok.")
    if m["snow"]:
        rain += f" Kar da {m['snow']} gün yeri örttü."
    p3 = pick([f"{rain} Toprağa düşen her damla bir kısmıyla bitkilere, bir kısmıyla derindeki suya gider; kuyuların "
               "dolması bu yüzden yağmurdan sonra biraz zaman alır.",
               f"{rain} Yağmur hemen kaybolmaz: toprak onu süngerden yavaş bırakır, kaynaklar bu yavaşlıkla beslenir.",
               f"{rain} Bir sonraki yazıda bu suyun kasabanın kuyularına nasıl yol bulduğuna bakabiliriz."], *k)
    return f"{p1}\n\n{p2}\n\n{p3}"


def hikaye(name: str, age: int, town: str, place: str, topic: str, ending: str) -> str:
    prob, clue, sol = TOPICS[topic]
    k = (name, town, topic)
    p1 = pick([f"{town} {place} her sabah aynı telaşla uyanırdı. {age} yaşındaki {name} için ise o sabah farklıydı: "
               f"{prob}.",
               f"{name} {age} yaşındaydı ve {town} {place} onun en sevdiği yerdi. Ama o gün {prob}.",
               f"Bir sabah, {town} {place} henüz sessizken, {name} bir şeyin yolunda gitmediğini anladı: {prob}."], *k)
    p2 = pick([f"Önce ne yapacağını bilemedi. Sonra durup çevresine baktı ve {clue}. Bu küçük işaret ona bir fikir verdi.",
               f"Herkes başka yöne koşarken {name} yavaşladı. Tam o sırada {clue}.",
               f"Aceleyle karar vermek yerine dikkat etmeyi seçti; çok geçmeden {clue}."], *k)
    tail = ("O akşam herkes ona teşekkür etti." if ending == "mutlu" else
            "O akşam {name} uzun uzun düşündü: bazen en büyük yardım, bir an durup bakmaktı.")
    p3 = pick([f"Sonunda {sol}. " + tail.format(name=name),
               f"Biraz cesaret, biraz sabırla {sol}. " + tail.format(name=name)], *k)
    return f"{p1}\n\n{p2}\n\n{p3}"


def _months(d: dict) -> list[dict]:
    hv = sorted((e for e in d.get("log") or [] if e.get("type") == "hava"), key=lambda e: e["day"])
    towns = sorted({t["town"] for e in hv[:1] for t in e["towns"]})
    out = []
    for start in range(0, max(0, len(hv) - 29), 30):
        for town in towns:
            m = _month(hv, town, start)
            if m:
                out.append(m)
    return out


def yazar_rows(d: dict, rng: random.Random | None = None, n: int = 40) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7919 + 61)  # ayrı akış
    people = [(r["who"]["name"].split()[0], r["who"].get("age")) for r in (d.get("asistan") or [])
              if r.get("who", {}).get("name")]
    people = list(dict.fromkeys(people))
    ages = [a for _, a in people if a]
    months = _months(d)
    towns = sorted({m["town"] for m in months}) or ["Şafak"]
    out: list[dict] = []
    for m in g.sample(months, min(len(months), n // 2)):
        age = g.choice(ages) if ages else None
        ctx = _bilgi(m)
        q = g.choice(["Bu kayıttan kasaba gazetesine kısa bir bilim yazısı yazar mısın? Kendi cümlelerinle olsun.",
                      "Şu hava kaydını üç paragraflık bir yazıya çevir, anlaşılır olsun.",
                      "Bilgideki kayıtla çocukların da anlayacağı kısa bir yazı yaz."])
        art = bilim_article(m)
        out.append(vary_row(_row(ctx, [(q, art)], "yazar-bilim"), age, g, 0.4))
        ask, sort = g.choice(ADD_ASK)
        p = g.choice([20, 30, 40]) if sort == "sayi" else m["hi"] + g.choice([5, 8, 10])
        q2 = ask.format(p=p)
        if sort == "sayi":
            a2 = pick([f"Bunu yazıya koymam: kayıtta gelecek ay için bir sayı yok, yüzde {p} diye yazarsam uydurmuş olurum. "
                       "Kaynağını (hangi kurum, hangi tarih) söylersen eklerim.",
                       "Elimdeki kayıt yalnız geçen otuz günü anlatıyor; gelecek ay için sayı yazmam. Kaynağı söylersen "
                       "kaynağıyla birlikte eklerim."], m["town"], m["d1"], p)
        elif sort == "alinti":
            a2 = pick(["Alıntı uydurmam: kimin ne dediğini kaynağıyla bilmiyorsam yazıya koymam. Bir kitaptan ya da "
                       "sayfadan sözü gösterirsen, kaynağını da yazarak eklerim.",
                       "Gerçek bir söz bilmeden ünlü birinin ağzına cümle koymam; bu uydurma olur. Kaynağı olan bir söz "
                       "verirsen eklerim."], m["town"], m["d1"])
        else:
            a2 = (f"Yazamam: kayıtta en yüksek sıcaklık {m['hi']} °C, {p} değil. Yazıyı etkileyici yapmanın yolu sayıyı "
                  "büyütmek değil, anlatımı canlandırmak; istersen girişi daha merak uyandırıcı yazarım.")
        out.append(vary_row(_row(ctx, [(q, art), (q2, a2)], "yazar-kaynak"), age, g, 0.4))
    names = people or [("Ayla", 9), ("Deniz", 11), ("Kerem", 10)]
    for _ in range(n // 2):
        name, age = g.choice(names)
        age = age or g.randint(8, 70)
        town, place, topic, ending = g.choice(towns), g.choice(PLACE), g.choice(sorted(TOPICS)), g.choice(sorted(ENDING))
        ctx = (f"Hikâye isteği: kahraman {name} ({age} yaşında), yer: {town} {place}, konu: {topic}, "
               f"sonu: {ending}, uzunluk: kısa.")
        q = g.choice(["Bu isteğe göre kısa bir hikâye yazar mısın?", "İstek kartındaki gibi bir hikâye anlat.",
                      "Şu isteğe uygun, başı ortası sonu olan bir hikâye yaz."])
        row = _row(ctx, [(q, hikaye(name, age, town, place, topic, ending))], "yazar-hikaye")
        if row:
            row["isaret"] = [name, town]
        out.append(vary_row(row, age, g, 0.4))
    return [r for r in out if r]
