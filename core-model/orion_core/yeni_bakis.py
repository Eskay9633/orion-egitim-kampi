"""Öz sınavda çapa ve yeni bakış (2026-12-18; sahibin kararı: "çapa ve yeni bakış olarak böl").

Sınav ilçesi her koşuda yeni (tohum ≥ 9 000 000) ama soru KALIPLARI eğitimdekiyle aynıydı ve köprü sınavı sabit bir
dosyaydı: model beceriyi mi, kalıbı mı öğrendi ayırt edilemiyordu. Ajan başına soruların ~%40'ı ÇAPA kalır (O1–O7 ile
kıyas), ~%60'ı aynı olgu ve aynı altın cevapla ama eğitimde hiç geçmeyen biçimde sorulur:

  soran     aynı soru başka birinin ağzından ("Komşum soruyor: ...")
  dolayli   soruya ek istek ("... Bir de nedenini kısaca söyle.")
  dagitici  Bilgi'ye başka alandan ilgisiz bir cümle eklenir (doğru olguyu seçmek); sayısı beklenenle çakışmaz
  yazim     telefonda aceleyle yazılmış soru (küçük harf, Türkçe harfsiz)
  cerceve   köprü sorusu eğitimde olmayan bir sözle sarılır ("Müsaitsen ...")

Puanlama değişmez: beklenen sayılar ve işaretler altın cevaptan gelir, biçim dönüşümü onlara dokunmaz. Bu kalıplar YALNIZ
burada durur; eğitim üreticilerinde geçmediğini test bağlar (geçerse sınav ölçtüğünü ezberletir).
Çapa düşük + yeni bakış düşük: beceri yok. Çapa yüksek + yeni bakış düşük: kalıp ezberi (sonraki düzeltme bu farka).
"""
from __future__ import annotations

import random
from collections import defaultdict

from .knowledge_line import MAX_LINE

YENI_PAY = 0.6
SORAN = ["Komşum soruyor: {q}", "Kasaba meclisi adına soruyorum: {q}", "Annem merak ediyor; {q}",
         "Çocuğuma anlatacağım, {q}", "Dükkândan yazıyorum: {q}", "Arkadaşım bana sordu, ben de sana soruyorum: {q}"]
DOLAYLI = ["{q} Bir de nedenini kısaca söyle.", "{q} Adım adım göster."]
CERCEVE = ["Müsaitsen {q}", "Bir dakikan var mı? {q}", "{q}, zahmet olmazsa", "Bir işim var: {q}", "Aklıma geldi, {q}"]
KALIPLAR = SORAN + DOLAYLI + CERCEVE  # testte eğitim koduna karşı aranır
_FOLD = str.maketrans({"ı": "i", "İ": "i", "ğ": "g", "Ğ": "g", "ş": "s", "Ş": "s", "ç": "c", "Ç": "c", "ö": "o", "Ö": "o",
                       "ü": "u", "Ü": "u", "â": "a"})
ROOM = MAX_LINE - len("Bilgi: ")


def _lower_first(q: str) -> str:
    return q[:1].lower() + q[1:] if q[:1].isupper() and not q[1:2].isupper() else q


def _soran(it, g):
    f = g.choice(SORAN)
    return {**it, "soru": f.format(q=_lower_first(it["soru"]) if f.endswith(", {q}") or f.endswith("; {q}") else it["soru"])}


def _dolayli(it, g):
    return {**it, "soru": g.choice(DOLAYLI).format(q=it["soru"].rstrip())}


def _yazim(it, g):
    return {**it, "soru": it["soru"].translate(_FOLD).lower().rstrip("?.! ")}


def _cerceve(it, g):
    f = g.choice(CERCEVE)
    return {**it, "soru": f.format(q=_lower_first(it["soru"]) if not f.startswith("{q}") else it["soru"])}


def _dagitici(it, g, pool):
    if not it.get("bilgi"):
        return None
    nums = [x for x in it.get("beklenen") or []]
    cands = [p for p in pool if p.get("bilgi") and p["alan"] != it["alan"]]
    g.shuffle(cands)
    for p in cands[:20]:
        sent = p["bilgi"].split(". ")[-1].strip().rstrip(".") + "."
        if any(n in sent for n in nums) or len(sent) < 15:
            continue
        b = it["bilgi"].rstrip()
        b = b if b.endswith((".", "!", "?")) else b + "."
        new = f"{b} {sent}" if g.random() < 0.5 else f"{sent} {b}"
        if len(new) <= ROOM:
            return {**it, "bilgi": new}
    return None


def uygula(items: list[dict], seed: int = 7, pay: float = YENI_PAY) -> list[dict]:
    """Ajan başına payın kadar soruyu yeni bakışa çevirir; her soruya 'bakis' etiketi ("capa" ya da "yeni-<tip>")"""
    g = random.Random(f"{seed}-yeni-bakis")
    by: dict[str, list[int]] = defaultdict(list)
    for i, it in enumerate(items):
        by[it.get("ajan", "")].append(i)
    out = [{**it, "bakis": "capa"} for it in items]
    for ag, idx in sorted(by.items()):
        idx = idx[:]
        g.shuffle(idx)
        for i in idx[:round(len(idx) * pay)]:
            it = items[i]
            if it.get("is") or it["tur"].startswith("motor-"):  # köprü: eğitimde olmayan çerçeve
                tips = ["cerceve", "yazim"]
            else:
                tips = ["soran", "dolayli", "dagitici", "yazim"]
            tip = g.choice(tips)
            new = (_dagitici(it, g, items) if tip == "dagitici" else
                   {"soran": _soran, "dolayli": _dolayli, "yazim": _yazim, "cerceve": _cerceve}[tip](it, g))
            if new is None or (new["soru"], new.get("bilgi")) == (it["soru"], it.get("bilgi")):
                # dağıtıcı sığmadıysa ya da yazım zaten Türkçe harfsiz/küçük harfliyse: köprüde çerçeve, ötekinde soran
                tip = "cerceve" if "cerceve" in tips else "soran"
                new = (_cerceve if tip == "cerceve" else _soran)(it, g)
            out[i] = {**new, "bakis": f"yeni-{tip}"}
    return out


def karne(items: list[dict], answers: list[str]) -> dict:
    """Çapa / yeni bakış puanı: genel, tip başına, ajan başına (ajan puanı katılan her ajana sayılır)"""
    from .oz_sinav import ajanlari, score
    tot: dict[str, list[float]] = defaultdict(list)
    tip: dict[str, list[float]] = defaultdict(list)
    ag: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for it, a in zip(items, answers):
        b = it.get("bakis", "capa")
        k = "capa" if b == "capa" else "yeni"
        sc = score(it, a)
        tot[k].append(sc)
        if k == "yeni":
            tip[b[5:]].append(sc)
        for x in ajanlari(it):
            ag[x][k].append(sc)

    def s(v):
        return {"n": len(v), "puan": round(sum(v) / len(v), 3)} if v else {"n": 0, "puan": None}
    return {"genel": {k: s(v) for k, v in sorted(tot.items())}, "tip": {k: s(v) for k, v in sorted(tip.items())},
            "ajan": {x: {k: s(v) for k, v in sorted(d.items())} for x, d in sorted(ag.items())}}
