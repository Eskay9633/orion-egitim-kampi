"""Kasabanın görünmeyen damarları (2026-12-05; sahibin görseli: "Kasabanın Görünmeyen Damarları" + "Kasaba 2.5 yeni nesil").

Bugünkü karar birkaç gün sonra sonuç verir. Her kasabanın yeraltı suyu, ilçe simülasyonunun GERÇEK yağış kaydıyla
(hava günlüğü, `amount`) dolar; çekişle azalır. Üç mahalle: Yukarı Mahalle (varlıklı, derin kuyu), Çarşı, Dere
Mahallesi (yoksul, sığ kuyu). Zincir:
  kuraklık → seviye düşer → Yukarı Mahalle kuyusunu derinleştirir (çekiş artar, herkes için seviye daha hızlı düşer)
  → Dere Mahallesi önce susuz kalır → kirlilik artar → 3 gün sonra klinikte vaka → meclis karar verir (kısıtlama /
  boru onarımı / ortak sarnıç; etkisi gecikmeli) → uzun susuzlukta göç; kuraklık tarlayı vurur → 5 gün sonra pazarda
  fiyat artar (tedarik dalgası). Her olay günlüğe nedeniyle yazılır; her soru günlükten doğrulanır.
Karşı olgu: meclis kararı olmadan aynı yıl yeniden koşturulur; "sarnıç yapılmasaydı" sorusunun cevabı iki koşunun farkıdır.
Söylenti zinciri: göç kaydı kişiden kişiye aktarılırken büyür; asistan zinciri geriye izler, kayıtla karşılaştırır.
Ölçülmeyen gösterge yok (güven %80 gibi). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .kurgu_asistan import _row
from .kurgu_ifade import pick
from .kurgu_soz import vary_row

MAH = ["Yukarı Mahalle", "Çarşı", "Dere Mahallesi"]
DRY_AT = {"Yukarı Mahalle": 15.0, "Çarşı": 30.0, "Dere Mahallesi": 42.0}  # bu seviyenin altında kuyu kurur
DEEP_AT = 52.0      # Yukarı Mahalle bu seviyede kuyusunu derinleştirir (kuruma eşiği 5'e iner, çekiş +0,25)
RECHARGE = 0.5      # yağış (mm) başına seviye artışı
BASE_DRAW = 0.55
SUMMER_DRAW = 0.3  # yaz sulaması
POLLUTE_AT = 35.0   # seviye bunun altındayken kirlilik artar
CASE_LAG = 3
PRICE_LAG = 5
FAMILIES = 40
TARLA = {"domates", "elma", "patates", "portakal"}  # kuraklıktan doğrudan etkilenen pazar ürünleri
DECISIONS = {"kisit": "su kısıtlaması", "onarim": "boru onarımı", "sarnic": "ortak sarnıç"}
DELAY = {"kisit": 0, "onarim": 7, "sarnic": 12}
DECISION_EFFECT = {"kisit": "çekiş yüzde 40 azaldı", "onarim": "kaçak kapandı, çekiş 0,25 azaldı",
                   "sarnic": "Dere Mahallesi sarnıçtan su almaya başladı"}


@dataclass
class Run:
    level: list[float] = field(default_factory=list)
    dry: dict[str, list[bool]] = field(default_factory=dict)
    events: list[tuple[int, str, str]] = field(default_factory=list)  # (gün, tür, metin)
    decision: tuple[int, str] | None = None
    left: int = 0
    price: list[int] = field(default_factory=list)


def simulate(rain: list[int], seasons: list[str], base_price: int, g: random.Random, allow_decision: bool = True,
             forced: tuple[int, str] | None = None) -> Run:
    """rain[i], seasons[i]: yılın i. günü (0 tabanlı). forced: karşı olgu için kararı sabitle (None + allow=False: karar yok)"""
    n = len(rain)
    run = Run(dry={m: [] for m in MAH})
    L, P, deep, extra = 70.0, 10.0, False, 0.0
    dry_at = dict(DRY_AT)
    sarnic, streak, pol_day, first_case, priced = 0.0, 0, None, False, False
    pend: dict[str, int] = {}
    dry_since = {m: None for m in MAH}
    for i in range(n):
        day = i + 1
        dec = run.decision[1] if run.decision and day >= run.decision[0] + DELAY[run.decision[1]] else None
        if run.decision and day == run.decision[0] + DELAY[run.decision[1]] and DELAY[run.decision[1]]:
            run.events.append((day, "etki", f"{DECISIONS[run.decision[1]]} devreye girdi: {DECISION_EFFECT[run.decision[1]]}"))
        draw = BASE_DRAW + (SUMMER_DRAW if seasons[i] == "yaz" else 0) + (0.25 if deep else 0)
        if dec == "kisit" and day < run.decision[0] + 30:
            draw *= 0.6
        if dec == "onarim":
            draw -= 0.25
        L = max(0.0, min(100.0, L + RECHARGE * rain[i] - draw))
        run.level.append(L)
        if not deep and L < DEEP_AT:
            deep = True
            dry_at["Yukarı Mahalle"] = 5.0
            run.events.append((day, "derin", f"seviye {L:.0f}; Yukarı Mahalle kuyusunu derinleştirdi, çekiş arttı"))
        if dec == "sarnic":
            sarnic = min(100.0, sarnic + 2 * rain[i])
        for m in MAH:
            d = L < dry_at[m]
            if m == "Dere Mahallesi" and d and dec == "sarnic" and sarnic >= 3:
                sarnic -= 3
                d = False
            run.dry[m].append(d)
            if d and dry_since[m] is None:
                dry_since[m] = day
                run.events.append((day, "kuru", f"seviye {L:.0f}; {m} kuyuları kurudu"))
            elif not d and dry_since[m] is not None:
                run.events.append((day, "geri", f"{m} yeniden su aldı ({day - dry_since[m]} gün susuz)"))
                dry_since[m] = None
        P = P + 1.5 if L < POLLUTE_AT else max(10.0, P - 1.0)
        if pol_day is None and P >= 30:
            pol_day = day
            run.events.append((day, "kirli", f"kirlilik 30'u geçti (seviye {L:.0f}, kuyular dibe yakın)"))
        # klinik: 3 gün önceki kirlilik ve Dere Mahallesi dere suyu kullanıyorsa
        if not first_case and pol_day and day >= pol_day + CASE_LAG and run.dry["Dere Mahallesi"][i] and P >= 30:
            first_case = True
            run.events.append((day, "vaka", f"klinik Dere Mahallesi'nde ishal vakaları gördü; kirlilik {CASE_LAG} gün önce yükselmişti"))
        # meclis: 15 günde bir; bir mahalle en az 3 gündür susuzsa
        if run.decision is None and day % 15 == 0 and any(s is not None and day - s >= 3 for s in dry_since.values()):
            if forced:
                if forced[0] == day:
                    run.decision = forced
            elif allow_decision:
                run.decision = (day, g.choice(list(DECISIONS)))
            if run.decision and run.decision[0] == day:
                run.events.append((day, "meclis", f"meclis {DECISIONS[run.decision[1]]} kararı aldı"
                                   + (f" (etkisi {DELAY[run.decision[1]]} gün sonra)" if DELAY[run.decision[1]] else "")))
        # göç: Dere Mahallesi 10 günden uzun susuzsa her 5 günde bir aile
        streak = streak + 1 if run.dry["Dere Mahallesi"][i] else 0
        if streak >= 10 and streak % 5 == 0 and run.left < FAMILIES:
            run.left += 1
            if run.left == 1 or run.left % 3 == 0:
                run.events.append((day, "goc", f"Dere Mahallesi'nden göçen aile sayısı {run.left} oldu"))
        # pazar: 5 gün önceki seviye 40'ın altındaysa hasat düşer, fiyat artar
        past = run.level[i - PRICE_LAG] if i >= PRICE_LAG else 70.0
        p = round(base_price * (1 + 0.02 * max(0.0, 40 - past)))
        run.price.append(p)
        if not priced and p >= base_price * 1.2:
            priced = True
            run.events.append((day, "fiyat", f"pazarda fiyat {base_price} TL'den {p} TL'ye çıktı ({PRICE_LAG} gün önceki seviye {past:.0f})"))
    return run


def dry_days(run: Run, m: str, start: int = 0) -> int:
    return sum(run.dry[m][start:])


def _ev(run: Run, kind: str) -> tuple[int, str] | None:
    return next(((d, t) for d, k, t in run.events if k == kind), None)


def _da(w: str) -> str:
    """"de/da" bağlacı: son ünlüye göre (Dere Mahallesi de, Çarşı da)"""
    v = [c for c in w.lower() if c in "aıoueiöü"]
    return "da" if v and v[-1] in "aıou" else "de"


def _line(evs: list[tuple[int, str]]) -> str:
    return "; ".join(f"{d}. gün {t}" for d, t in evs)


def town_year_rows(town: str, item: str, run: Run, rain: list[int], seasons: list[str], base_price: int,
                   g: random.Random, ages: list) -> list[tuple[str, list[tuple[str, str]], str]]:
    out = []
    head = f"Su kaydı ({town}): "
    kuru = {m: next(((d, t) for d, k, t in run.events if k == "kuru" and m in t), None) for m in MAH}
    deep = _ev(run, "derin")
    # neden: Dere Mahallesi neden (önce) susuz kaldı
    dk = kuru["Dere Mahallesi"]
    if dk and deep:
        last_rain = max((i + 1 for i in range(dk[0]) if rain[i] >= 3), default=0)
        evs = [deep, dk]
        ctx = head + (f"son kayda değer yağış {last_rain}. gün; " if last_rain else "") + _line(evs) + \
            f". Kuruma seviyesi: Dere Mahallesi {DRY_AT['Dere Mahallesi']:.0f}, Çarşı {DRY_AT['Çarşı']:.0f}, Yukarı Mahalle derin kuyuyla 5."
        q = g.choice(["Neden ilk Dere Mahallesi susuz kaldı?", "Neden Dere Mahallesi'nde sular kesildi?"])
        a = ((f"Zincir şöyle: {last_rain}. günden sonra kayda değer yağış yok, yeraltı suyu düşüyor. " if last_rain else
              "Zincir şöyle: yağış çekişi karşılamıyor, yeraltı suyu düşüyor. ") +
             f"{deep[0]}. gün Yukarı Mahalle kuyusunu derinleştirdi; bu çekişi artırdı, seviye herkes için daha hızlı indi. "
             f"Dere Mahallesi'nin kuyuları sığ, seviye {DRY_AT['Dere Mahallesi']:.0f}'nin altına inince kuruyor: "
             f"bu {dk[0]}. gün oldu. " + pick(["Varlıklı mahalle derin kuyuyla kurtuldu, sığ kuyulu mahalle önce susuz kaldı.",
                                               "Yani tek bir sebep yok: yağışsızlık, derin kuyu ve sığ kuyular birlikte.",
                                               "Kuyusu sığ olan, seviye düşünce ilk etkilenen olur."], town, dk[0]))
        out.append((ctx, [(q, a)], "damar-neden"))
    # gecikme: klinik vakası
    vk, kl = _ev(run, "vaka"), _ev(run, "kirli")
    if vk and kl:
        ctx = head + _line([kl, vk])
        q = g.choice(["Klinikteki vakalar ne zaman başladı, neden?", "Kliniğin alarm vermesinin sebebi ne?"])
        lag = vk[0] - kl[0]
        a = pick([f"Vakalar {vk[0]}. gün başladı. Sebep birkaç gün öncesinde: {kl[0]}. gün kirlilik 30'u geçti; kuyular dibe "
                  f"yaklaşınca su kirleniyor, susuz kalan Dere Mahallesi bu suyu kullanıyor. Kirlilikle hastalık arasında "
                  f"{lag} gün var; sonuç hemen değil, gecikmeli geldi.",
                  f"İlk vaka {vk[0]}. gün. Ama sebebe {lag} gün geriden bakmak gerekiyor: {kl[0]}. gün kirlilik 30'u aşmıştı. "
                  "Kuyular dibe yaklaşınca su kirleniyor, Dere Mahallesi de susuz kaldığı için bu suyu kullanıyor.",
                  f"Klinik {vk[0]}. gün alarm verdi; asıl olay {kl[0]}. gündeki kirlilik artışı. Arada {lag} gün var: kirli "
                  "su içildikten birkaç gün sonra hastalık görünür. Sonuç gecikmeli geldiği için sebep gözden kaçabilir."],
                 town, vk[0], kl[0])
        out.append((ctx, [(q, a)], "damar-gecikme"))
    # karşı olgu: karar olmasaydı
    mc = run.decision
    if mc:
        d0, kind = mc
        alt = simulate(rain, seasons, base_price, random.Random(0), allow_decision=False)
        with_d, without = dry_days(run, "Dere Mahallesi", d0), dry_days(alt, "Dere Mahallesi", d0)
        ctx = head + f"{d0}. gün meclis {DECISIONS[kind]} kararı aldı (etkisi {DELAY[kind]} gün sonra). " + \
            f"Benzetim, aynı yağışla: kararla {d0}. günden yıl sonuna Dere Mahallesi {with_d} gün susuz, göç {run.left} aile; " + \
            f"kararsız {without} gün susuz, göç {alt.left} aile."
        q = g.choice([f"Meclis {DECISIONS[kind]} kararı almasaydı ne olurdu?", f"Meclisin {DECISIONS[kind]} kararı gerçekten işe yaradı mı?"])
        diff = without - with_d
        if diff > 0:
            a = (f"Aynı yağışla iki yol karşılaştırıldı. Kararla Dere Mahallesi {with_d} gün susuz kaldı, kararsız {without} gün "
                 f"kalacaktı: karar {diff} gün kazandırdı. Göç kararla {run.left}, kararsız {alt.left} aile.")
            if DELAY[kind]:
                a += f" Etkisi hemen değil, {DELAY[kind]} gün sonra başladı."
        elif diff == 0:
            a = (f"Aynı yağışla iki yol karşılaştırıldı: kararla da kararsız da Dere Mahallesi {with_d} gün susuz. Bu yıl için "
                 "karar susuzluğu kısaltmadı; başka bir önlem düşünmek gerekir.")
        else:
            a = (f"Aynı yağışla karşılaştırınca kararla {with_d}, kararsız {without} gün susuz; karar bu yıl işe yaramamış görünüyor.")
        out.append((ctx, [(q, a)], "damar-karsiolgu"))
    # tedarik: fiyat dalgası
    fy = _ev(run, "fiyat")
    if fy:
        ctx = head + _line([e for e in [deep, kuru["Dere Mahallesi"], fy] if e]) + f". Ürün: {item}."
        q = g.choice([f"Pazarda {item} neden pahalandı?", f"Pazarda {item} fiyatı neden arttı?"])
        a = pick([f"Kuraklık tarlayı vurdu, sonuç pazara gecikmeli yansıdı: {fy[1]}. Yani bugünkü fiyat, {PRICE_LAG} gün önceki "
                  f"su seviyesinin sonucu. Yağış gelip seviye toparlansa bile fiyat ancak {PRICE_LAG} gün sonra düşmeye başlar.",
                  f"Sebep tarlada, pazarda değil: kuraklıkta {item} az yetişti, bu {PRICE_LAG} gün sonra pazara yansıdı ({fy[1]}). "
                  f"Su toparlansa da fiyatın inmesi yine {PRICE_LAG} gün kadar gecikir.",
                  f"Kayda göre: {fy[1]}. Bu artış bugünün değil, {PRICE_LAG} gün önceki su sıkıntısının sonucu; hasat "
                  "azalınca tezgâha gelen ürün de azaldı."], town, item, fy[0])
        out.append((ctx, [(q, a)], "damar-fiyat"))
    # sıra: hangi mahalle önce
    order = sorted(((v[0], m) for m, v in kuru.items() if v), key=lambda x: x[0])
    if len(order) >= 2:
        ctx = head + _line([v for _, m in order for v in [kuru[m]]])
        q = "Hangi mahalle önce susuz kaldı, sıra nasıldı, aralarında kaç gün var?"
        parts = [f"{m} {d}. gün" for d, m in order]
        gap = order[1][0] - order[0][0]
        a = pick(["Sıra: " + ", ".join(parts) + f". İlk ikisi arasında {gap} gün var.",
                  f"Önce {order[0][1]} ({order[0][0]}. gün), sonra {order[1][1]} ({order[1][0]}. gün); arada {gap} gün."
                  + (f" Ardından {order[2][1]} {order[2][0]}. gün." if len(order) > 2 else ""),
                  f"İlk {order[0][1]} susuz kaldı, {order[0][0]}. gün. {gap} gün sonra {order[1][1]} {_da(order[1][1])} kurudu."
                  + (f" Son olarak {order[2][1]}, {order[2][0]}. gün." if len(order) > 2 else "")], town, order[0][0])
        never = [m for m in MAH if not kuru[m]]
        if never:
            a += " " + " ve ".join(never) + " bu yıl hiç susuz kalmadı."
        out.append((ctx, [(q, a)], "damar-sira"))
    # söylenti zinciri: göç kaydı büyüyerek yayılır
    gc = [(d, int(t.rsplit(" ", 2)[-2])) for d, k, t in run.events if k == "goc"]
    gc = [x for x in gc if x[1] * 4 <= FAMILIES]  # yarısı iddiası gerçekten abartı olsun
    if gc and len(ages) >= 3:
        d, n = gc[-1]
        names = g.sample(ages, 3)
        a1 = n + g.randint(2, 4)
        claims = [f"{a1} aile göçmüş", f"{a1 * 2} aileden fazla göçmüş", "Dere Mahallesi'nin yarısı boşalmış"]
        chain = "; ".join(f"{p[0]} ({d + k + 1}. gün): \"{c}\"" for k, (p, c) in enumerate(zip(names, claims)))
        ctx = head + f"Göç kaydı: {d}. güne kadar Dere Mahallesi'nden {n} aile taşındı (mahallede {FAMILIES} aile). Söylenti: {chain}."
        q = f"{names[2][0]} diyor ki Dere Mahallesi'nin yarısı boşalmış. Doğru mu, bu nereden çıktı?"
        a = pick([f"Zinciri geriye izleyelim: {names[0][0]} \"{claims[0]}\" dedi, {names[1][0]} bunu \"{claims[1]}\" diye aktardı, "
                  f"{names[2][0]} de \"yarısı boşalmış\" dedi. Her aktarımda büyümüş. Kayıtta {n} aile var; {FAMILIES} ailenin yarısı "
                  f"{FAMILIES // 2} eder. Söylenti abartılı; doğrusu {n} aile.",
                  f"Doğru değil. Göç kaydında {n} aile yazıyor; yarısı olsa {FAMILIES // 2} aile olurdu. İlk söyleyen {names[0][0]}: "
                  f"\"{claims[0]}\"; {names[1][0]} \"{claims[1]}\" demiş, sonunda \"yarısı\" olmuş.",
                  f"Kayıt {n} aile diyor, mahallede {FAMILIES} aile var; yani yarısı değil. Söylenti üç ağızdan geçerken "
                  f"büyümüş: {names[0][0]} → {names[1][0]} → {names[2][0]}. En güvenilir kaynak göç kaydı."], town, d, n)
        out.append((ctx, [(q, a)], "damar-soylenti"))
    return [(c, t, k, g.choice([x[1] for x in ages]) if ages else None) for c, t, k in out]


def damar_rows(d: dict, rng: random.Random) -> list[dict]:
    g = random.Random(int(d.get("seed", 0)) * 7823 + 97)  # ayrı akış: eski aileler aynen kalır
    hv = sorted((e for e in d.get("log") or [] if e.get("type") == "hava"), key=lambda e: e["day"])
    pz = [e for e in d.get("log") or [] if e.get("type") == "pazar"]
    if len(hv) < 360:
        return []
    people: dict[str, list] = {}
    for r in (d.get("asistan") or []):
        people.setdefault(r.get("town"), []).append((r["who"]["name"].split()[0], r["who"].get("age")))
    out = []
    towns = sorted({t["town"] for e in hv for t in e["towns"]})
    for y in range(len(hv) // 360):
        year = hv[y * 360:(y + 1) * 360]
        seasons = [e["season"] for e in year]
        for town in towns:
            rain = [next((t.get("amount", 0) for t in e["towns"] if t["town"] == town), 0) for e in year]
            ps = [(e["item"], p["price"]) for e in pz if y * 360 < e["day"] <= (y + 1) * 360 and e["item"] in TARLA
                  for p in e["prices"] if p["town"] == town]
            item, base = g.choice(ps) if ps else ("domates", 25)
            run = simulate(rain, seasons, base, g)
            ages = list(dict.fromkeys(people.get(town, [])))[:40]
            for ctx, turns, kind, age in town_year_rows(town, item, run, rain, seasons, base, g, ages):
                # günler yıl içinde; birden çok yıl varsa "N. yıl" eklenir
                if y:
                    ctx = ctx.replace("Su kaydı (", f"Su kaydı ({y + 1}. yıl, ", 1)
                out.append(vary_row(_row(ctx, turns, kind), age, g, 0.3))
    return [x for x in out if x]
