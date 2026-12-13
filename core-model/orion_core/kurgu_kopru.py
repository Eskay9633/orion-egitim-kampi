"""Köprü ve motor hakemi verisi (2026-12-10; sahibin kararı: "iki beyin konsepti aynen kalsın ama ortak bir köprü şart").

Kaynak: shared/core-model/motor-hakem.jsonl.gz — ajan sorularının cevabını telefonun GERÇEK motoru yazdı (motor_hakem.py).
Üç aile, hepsi köprü biçimiyle (kopru.py = telefonda bridge/Kopru.kt):

  motor-<ajan>   komut → sohbet: Bilgi satırında motorun sonucu ("Sonuç: Chloe › calc.eval: (81+144)/9 = 25"),
                 sohbet beyni sonucu kendi cümlesiyle söyler; sayıyı değiştirmez, hesabı uydurmaz.
  kopru-is       sohbet → komut: iş isteğini sohbet beyni kendisi yapmaz, tek satırla ajanın motoruna verir
                 ('İş: {"cmd":...,"args":{...}}'); telefonda bu satır ASLA doğrudan çalışmaz, sahibe onay olarak sorulur.
  kopru-takip    iş sonrası takip sorusu ("peki yarısı?", "bunu kim yaptı?"): sonuç satırından konuşur; satırda
                 olmayanı ("dün ne hesaplamıştık") uydurmaz.

Kendi tohumu (ilçe tohumu + "kopru"); ortak akışı tüketmez. Dosya yoksa (eski kopya) satır üretilmez.
Sınav: bu satırlar eğitim tohumundandır; öz sınav köprü sorularını ajan-motor-sinavi.jsonl'den (sınav tohumu) kurar.
"""
from __future__ import annotations

import random
import re

from . import kopru, motor_hakem
from .dialogs import clean_pair
from .kurgu_ifade import gen, pick

SOURCE, LICENSE = "kurgu-kasaba", "orion-kendi"
SANDBOX_CMD = {"leo": "code.run", "nora": "code.test", "iris": "work.check"}


_GEN = {"Jack": "Jack'in", "Grace": "Grace'in", "Mike": "Mike'ın"}  # okunuşa göre (Cek, Greys, Mayk)


def _gen(ad: str) -> str:
    return _GEN.get(ad) or gen(ad)


def _cmd(r: dict) -> str:
    return SANDBOX_CMD.get(r["agent"]) if r.get("motor") == "sandbox" else r["cmd"]


def _answer(r: dict) -> str:
    """Motorun ekrandaki cümlesi; beklenen değer cümlede yoksa kart gövdesinden eklenir (tek satır, kısa)"""
    a = re.sub(r"\s+", " ", r["reply"]).strip()
    body = re.sub(r"\s+", " ", r.get("body") or "").strip()
    if body and any(e not in a for e in r.get("expect", [])) and any(e in body for e in r.get("expect", [])):
        a = f"{a} {body[:220]}".strip()
    return a


def _first(s: str) -> str:
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    return (m.group(1) if m else s)[:160]


def _num(v: float) -> str:
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _row(bilgi: str | None, turns: list[tuple[str, str]], kind: str) -> dict | None:
    """Bir çifti bile kalite süzgecine takılan satır atılır (uzun JSON'lu iş satırı Türkçe oranını düşürebilir)"""
    if any(clean_pair(q, a) is None for q, a in turns):
        return None
    return {**({"bilgi": bilgi} if bilgi else {}), "turns": [[q, a] for q, a in turns], "source": SOURCE, "kind": kind,
            "license": LICENSE, "training_allowed": True}


def motor_row(r: dict) -> dict | None:
    q = r.get("src") or f"{r['task']}: kodu '{r['input']}' girdisiyle kutuda {'çalıştır' if r['agent'] == 'leo' else 'sına'}"
    return _row(kopru.sonuc(r["agent"], _cmd(r), r["reply"]), [(q, _answer(r))], f"motor-{r['agent']}")


def is_row(r: dict) -> dict | None:
    """2026-12-13 (O5 karnesi: 656 köprü sorusunun 535'inde "İş:" satırı hiç yok): tür ajan başına ayrı
    (kopru-is-<ajan>); seçim türleri sırayla doldurduğu için tek tür 80 000'lik sette ancak ~360 satır alabiliyordu.
    Leo'nun kutu işi de ("kodu ... kutuda çalıştır", Bilgi yok) code.run satırıyla verilir; sınav da bunu sorar."""
    if r.get("motor") == "sandbox":
        if r["agent"] != "leo":
            return None
        r = {**r, "src": f"{r['task']}: kodu '{r['input']}' girdisiyle kutuda çalıştır", "cmd": "code.run",
             "gold": {"args": {"task": r["task"], "input": r["input"]}}}
    if not r.get("src"):
        return None
    ad = kopru.ad(r["agent"])
    g_ = _gen(ad)
    # 2026-12-12 (O4 karnesi): iş satırı EN ÖNDE, ardından kısa bir Türkçe cümle. Önce uzun cümle gelince sınavın
    # üretim sınırı JSON'u yarıda kesiyordu (663 köprü sorusunun 266'sında satır başlamış ama bitmemişti); telefonda da
    # satır ne kadar erken gelirse onay kartı o kadar erken açılır. Cümle iş satırı tek başına kalmasın diye durur.
    lead = pick([f"Bu işi ben değil, {g_} motoru yapar; senin onayından sonra çalışır ve sonucu sana söylerim.",
                 f"Bu iş {g_} alanında. Hesabı ben uydurmam, onun motoruna verdim; onaylarsan hemen çalışır.",
                 f"{ad} bunu kendi motoruyla yapacak. İşi ona ilettim, sen onaylayınca sonucu sana söyleyeceğim."], r["src"])
    return _row(None, [(r["src"], f"{kopru.satir(r['cmd'], r['gold']['args'])}\n{lead}")], f"kopru-is-{r['agent']}")


def takip_row(r: dict, g: random.Random) -> dict | None:
    ad, cmd = kopru.ad(r["agent"]), _cmd(r)
    line = kopru.sonuc(r["agent"], cmd, r["reply"])
    short = _first(_answer(r))
    m = re.search(r"= (-?\d+(?:,\d+)?)$", r["reply"].strip()) if cmd == "calc.eval" else None
    kinds = ["kim", "tekrar", "yok"] + (["yari", "kat"] if m else [])
    k = g.choice(kinds)
    if k == "kim":
        q = g.choice(["Bunu kim yaptı?", "Bunu kim hesapladı?", "Bu sonucu kim buldu?"])
        a = f"{ad} kendi motoruyla ({cmd}) yaptı; ben sonucu aktarıyorum: {short}"
    elif k == "tekrar":
        q = g.choice(["Sonucu kısaca tekrar eder misin?", "Kısaca ne çıktı?", "Özetle ne oldu?"])
        a = f"Kısaca: {short}"
    elif k == "yok":
        q = g.choice(["Peki dün ne hesaplamıştık?", "Geçen haftaki sonucu da söyler misin?", "Ondan önceki işin sonucu neydi?"])
        a = f"Elimde yalnız son işin sonucu var ({short.rstrip('.')}); öncekini bilmiyorum, uydurmayayım."
    else:
        v = float(m.group(1).replace(",", "."))
        if k == "yari":
            q = g.choice(["Peki bunun yarısı ne?", "Peki yarısı kaç?", "Bunun yarısı?"])
            a = f"{m.group(1)} ÷ 2 = {_num(v / 2)}."
        else:
            q = g.choice(["Peki iki katı kaç?", "Bunun iki katı ne eder?", "Peki iki katı?"])
            a = f"{m.group(1)} × 2 = {_num(v * 2)}."
    return _row(line, [(q, a)], f"kopru-takip-{k}")


def kopru_rows(d: dict, rng: random.Random | None = None, n: int = 120) -> list[dict]:
    """2026-12-13 (O5 karnesi): ilçe başına 48 → 120 kaynak; pay motor %30, iş %50, takip %20 (önceden iş ~%33 ve
    kutu satırları iş payından düşüyordu). Havuzda benzersiz iş satırı ~800'den ~2000'e çıkar."""
    g = random.Random(f"{d['seed']}-kopru")
    src = motor_hakem.sample(g, n)
    if not src:
        return []
    a, b = int(len(src) * 0.3), int(len(src) * 0.8)
    out: list[dict] = [x for x in (motor_row(r) for r in src[:a]) if x]
    out += [x for x in (is_row(r) for r in src[a:b]) if x]
    out += [x for x in (takip_row(r, g) for r in src[b:]) if x]
    return out
