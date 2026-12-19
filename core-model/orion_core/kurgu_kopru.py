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

import json
import random
import re
from functools import lru_cache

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


# 2026-12-18 (O6 karnesi: köprü Zoe 0/36, Vera 0/81, David 0/63, Mike 0,28, Sophia 0,38, Lexi 0,44). Kök neden: bu
# ajanların sınav söyleyiş listeleri küçük; motor hakemi eğitim satırından sınav söyleyişlerini attığı için Zoe'ye 0,
# Vera'ya 19, David'e 12 satır kalıyordu (Chloe 300). İş satırı için motor cevabı gerekmez (yalnız söyleyiş + komut), bu
# yüzden burada sınavda OLMAYAN söyleyişler parçalardan kurulur; sınav söyleyişiyle aynı olan atılır (test bağlar).
_PRE = ["", "Orion, ", "lütfen ", "bir bakar mısın, ", "acele yok ama ", "şimdi "]
_POST = ["", " lütfen", " bakalım", ", teşekkürler", " rica etsem"]
EK = {
    "zoe": [("msg.inbox", {"waiting": True}, ["kimlere cevap borçluyum", "yanıt bekleyen var mı mesajlarda", "mesajlarda bana dönüş bekleyenler",
                                              "hangi mesajlara cevap vermedim", "cevaplamadığım yazışmalar", "bekleyen mesaj listesi",
                                              "kimler yanıt bekliyor", "cevapsız mesajlarımı listele", "yazıp cevap alamayanlar kim",
                                              "henüz dönmediğim kişiler kim", "okunup cevaplanmamış mesajlar",
                                              # 2026-12-19 (O8 karnesi: Zoe köprü 0,53; msg.inbox bekleyen 15 kaçak)
                                              "cevap sırası bende olan mesajlar", "geri dönüş borcum olan kişiler",
                                              "mesaj kutumda yanıtsız kalanlar", "kimler hâlâ cevabımı bekliyor",
                                              "dönüş yapmayı unuttuğum mesajlar", "yanıtlamam gereken yazışmalar",
                                              "bana yazıp bekleyen kimse var mı", "cevabımı bekleyenleri sırala",
                                              "mesajlarda sıra bende olanlar", "unuttuğum cevaplar var mı",
                                              "yazıp da cevapsız bıraktığım kim", "bekleyen sohbetlerimi aç"]),
            ("msg.inbox", None, ["{ad} ne yazmış", "{ad} mesajlarına bak", "{ad} ile yazışmamı göster", "{ad} bana yazdı mı",
                                 "{ad} son mesajı ne"])],
    "vera": [("news.digest", "topic", ["{k} gündemi ne", "{k} tarafında ne oldu", "{k} ile ilgili yeni ne var", "son {k} gelişmeleri",
                                       "{k} haber derlemesi yap", "{k} konusunda bugün neler oldu", "{k} başlıklarını çıkar",
                                       "{k} için kısa bülten", "{k} dünyasından haber var mı"])],
    # 2026-12-18 (O7 karnesi: David köprüsü 0,03; "ne durumdasın / nasıl gelişirsin" kimlik cevabına kayıyordu): öz soru
    # söyleyişleri çoğaldı; ipucu sözcükleri (sürüm, beyin, gelişim, zayıf, eksik, durum, aşama) çeşitli kalıplarla geçer.
    "david": [("self.advise", {}, ["gelişmen için önerin var mı", "kendini nasıl iyileştirirsin", "nerelerde zayıfsın, ne yapmalı",
                                   "eksiklerin neler, nasıl kapanır", "kendine dönüp bak, neyi geliştirmeli", "zayıf olduğun konular hangileri",
                                   "daha iyi olman için plan çıkar", "seni geliştirmek için ne yapalım", "hangi yönlerin gelişmeli",
                                   "zayıf taraflarını ve çarelerini anlat", "kendi eksiklerini değerlendir", "seni ne güçlendirir",
                                   "gelişme önerilerini sırala", "kendine bir iyileştirme listesi yap", "neyi daha iyi yapabilirsin",
                                   "takıldığın yerler neler, nasıl aşarsın", "kendine not ver, nerede geliştirmelisin",
                                   "gelişim önerin ne olur", "zayıf noktaların için ne öneriyorsun", "nasıl daha güçlü olursun",
                                   "kendini ilerletmek için ne lazım", "eksik yanlarını nasıl düzeltirsin"]),
              ("self.status", {}, ["hangi sürümle çalışıyorsun", "beyinlerin hangi sürümde", "durum özetini ver", "kendi sağlık raporun ne",
                                   "yüklü sürüm hangisi", "şu anki durumunu söyle", "sürüm ve model bilgin ne", "durum raporu ver",
                                   "şu an ne durumdasın, sürümün ne", "gelişimin hangi noktada", "gelişim aşamanı söyle",
                                   "beyin durumunu kontrol et", "kendi durumuna bak", "sürüm numaran kaç", "kaçıncı sürümdesin",
                                   "modellerin güncel mi", "kendi durum ekranını aç", "şu anki gelişim durumun ne",
                                   "beyinlerin sağlıklı mı, sürüm ne", "kendini bir kontrol et", "durumunu özetle",
                                   "hangi aşamadasın şu an"])],
    "mike": [("work.digest", "hour", ["iş özetini her gün {h}:00'de at", "saat {h}'de bana günlük iş özeti gelsin",
                                      "günlük iş raporunu {h}'e kur", "her gün saat {h} iş özeti",
                                      "iş özetinin saatini {h}:00 yap", "günlük raporu saat {h}'e çek",
                                      "iş özetini sabah değil {h}:00'de gönder", "rapor saatini {h} olarak değiştir"]),
             ("work.digest", {"action": "off"}, ["iş özetini artık gönderme", "günlük iş raporunu kapat", "iş özeti bildirimlerini durdur",
                                                     # 2026-12-19 (O8: work.digest kapatma 8 kaçak)
                                                     "iş özetine gerek kalmadı, kes", "günlük rapor gelmesin artık",
                                                     "iş özeti bildirimini kaldır", "her gün gelen iş özetini bitir",
                                                     "iş raporu göndermeyi bırak", "günlük özet istemiyorum artık",
                                                     "iş özetini devre dışı bırak", "rapor bildirimlerini sustur"]),
             ("skill.list", {}, ["hangi becerileri öğrendin", "becerilerin listesi ne", "beceri defterinde neler var",
                                 "kayıtlı beceri var mı", "öğrendiğin işleri say", "beceri listeni aç", "becerilerini sırala",
                                 "beceri defterini göster", "hangi becerileri biliyorsun", "kayıtlı becerilerini say",
                                 "bildiğin beceriler hangileri", "beceri kayıtlarını listele"])],
    "sophia": [("web.search", "query", ["{q} için internete bak", "{q} webde ne diyor", "internetten {q} hakkında bilgi bul",
                                        "{q} konusunu internette araştır", "{q} ile ilgili kaynak bul internetten"])],
    "lexi": [("text.translate", "text", ["'{t}' cümlesini İngilizceye çevir", "şunu İngilizce yap: {t}", "{t} — bunu İngilizceye çevirir misin",
                                         "'{t}' İngilizcesi ne",
                                         # 2026-12-19 (O8: Lexi köprü 0,47)
                                         "{t} İngilizcede nasıl denir", "İngilizceye aktar: {t}", "{t} cümlesinin İngilizce karşılığı",
                                         "'{t}' lafını İngilizce söyle", "bunu İngilizce yaz: {t}"]),
             ("text.translate", "text_tr", ["'{t}' Türkçesi ne", "Türkçeye aktar: {t}", "{t} — Türkçe ne demek",
                                            "şunu Türkçe yap: {t}", "'{t}' cümlesini Türkçeye çevir", "{t} Türkçede nasıl denir"])],
}
_ADLAR = ["Ayşe", "Mehmet", "Elif", "Zeynep", "Burak", "Selin", "Kemal", "Deniz"]
_KONU = [("galatasaray", "Galatasaray"), ("f1", "F1"), ("ekonomi", "ekonomi"), ("bilim", "bilim"), ("anime", "anime"),
         ("basketbol", "basketbol"), ("teknoloji", "teknoloji"), ("sinema", "sinema"), ("hava", "hava durumu"), ("uzay", "uzay")]
_SORGU = ["deprem çantası", "kompost yapımı", "kış lastiği", "pil ömrü", "zeytin hasadı", "bisiklet zinciri", "kedi maması", "çay demleme"]
_CEVIRI = ["Yarın sabah görüşelim", "Toplantı ertelendi", "Kargom ne zaman gelir", "Bu akşam evde olacağım", "Teşekkür ederim",
           "Kolay gelsin", "Geçmiş olsun", "Biraz geç kalacağım", "Yolum uzun", "Elinize sağlık", "Haber bekliyorum",
           "Ağzına sağlık", "Hayırlı olsun"]
_CEVIRI_EN = ["See you soon", "I am on my way", "Thanks a lot", "Never mind", "It is raining", "Take care",
              "Good luck", "I missed the bus", "Call me later", "Well done"]


@lru_cache(maxsize=1)
def _sinav_srcs() -> frozenset:
    p = motor_hakem.EXAM
    if not p.exists():
        return frozenset()
    return frozenset(json.loads(x).get("src", "") for x in p.read_text(encoding="utf-8").splitlines() if x.strip())


# O7 karnesi: David (öz sorular kimlik cevabıyla yarışıyor) ×3, Mike (skill.list 0,12) ×2 pay alır.
# O8 karnesi (2026-12-19): köprüde Lexi 0,47, Zoe 0,53, David 0,57 → ×4, ×4, ×4; Mike ×3 (iş özeti kapatma)
EK_PAY = {"david": 4, "mike": 3, "lexi": 4, "zoe": 4}


_KATLA = str.maketrans({"ı": "i", "İ": "I", "ğ": "g", "Ğ": "G", "ş": "s", "Ş": "S", "ç": "c", "Ç": "C", "ö": "o", "Ö": "O",
                        "ü": "u", "Ü": "U", "â": "a"})


def ek_is_rows(g: random.Random, n: int = 48) -> list[dict]:
    """Az temsil edilen ajanlara sınavda olmayan söyleyişle 'İş:' satırı (kopru-is-<ajan>)"""
    exam, out = _sinav_srcs(), []
    agents = [a for a in sorted(EK) for _ in range(EK_PAY.get(a, 1))]
    for i in range(n * 3):
        if len(out) >= n:
            break
        ag = agents[i % len(agents)]
        cmd, how, tpls = g.choice(EK[ag])
        t = g.choice(tpls)
        if how == "topic":
            k, ad = g.choice(_KONU)
            core, args = t.format(k=ad), {"topic": k}
        elif how == "hour":
            h = g.randint(6, 22)
            core, args = t.format(h=h), {"action": "on", "hour": h}
        elif how == "query":
            q = g.choice(_SORGU)
            core, args = t.format(q=q), {"query": q, "n": 5}
        elif how == "text":
            x = g.choice(_CEVIRI)
            core, args = t.format(t=x), {"text": x, "to": "en"}
        elif how == "text_tr":
            x = g.choice(_CEVIRI_EN)
            core, args = t.format(t=x), {"text": x, "to": "tr"}
        elif how is None:
            a = g.choice(_ADLAR)
            core, args = t.format(ad=a), {"contact": a}
        else:
            core, args = t, dict(how)
        src = (g.choice(_PRE) + core + g.choice(_POST)).strip()
        if how not in ("text", "text_tr", "query", "topic", None) and g.random() < 0.3:
            # 2026-12-19 (O8: köprü kaçaklarının çoğu telefon yazımında): Türkçe harfsiz, küçük harf. Argüman söyleyişi
            # kopyalayan işlerde yapılmaz (metin/sorgu argümanı söyleyişle aynı kalmalı).
            src = src.translate(_KATLA).lower()
        else:
            src = src[:1].upper() + src[1:] if src[:1].islower() and g.random() < 0.4 else src
        if src in exam or core in exam:
            continue
        row = is_row({"agent": ag, "src": src, "cmd": cmd, "gold": {"args": args}})
        if row:
            out.append(row)
    return out


def kopru_rows(d: dict, rng: random.Random | None = None, n: int = 160) -> list[dict]:
    """2026-12-13 (O5 karnesi): ilçe başına 48 → 120 kaynak; pay motor %30, iş %50, takip %20 (önceden iş ~%33 ve
    kutu satırları iş payından düşüyordu). Havuzda benzersiz iş satırı ~800'den ~2000'e çıkar. 2026-12-18: 120 → 160."""
    g = random.Random(f"{d['seed']}-kopru")
    src = motor_hakem.sample(g, n)
    if not src:
        return []
    a, b = int(len(src) * 0.3), int(len(src) * 0.8)
    out: list[dict] = [x for x in (motor_row(r) for r in src[:a]) if x]
    out += [x for x in (is_row(r) for r in src[a:b]) if x]
    out += [x for x in (takip_row(r, g) for r in src[b:]) if x]
    out += ek_is_rows(g)  # 2026-12-18 O6 karnesi: Zoe/Vera/David/Mike/Sophia/Lexi köprü söyleyişleri
    return out
