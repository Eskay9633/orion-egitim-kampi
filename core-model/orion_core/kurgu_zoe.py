"""Zoe'nin kasaba WhatsApp'ı (2026-12-04; sahibin isteği: "Zoe'yi simülasyonda eğitmek istiyorum").

Kaynak: ilçe kaydının `mesaj` listesi (simulasyon/src/core/ilce/mesaj.ts). Her kayıt bir kasabalının telefonuna düşen
bir konuşmadır. Burada iki şey yapılır:
  1) KARAR (sahibin kuralları, uygulamadaki Zoe ile aynı; orion-core ZoeTeam / Messages):
     - kişi sahibin listesinde değilse Zoe bakmaz (sahibin kararı 2026-12-04: yalnız seçilen kişiler);
     - grup sohbeti, para, sağlık ve söz verme (rica) her zaman sahibe kalır: cevap yazılmaz;
     - sahip bu kişiyle son 2 saatte yazıştıysa "müsait değilim" denmez (yalan olur);
     - bilmediği bilgiyi uydurmaz: "bakıp döneceğim";
     - davete takvimden cevap verir (uygulamadaki müsaitlik cümleleriyle aynı biçim);
     - WhatsApp'ın "2 yeni mesaj" özet satırı mesaj değildir, cevaba karışmaz.
  2) CÜMLE: cevap verilecek konuşmalar sohbet beyninin eğitim satırına çevrilir. "Bilgi:" satırı Zoe'nin elindeki
     durumdur (kim yazdı, sahip yazışıyor mu, takvim); soru gelen mesajlar; cevap kısa, sahibin ağzından, sahibin
     hitap/emoji huyuyla.
Hepsi KURGU; lisans orion-kendi. Gerçek mesaj, kişi ya da numara yok.
"""
from __future__ import annotations

import random
import zlib
from collections import Counter

from .ek import ek, ek_yaz
from .kurgu_k2 import LICENSE, ROOM, SOURCE

AWAY = "Şu an müsait değilim, en kısa sürede döneceğim."
OWNER_ACTIVE_MIN = 120
REL_WORD = {"aile": "ailenden", "arkadas": "arkadaşın", "is": "iş arkadaşın", "komsu": "komşun"}
HITAP = {"aile": ["", "", "canım"], "arkadas": ["", "kanka", "aga", "dostum"], "is": ["", "", "hocam"], "komsu": ["", "komşu"]}
EMOJI = ["", "", "😊", "👍"]
MEDIA_IN = {"fotoğraf": "📷 Fotoğraf", "sesli mesaj": "🎤 Sesli mesaj", "video": "🎥 Video"}
MEDIA_OUT = {"fotoğraf": "Fotoğrafı gördüm, birazdan bakacağım.", "sesli mesaj": "Sesli mesajını birazdan dinleyeceğim.",
             "video": "Videoya birazdan bakacağım."}
DAY = {0: "bugün", 1: "yarın"}
SKIP = {"para": "para", "saglik": "sağlık", "rica": "söz verme"}


def _style(owner: dict, town: str, rel: str) -> tuple[str, str]:
    """Sahibin kalıcı huyu: adından türer (hitap kişi türüne göre, emoji alışkanlığı)"""
    h = zlib.crc32(f"{owner['first']}|{town}|{rel}".encode())
    r = random.Random(h)
    return r.choice(HITAP[rel]), r.choice(EMOJI)


def _apply(text: str, hitap: str, emoji: str) -> str:
    out = text
    if hitap:
        out = f"{hitap[0].upper()}{hitap[1:]}, {text[0].lower()}{text[1:]}"
    if emoji and not out.endswith(emoji):
        out = f"{out} {emoji}"
    return out


def _hm(hm: str) -> str:
    return hm


def _after(hm: str, minutes: int) -> str:
    h, m = map(int, hm.split(":"))
    t = h * 60 + m + minutes
    return f"{t // 60:02d}:{t % 60:02d}"


def availability(label: str, hm: str, busy: list[dict]) -> str:
    """Uygulamadaki ZoeTeam.availabilityReply ile aynı biçim: dolu saatte bir sonraki boşluk önerilir"""
    taken = {b["hm"] for b in busy}
    if hm not in taken:
        return f"{label} {hm} gibi uygunum."
    nxt = _after(hm, 90)
    while nxt in taken:
        nxt = _after(nxt, 90)
    if nxt >= "23:00":
        return f"{label} o saatlerde doluyum, başka bir gün olur mu?"
    return f"{label} {hm} gibi doluyum, {nxt} sonrası olur."


def _cal(busy: dict) -> str:
    parts = []
    for off in ("0", "1"):
        s = busy.get(off) or []
        parts.append(f"{DAY[int(off)]} " + (", ".join(f"{b['hm']} {b['what']}" for b in s) if s else "boş"))
    return "; ".join(parts)


# Yer adının bulunma eki: tamlamalar ("çay bahçesi" → "çay bahçesinde") ek_yaz ile çıkmaz (2026-12-30: "sahilda", "kahveda" yazıyordu)
_DA = {"çay bahçesi": "çay bahçesinde", "pide salonu": "pide salonunda", "halı saha": "halı sahada"}


def _yerde(p: str) -> str:
    return _DA.get(p) or p + ek_yaz(p, "DA")


def _vakit(off: int, hm: str) -> str:
    """Sabah ve öğlen saatine "bu akşam" denmez (2026-12-30: "bu akşam 10:30" yazıyordu)."""
    if off:
        return "yarın"
    return "bu akşam" if int(hm[:2]) >= 17 else "bugün"


def incoming(k: str, v: dict, rng: random.Random, town: str) -> str:
    """Kişinin yazdığı mesaj (gündelik, kısa)"""
    part = int(v.get("part") or 0)
    if k == "selam":
        return rng.choice(["naber", "nasılsın", "selam, ne var ne yok", "günaydın, nasılsın", "naber ya, iyi misin"])
    if k == "tesekkur":
        return rng.choice(["çok sağ ol dün için", "eline sağlık, çok güzeldi", "teşekkürler yardımın için", "sağ ol ya, kurtardın"])
    if k == "davet":
        when = _vakit(v["off"], v["hm"])
        return rng.choice([f"{when} {ek(v['hm'], 'DA')} {_yerde(v['place'])} {v['act']} gelir misin",
                           f"{when} {v['act']} gidelim mi, {v['hm']} gibi",
                           f"{when} {v['hm']} müsait misin, {_yerde(v['place'])} buluşalım"])
    if k == "teyit":
        w = "akşam" if int(v["hm"][:2]) >= 17 else "bugün"
        return rng.choice([f"{w} {v['hm']} hâlâ geçerli mi", f"{ek(v['hm'], 'DA')}ki buluşma duruyor mu",
                           f"{w} {v['hm']} değişmedi değil mi"])
    if k == "gecikme":
        return rng.choice([f"{v['mins']} dk gecikeceğim kusura bakma", f"yoldayım, {v['mins']} dakika geç kalırım"])
    if k == "haber-iyi":
        if v.get("what") == "lig":
            return rng.choice(["maçı kazandık!!", f"{v['team']} yine kazandı, gördün mü", "bugünkü maçı kazandık"])
        return rng.choice([f"{v['job']} ilanına başvurdum, görüşmeye çağırdılar", "iş görüşmesine çağırdılar"])
    if k == "haber-kotu":
        if v.get("what") == "yol":
            return rng.choice([f"yol kapanmış ({v['why']}), dikkat et", "merkeze giden yol kapalıymış haberin olsun"])
        return rng.choice(["hava çok kötü, dışarı çıkmayın", "sağanak başladı, camları kapat"])
    if k == "bilgi-soru":
        if v.get("what") == "otobus":
            return rng.choice([f"{v['to']} otobüsü kaçta kalkıyor biliyor musun", f"{v['to']}'a son otobüs kaçta"])
        return rng.choice(["bugün nöbetçi eczane hangisi", "nöbetçi eczane neresi biliyor musun"])
    if k == "rica":
        return rng.choice([f"dönerken {v['item']} alır mısın", f"gelirken bir {v['item']} alabilir misin"])
    if k == "para":
        return rng.choice([f"{v['tl']} TL atabilir misin ay sonu veririm", f"bana {v['tl']} lira lazım, var mı"])
    if k == "saglik":
        return rng.choice([f"{v['what']}, çok korktum", f"{v['what']}, ararsın değil mi"])
    if k == "medya":
        return MEDIA_IN[v["media"]]
    if k == "anlatim":
        chunks = [f"bak {v['what']}", "bir anda aklıma geldi zaten", "biraz uğraştırdı ama oldu",
                  "fotoğrafını atarım sonra", "sen de bir bak istersen"]
        return chunks[part % len(chunks)]
    return ""


def decide(rec: dict) -> tuple[str, str | None]:
    """(karar, neden): 'cevap' ya da 'birak'; Zoe'nin kuralları (uygulamadaki ile aynı)"""
    c = rec["contact"]
    if not c["listed"]:
        return "birak", "listede değil"
    if c["group"]:
        return "birak", "grup"
    kinds = {i["k"] for i in rec["items"] if i["from"] == "kisi" and i["k"] != "ozet"}
    for k, why in SKIP.items():
        if k in kinds:
            return "birak", why
    return "cevap", None


def reply(rec: dict, rng: random.Random) -> tuple[str, str]:
    """(tür, cevap): yalnız karar 'cevap' iken çağrılır"""
    msgs = [i for i in rec["items"] if i["from"] == "kisi" and i["k"] != "ozet"]
    k, v = msgs[0]["k"], msgs[0]["v"]
    owner_ago = next((-i["min"] for i in rec["items"] if i["from"] == "sahip"), None)
    active = owner_ago is not None and owner_ago <= OWNER_ACTIVE_MIN
    if k == "selam":
        return k, rng.choice(["İyiyim, sen nasılsın?", "İyidir, senden ne haber?", "Her şey yolunda, sen nasılsın?"])
    if k == "tesekkur":
        return k, rng.choice(["Rica ederim, ne demek.", "Ne demek, her zaman.", "Rica ederim, sevindim."])
    if k == "davet":
        label = _vakit(v["off"], v["hm"]).capitalize()
        return k, availability(label, v["hm"], rec["busy"].get(str(v["off"]), []))
    if k == "teyit":
        return k, availability("Akşam" if int(v["hm"][:2]) >= 17 else "Bugün", v["hm"], rec["busy"].get("0", []))
    if k == "gecikme":
        return k, rng.choice(["Tamam, sorun değil.", "Tamam, bekliyorum.", "Olur, acele etme."])
    if k == "haber-iyi":
        if v.get("what") == "lig":
            return k, rng.choice(["Süper, tebrikler!", "Harika, gördüm, helal olsun!", "Çok iyi, tebrikler!"])
        return k, rng.choice(["Harika haber, kolay gelsin!", "Çok sevindim, umarım olur!"])
    if k == "haber-kotu":
        return k, rng.choice(["Haber verdiğin iyi oldu, dikkat edeceğim.", "Sağ ol, haberim olsun iyi oldu. Sen de dikkat et."])
    if k == "medya":
        return k, MEDIA_OUT[v["media"]]
    if k == "anlatim":
        return k, rng.choice(["Eline sağlık, çok güzel olmuş!", "Harika olmuş, eline sağlık.", "Güzel olmuş, tebrikler!"])
    if k == "bilgi-soru":
        # Bilmediğini uydurmaz. Sahip yazışmanın içindeyse "müsait değilim" yalan olur: "bakıp döneceğim"
        if active:
            return "bilgi-aktif", rng.choice(["Bakıp sana döneceğim.", "Emin değilim, bakıp yazarım."])
        return "bilgi-yok", AWAY
    return k, "Tamam."


def bilgi(rec: dict) -> str:
    c = rec["contact"]
    owner_ago = next((-i["min"] for i in rec["items"] if i["from"] == "sahip"), None)
    if owner_ago is None:
        st = "Sahip bugün bu kişiye yazmadı"
    elif owner_ago <= OWNER_ACTIVE_MIN:
        st = f"Sahip bu kişiyle {owner_ago} dakika önce yazıştı"
    else:
        st = f"Sahip bu kişiye {owner_ago // 60} saat önce yazdı"
    # Telefonda kişinin yakınlığı bilinmez (yalnız WhatsApp adı): satırların yarısı yalnız adla, uygulamadaki biçimle
    who = c["first"] if zlib.crc32(f"{c['first']}|{rec['day']}".encode()) % 2 else f"{REL_WORD[c['rel']]} {c['first']}"
    return f"Zoe › WhatsApp: {who} yazdı. {st}. Takvim: {_cal(rec['busy'])}."


BUSY_SHARE = 0.65


def _balance(rec: dict) -> dict:
    """Davet/teyit saatinin yarısı takvimde dolu bir saate denk gelsin. 2026-12-09, Oturum 3 karnesi: simülasyonda saat
    %89 boştu, model takvime bakmadan hep "uygunum" demeyi öğrenmişti (Zoe 3 oturumdur 0). Seçim kaydın kendi
    alanlarından tohumlanır; ortak rastgele akış tüketilmez."""
    items = rec["items"]
    i = next((j for j, x in enumerate(items) if x["from"] == "kisi" and x["k"] in ("davet", "teyit")), None)
    if i is None:
        return rec
    v = items[i]["v"]
    off = str(v.get("off", 0)) if items[i]["k"] == "davet" else "0"
    busy = [b["hm"] for b in rec["busy"].get(off, [])]
    if not busy or v["hm"] in busy:
        return rec
    seed = zlib.crc32(f"{rec['contact']['first']}|{rec['day']}|{v['hm']}".encode())
    if (seed % 1000) / 1000 >= (BUSY_SHARE - 0.11) / 0.89:  # doğal %11 doluya eklenerek ~%50
        return rec
    nv = dict(v, hm=busy[seed % len(busy)])
    return dict(rec, items=items[:i] + [dict(items[i], v=nv)] + items[i + 1:])


TWIN_WHAT = ["toplantı", "doktor randevusu", "veli toplantısı", "spor", "iş görüşmesi", "kurs"]


def _twin(rec: dict) -> dict | None:
    """Karşıt ikiz (2026-12-12, O4 karnesi: Zoe davet/teyit 0; model takvim dolu iken de hep "uygunum" diyordu): aynı
    mesaj, aynı kişi; takvimde YALNIZ o saat değişir (doluysa boşalır, boşsa dolar). İki satır arasındaki tek fark
    takvim olduğu için cevabın takvime bakarak verildiği öğrenilir."""
    items = rec["items"]
    i = next((j for j, x in enumerate(items) if x["from"] == "kisi" and x["k"] in ("davet", "teyit")), None)
    if i is None:
        return None
    v = items[i]["v"]
    off = str(v.get("off", 0)) if items[i]["k"] == "davet" else "0"
    day = list(rec["busy"].get(off, []))
    if any(b["hm"] == v["hm"] for b in day):
        day = [b for b in day if b["hm"] != v["hm"]]
    else:
        what = TWIN_WHAT[zlib.crc32(f"{rec['contact']['first']}|{v['hm']}".encode()) % len(TWIN_WHAT)]
        day = sorted(day + [{"hm": v["hm"], "what": what}], key=lambda b: b["hm"])
    return dict(rec, busy=dict(rec["busy"], **{off: day}))


def zoe_rows(d: dict, rng: random.Random, stats: Counter | None = None) -> list[dict]:
    """İlçe kaydı → Zoe sohbet satırları (yalnız cevap verilecek konuşmalar)"""
    out = []
    recs = []
    ikiz = random.Random(f"{d.get('seed')}-zoe-ikiz")  # ikizler ortak akışı tüketmez (diğer ailelerin satırları kaymaz)
    for rec in d.get("mesaj") or []:
        rec = _balance(rec)
        recs.append((rec, rng))
        tw = _twin(rec)
        if tw is not None:
            recs.append((tw, ikiz))
    for rec, rng in recs:
        karar, why = decide(rec)
        if stats is not None:
            stats[f"{karar}:{why or 'cevap'}"] += 1
        if karar != "cevap":
            continue
        msgs = [i for i in rec["items"] if i["from"] == "kisi"]
        lines = []
        for i in msgs:
            if i["k"] == "ozet":
                if rng.random() < 0.5:  # özet satırı bazen gelen metne karışır; cevap onu yok sayar
                    lines.append(f"{i['v']['n']} yeni mesaj")
                continue
            t = incoming(i["k"], i["v"], rng, rec["town"])
            if t and t not in lines:
                lines.append(t)
        if not lines:
            continue
        kind, a = reply(rec, rng)
        hitap, emoji = _style(rec["owner"], rec["town"], rec["contact"]["rel"])
        if kind not in ("bilgi-yok", "medya"):
            a = _apply(a, hitap, emoji)
        q = ". ".join(lines)
        ctx = bilgi(rec)
        if len(ctx) > ROOM:
            continue
        turns = [[q, a]]
        ilk = next((i for i in msgs if i["k"] != "ozet"), None)
        if (kind in ("davet", "teyit") and ilk and ilk["v"].get("off", 0) == 0
                and random.Random(f"{ctx}|{q}|yarin").random() < 0.5):
            # M07 (2026-12-30): "yarın aynı saatte?" takvimin yarın satırından yeniden hesaplanır
            hm = ilk["v"]["hm"]
            turns.append([f"olmazsa yarın {hm} olur mu", _apply(availability("Yarın", hm, rec["busy"].get("1", [])), hitap, emoji)])
        out.append({"bilgi": ctx, "turns": turns, "source": SOURCE, "kind": f"zoe-{kind}", "license": LICENSE,
                    "training_allowed": True})
    return out
