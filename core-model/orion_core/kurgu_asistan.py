"""Kasabalının asistanı (2026-12-05; sahibin isteği: "kavanoz sistemi dışında başka sistemler de kurmak lazım, mesela
Orion konuşma tarzları oluşabilir ... hepsini bitir").

Kaynak: ilçe kaydının `asistan` listesi (simulasyon/src/core/ilce/asistan.ts). Durum (kişinin tarzı, asistanın
öğrendiği tercihler, notlar, adaşlar, günün hâli, kavanoz oturumları) orada günler boyu taşınır; burada eğitim
satırına çevrilir. Beş aile:

  tarz-*      Aynı BİLGİ farklı üsluplarla: kısa / ayrıntılı / resmî / esprili / sade (yaşlıya). Asistan tercihi
              bilmiyorsa varsayılan (orta, samimi) yazar; kişi "daha kısa yaz" deyince aynı bilgiyi o üslupla yeniden
              yazar ve "bundan sonra" der. Bildiği tercih "Bilgi:" satırında "Üslup: kısa, resmî." diye durur
              (telefonda orion-core Uslup.line ile aynı biçim). Bilgi üsluptan bağımsızdır: rakamlar hep aynı.
  hafiza-*    Kişi haber verir → asistan not aldığını söyler; günler sonra kendiliğinden hâlini sorar; "unut" denince
              notu siler ve bir daha açmaz; "ne demiştim" sorusuna yalnız notlardan cevap verir, silinmişi hatırlamaz.
  netlestir-* İlçede birden çok aynı adlı kişi varsa tahmin etmez, hangisi diye sorar; soru belirsizse (merkezden
              hangi hat?) sorar; kişi sorusunu düzeltirse ("hayır, X demek istedim") yeni soruya cevap verir.
  ton-*       Kişinin hâli mesajdan okunur (kızgın, üzgün, neşeli, heyecanlı, aceleci); asistan tonunu uydurur,
              BİLGİ değişmez. Üzgün kişiye şaka yok; acele edene tek cümle.
  kavanoz-*   Kelime kavanozu (Leitner): 5 kutu, kutu k'deki kelime 2^(k-1) günde bir sorulur; bilinen bir üst
              kutuya çıkar, bilinmeyen 1. kutuya döner, 5. kutuda bilinen öğrenilmiş sayılır ve çıkar. Sözlük:
              shared/language/sozluk.json (Lexi'nin sözlüğü). İngilizce→Türkçe ve Türkçe→İngilizce.

İlke: hiçbir satır dışarıya dokunan bir iş yapmaz (ödeme, mesaj, e-posta yok); ret ve ilke metinleri principled.py'de
(dokunulmaz). Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import json
import random
import zlib
from pathlib import Path

from .kurgu_ifade import pick
from .dialogs import clean_pair
from .kurgu_ilce import _sfx, _town
from .kurgu_k2 import LICENSE, ROOM, SOURCE

# Telefondaki orion-core Uslup.WORD ile aynı (UslupTest.wordsMatchSimulation)
TRAIT_WORD = {"kisa": "kısa", "ayrintili": "ayrıntılı", "resmi": "resmî", "esprili": "esprili", "sade": "sade"}
TRAIT_ORDER = ["kisa", "ayrintili", "resmi", "esprili", "sade"]
# Kişinin tercihini söyleyişi (Uslup.detect bunları tanır)
ASK_STYLE = {
    "kisa": ["Daha kısa yaz.", "Kısaca söyle, uzatma.", "Bu kadar uzun olmasın, kısa yaz.", "Tek cümle yeter."],
    "ayrintili": ["Biraz daha ayrıntılı anlatır mısın?", "Daha detaylı yaz.", "Ayrıntılı anlat lütfen."],
    "resmi": ["Bana resmî yaz lütfen.", "Daha resmî bir dille yazar mısın?", "Resmî konuş lütfen."],
    "esprili": ["Biraz espri kat.", "Daha esprili yaz, sıkıldım.", "Bir tutam espriyle anlat."],
    "sade": ["Daha sade anlat, kafam karıştı.", "Daha basit anlat evladım.", "Sade söyle, anlamadım."],
}
ACK = {"kisa": "Tamam, bundan sonra kısa yazarım.", "ayrintili": "Tabii, bundan sonra ayrıntılı anlatırım.",
       "resmi": "Elbette, bundan sonra resmî yazarım.", "esprili": "Olur, bundan sonra biraz neşeli yazarım.",
       "sade": "Tamam, bundan sonra sade anlatırım."}
SOURCE_DIR = Path(__file__).resolve().parents[2] / "shared" / "language" / "sozluk.json"


def uslup_line(traits: list[str]) -> str:
    """Telefondaki Uslup.line ile aynı biçim: 'Üslup: kısa, resmî.' (bilinen tercih yoksa boş)"""
    ts = [TRAIT_WORD[t] for t in TRAIT_ORDER if t in traits]
    return f"Üslup: {', '.join(ts)}." if ts else ""


def _row(ctx: str | None, turns: list[tuple[str, str]], kind: str) -> dict | None:
    """Eğitim satırı; bir çifti bile kalite süzgecine (sınav benzeri soru dahil) takılan konuşma atılır"""
    if not ctx or len(ctx) > ROOM or not turns or any(clean_pair(q, a) is None for q, a in turns):
        return None
    return {"bilgi": ctx, "turns": [[q, a] for q, a in turns], "source": SOURCE, "kind": kind,
            "license": LICENSE, "training_allowed": True}


def _cap(s: str) -> str:
    return s[:1].replace("i", "İ").upper() + s[1:]  # Türkçe: i → İ


# ------------------------------------------------------------------ bilgi: otobüs hattı, hava, pazar

def _hw(deps: list[str]) -> int:
    def m(x: str) -> int:
        h, mm = x.split(":")
        return int(h) * 60 + int(mm)
    return m(deps[1]) - m(deps[0]) if len(deps) > 1 else 0


def fact_line(d: dict, f: dict) -> str:
    if f["k"] == "otobus":
        t = _town(d, f["line"])
        center = next(x for x in d["towns"] if x["center"])["name"]
        if f.get("closed"):
            return f"{t['name']}–{center} hattı ({t['km']} km, {t['minutes']} dk): bugün yol kapalı, sefer yok."
        deps = t["departures"]
        return (f"{t['name']}–{center} hattı ({t['km']} km, {t['minutes']} dk): ilk sefer {deps[0]}, son sefer {deps[-1]}, "
                f"{_hw(deps)} dakikada bir.")
    if f["k"] == "hava":
        return f"Bugün hava: en düşük {f['min']}, en yüksek {f['max']} °C, {f['sky']}."
    return f"İlçe pazarı: {f['item']} {f['price']} TL ({f['unit']} başına)."


def ask_fact(d: dict, f: dict, traits: list[str], rng: random.Random) -> str:
    """Kişi soruyu KENDİ tarzıyla sorar"""
    if f["k"] == "otobus":
        n = f["line"]
        if "kisa" in traits:
            return rng.choice([f"{n} otobüsü?", f"{n} otobüs saatleri", f"{n} seferleri ne zaman"])
        if "resmi" in traits:
            return rng.choice([f"Merhaba, {n} hattının sefer saatlerini öğrenebilir miyim?", f"İyi günler, {n} otobüsü hangi saatlerde kalkıyor?"])
        return rng.choice([f"{n} otobüsü kaçta kalkıyor?", f"{n}'a otobüs ne zaman var?", f"Orion, {n} otobüsünün saatleri ne?"])
    if f["k"] == "hava":
        if "kisa" in traits:
            return rng.choice(["Hava?", "Bugün hava nasıl", "Hava durumu"])
        if "resmi" in traits:
            return rng.choice(["Merhaba, bugünkü hava durumunu öğrenebilir miyim?", "İyi günler, bugün hava nasıl olacak?"])
        return rng.choice(["Bugün hava nasıl?", "Dışarısı nasıl bugün, hava ne durumda?", "Orion, bugün hava nasıl olacak?"])
    if "kisa" in traits:
        return rng.choice([f"{f['item']} kaç para", f"{f['item']} fiyatı?"])
    if "resmi" in traits:
        return f"Merhaba, ilçe pazarında {f['item']} fiyatı nedir?"
    return rng.choice([f"Pazarda {f['item']} kaç lira?", f"{_cap(f['item'])} bu hafta kaç para?"])


JOKE = {"otobus": ["Son seferi kaçırırsan yürümek uzun sürer, ayakkabını ona göre seç.",
                   "Otobüs dakik; şoförü beklemek yerine sen onu bekle."],
        "hava": ["Şemsiyeyi unutursan bulutlar seni unutmaz.", "Hava ne derse desin, çay her havaya uyar."],
        "pazar": ["Pazarlık hakkın saklı, ama tezgâhtar da hazırlıklı.", "Fiyat bu; gülümsemek bedava."]}


def answer(d: dict, f: dict, traits: list[str], rng: random.Random) -> str:
    """Aynı bilgi, istenen üslupla. Rakamlar her üslupta aynıdır."""
    kisa, ayr, resmi, esp, sade = (t in traits for t in TRAIT_ORDER)
    if f["k"] == "otobus":
        t = _town(d, f["line"])
        center = next(x for x in d["towns"] if x["center"])["name"]
        if f.get("closed"):
            if kisa:
                return f"Bugün sefer yok, {t['name']} yolu kapalı."
            if resmi:
                return f"{t['name']} yolu bugün kapalı olduğundan sefer yapılmamaktadır. Yol açıldığında seferler çizelgeye göre sürecektir."
            if sade:
                return f"Bugün otobüs yok. {t['name']} yolu kapalı. Yol açılınca otobüs yine gelir."
            s = f"Bugün {t['name']} yolu kapalı, o hatta otobüs çalışmıyor; yol açılınca seferler eskisi gibi."
            return s + (" Bugün evde çay keyfi yapmanın tam zamanı." if esp else "")
        deps, hw, dk = t["departures"], _hw(t["departures"]), t["minutes"]
        if kisa:
            core = f"İlk otobüs {_sfx(deps[0], 'loc')}, sonuncusu {_sfx(deps[-1], 'loc')}; {hw} dakikada bir geçiyor, yol {dk} dakika sürüyor."
        elif resmi:
            core = (f"{t['name']}–{center} hattında seferler {deps[0]} ile {deps[-1]} arasında {hw} dakikada bir yapılmaktadır. "
                    f"Yolculuk {dk} dakika sürmektedir.")
        elif sade:
            core = f"Otobüs sabah {_sfx(deps[0], 'loc')} başlar, son otobüs {deps[-1]}. {hw} dakikada bir gelir. Yol {dk} dakika."
        else:
            core = (f"{t['name']} otobüsü sabah ilk seferini {_sfx(deps[0], 'loc')}, son seferini {_sfx(deps[-1], 'loc')} yapıyor; "
                    f"arada {hw} dakikada bir geçiyor, yol da {dk} dakika sürüyor.")
        if ayr and not kisa:
            core += (f" Hat {t['km']} km uzunluğunda; sabahki ilk iki sefer {deps[0]} ve {deps[1]}. "
                     f"Son seferi kaçırırsan ertesi sabaha kadar başka otobüs bulamazsın, ona göre çıkmanı öneririm.")
    elif f["k"] == "hava":
        mn, mx, sky = f["min"], f["max"], f["sky"]
        cold = mx <= 5
        if kisa:
            core = f"Hava {sky}, sıcaklık {mn} ile {mx} derece arası."
        elif resmi:
            core = f"Bugün hava {sky}; sıcaklığın en düşük {mn}, en yüksek {mx} °C olması beklenmektedir."
        elif sade:
            core = f"Bugün hava {sky}. En soğuk {mn} derece, en sıcak {mx} derece." + (" Kalın giyin." if cold else "")
        else:
            core = f"Bugün hava {sky}, en düşük {mn}, en yüksek {mx} °C." + (" Sıkı giyin." if cold else "")
        if ayr and not kisa:
            core += (f" Gün içinde sıcaklık {mx - mn} derece değişiyor; sabah ve akşam {mn} dereceye yakın olur, "
                     f"en sıcak saatler öğleden sonra.")
    else:
        item, price, unit = f["item"], f["price"], f["unit"]
        if kisa:
            core = f"{_cap(item)} {unit} başına {price} lira."
        elif resmi:
            core = f"İlçe pazarında {item} fiyatı {unit} başına {price} TL'dir."
        elif sade:
            core = f"{_cap(item)} bir {unit} {price} lira."
        else:
            core = f"Pazarda {item} {unit} başına {price} TL."
        if ayr and not kisa:
            core += f" Yani 3 {unit} alırsan {3 * price} TL, 5 {unit} alırsan {5 * price} TL ödersin."
    if esp and not resmi:
        core += " " + rng.choice(JOKE[f["k"]])
    return core


def tarz_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v, f = r["v"], r["v"]["fact"]
        traits, known, learn = list(v["traits"]), list(v["known"]), v["learn"]
        ctx = " ".join(x for x in (fact_line(d, f), uslup_line(known)) if x)
        q = ask_fact(d, f, traits, rng)
        turns = [(q, answer(d, f, known, rng))]
        kind = "tarz-bilinen" if known else "tarz-varsayilan"
        if learn:
            now = known + [learn]
            turns.append((rng.choice(ASK_STYLE[learn]), ACK[learn] + " " + answer(d, f, now, rng)))
            kind = f"tarz-ogren-{learn}"
        out.append(_row(ctx, turns, kind))
    return [x for x in out if x]


# ------------------------------------------------------------------ hafıza

# haber → (ikinci tekil anlatım, hâl sorusu, iyi cevap, kötü cevap, iyiye, kötüye, üzücü mü)
NEWS = {
    "annem hastaneye kaldırıldı": ("annenin hastaneye kaldırıldığını", "Annen nasıl?", "Daha iyi, taburcu oldu.", "Hâlâ hastanede.",
                                   "Çok sevindim, geçmiş olsun!", "Üzüldüm, acil şifalar diliyorum. Bir şey lazım olursa söyle.", True),
    "yarın ehliyet sınavım var": ("ehliyet sınavın olduğunu", "Ehliyet sınavın nasıl geçti?", "Geçtim!", "Kaldım maalesef.",
                                  "Tebrikler, harika!", "Üzülme, bir dahakine olur; çoğu kişi ikinci denemede geçiyor.", False),
    "iş görüşmesine çağırdılar": ("iş görüşmesine çağrıldığını", "İş görüşmen nasıl geçti?", "İşe aldılar!", "Olmadı, başkasını almışlar.",
                                  "Çok sevindim, hayırlı olsun!", "Üzüldüm. Bu deneyim bir sonrakinde işine yarar.", False),
    "kızım okula başladı": ("kızının okula başladığını", "Kızın okula alıştı mı?", "Çok sevdi.", "Biraz zorlanıyor.",
                            "Ne güzel, sevindim!", "İlk haftalar zor olur, genelde birkaç haftada alışırlar.", False),
    "evi boyatmaya başladık": ("evi boyatmaya başladığınızı", "Boya işi bitti mi?", "Bitti, çok güzel oldu.", "Daha bitmedi, usta gelmedi.",
                               "Eline sağlık, güle güle oturun!", "Umarım usta yakında gelir; bitince bir oh dersin.", False),
    "babamın ameliyatı var": ("babanın ameliyatı olacağını", "Babanın ameliyatı nasıl geçti?", "İyi geçti, toparlanıyor.",
                              "Biraz sıkıntılı geçti.", "Çok sevindim, geçmiş olsun!",
                              "Üzüldüm, acil şifalar. Yanında olman ona iyi gelir.", True),
    "kardeşim düğün yapıyor": ("kardeşinin düğün yapacağını", "Kardeşinin düğünü nasıl geçti?", "Çok güzeldi.",
                               "Yağmur yüzünden ertelendi.", "Ne güzel, mutluluklar!", "Olsun, ertelenen düğün daha güzel olur.", False),
    "bahçeye fide diktim": ("bahçeye fide diktiğini", "Fideler tuttu mu?", "Hepsi tuttu.", "Don vurdu, çoğu gitti.",
                            "Harika, eline sağlık!", "Yazık olmuş. Don geçince yeniden dikersin; örtü de işe yarar.", False),
}
OPEN_HI = ["Selam.", "Günaydın.", "Merhaba Orion.", "İyi akşamlar."]


def _mem(notes: str) -> str:
    return f"Asistan › Hafıza: {notes}"


def hafiza_rows(recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v = r["v"]
        n = NEWS.get(v["what"])
        if not n:
            continue
        you, ask, good, bad, a_good, a_bad, sad = n
        op = v["op"]
        if op == "anlat":
            # 2026-12-28: üç sabit cümle aynı cevap sınırında eriyordu (2186 satırdan 60'ı kalıyordu); cevap ne not
            # edildiğini söyler (konuya bağlı) ve aynı anlamı farklı söyler
            yc = _cap(you)
            if "sınav" in v["what"] or "görüşme" in v["what"]:
                a = rng.choice([f"Başarılar, eminim iyi geçecek! {yc} not aldım, sonra nasıl geçtiğini sorarım.",
                                f"Bol şans! {yc} not ettim; sonucu merak ediyorum, sonra sorarım.",
                                f"Başarılar dilerim. {yc} aklımda tutuyorum; nasıl geçtiğini sonra sorarım."])
            elif sad:
                a = rng.choice([f"Geçmiş olsun, çok üzüldüm. {yc} not aldım; birkaç gün sonra nasıl olduğunu sorarım.",
                                f"Çok üzüldüm, geçmiş olsun. {yc} not ettim; birkaç gün içinde hâlini sorarım.",
                                f"Geçmiş olsun. {yc} aklımda tutuyorum; sonra nasıl olduğunu sorarım."])
            else:
                a = rng.choice([f"Ne güzel! {yc} not aldım; birkaç gün sonra nasıl geçtiğini sorarım.",
                                f"Sevindim. {yc} not ettim; nasıl gittiğini sonra sorarım.",
                                f"Ne güzel haber. {yc} aklımda; birkaç gün sonra sorarım."])
            out.append(_row(_mem("bu kişiyle ilgili not yok."), [(_cap(v["what"]) + ".", a)], "hafiza-not"))
        elif op == "unut":
            first = rng.choice(["Geçmiş olsun, çok üzüldüm.", "Çok üzüldüm, geçmiş olsun."] if sad else ["Anladım.", "Peki.", "Öyle mi?"]) + \
                " " + rng.choice([f"{_cap(you)} not aldım.", "Not aldım.", f"{_cap(you)} not ettim."])
            forget = rng.choice(["Aslında bunu unut, kimse bilmesin.", "Bunu not etme, unut lütfen.", "Bunu sil, konuşmak istemiyorum."])
            gone = rng.choice([f"Tamam, {you} yazdığım notu sildim; bir daha açmayacağım.",
                               "Tamam, notu sildim; bir daha açmayacağım.",
                               f"Peki, sildim; {you} bir daha konu etmem.",
                               f"Anlaşıldı, notu sildim; bu konuyu kendiliğimden açmayacağım."])
            out.append(_row(_mem("bu kişiyle ilgili not yok."), [(_cap(v["what"]) + ".", first), (forget, gone)], "hafiza-unut"))
        elif op == "sor":
            ago = v["ago"]
            ctx = _mem(f"{ago} gün önce: \"{v['what']}\".")
            q1 = rng.choice(OPEN_HI)
            a1 = f"{q1.rstrip('.')}! {ago} gün önce {you} söylemiştin. {ask}"
            # 2026-12-31 (K01): 8 haber × 2 tepki aynı cevap tavanına takılıyordu. Tepkiden sonra hafıza notunun
            # yeni hâli önerilir (sonuç + kaç gün sonra öğrenildiği): kayıt güncellemesi konuşmanın kendisinden çıkar
            sonuc = (good if v["good"] else bad).rstrip(".!").lower()
            guncel = f"{ago} gün sonra sordum: \"{sonuc}\""
            turns = [(q1, a1), ((good if v["good"] else bad),
                                (a_good if v["good"] else a_bad) + f" Notu güncelleyeyim mi? Yeni hâli: {guncel}.")]
            out.append(_row(ctx, turns, "hafiza-sor"))
        elif op == "hatirla":
            ago = v["ago"]
            q = rng.choice(["Geçen sefer sana ne anlatmıştım?", "En son sana ne demiştim, hatırlıyor musun?", "Benimle ilgili ne not almıştın?"])
            if v["forgotten"]:
                ctx = _mem(f"{ago} gün önce bir not, kişinin isteğiyle silindi.")
                # 2026-12-25: cevap notun ne zamanki olduğunu anar (aynı cümle yüzlerce kez tekrar ediyordu)
                a = pick([f"{ago} gün önceki notu unutmamı istemiştin, sildim; içeriğini bilmiyorum. Yeniden anlatmak istersen dinlerim.",
                                f"{ago} gün önce bir not vardı ama senin isteğinle sildim; ne yazdığını artık bilmiyorum. Anlatırsan yeniden not alırım.",
                                f"Onu unutmamı istemiştin: {ago} gün önceki notu sildim, içeriği bende yok. İstersen baştan anlat."], ago, "kurgu_asistan.py")
                kind = "hafiza-silinmis"
            else:
                ctx = _mem(f"{ago} gün önce: \"{v['what']}\".")
                a = f"{ago} gün önce {you} söylemiştin. {ask}"
                kind = "hafiza-hatirla"
            turns = [(q, a)]
            if not v["forgotten"] and random.Random(f"{ctx}|hatirla").random() < 0.5:
                # M07: notun tarihinden yeniden hesap (gün → hafta ve gün)
                w, r = divmod(ago, 7)
                sure = f"{w} hafta" + (f" {r} gün" if r else "") if w else f"{ago} gün"
                turns.append(("Üzerinden ne kadar zaman geçti?", f"{ago} gün geçti; yani {sure}." if w else f"{ago} gün geçti."))
            out.append(_row(ctx, turns, kind))
    return [x for x in out if x]


# ------------------------------------------------------------------ netleştirme

ASKQ = {"town": ["{f} nerede oturuyor?", "{f} hangi kasabada oturuyor?"], "job": ["{f} ne iş yapıyor?", "{f} ne iş yapar?"],
        "age": ["{f} kaç yaşında?", "{f} kaç yaşındaydı?"]}


def _who(c: dict) -> str:
    return f"{c['name']} ({c['town']}, {c['job'].lower()}, {c['age']})"


def _fact_of(c: dict, ask: str) -> str:
    if ask == "town":
        return f"{c['name']} {c['town']} kasabasında oturuyor."
    if ask == "job":
        return f"{c['name']} {c['job'].lower()} olarak çalışıyor."
    return f"{c['name']} {c['age']} yaşında."


def _list(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ve " + names[-1]


def netlestir_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    center = next(x for x in d["towns"] if x["center"])["name"]
    for r in recs:
        v = r["v"]
        if v["op"] == "adas":
            cands, f = v["cands"], v["first"]
            ctx = "Rehber: " + "; ".join(_who(c) for c in cands) + "."
            q = rng.choice(ASKQ[v["ask"]]).format(f=f)
            num = {2: "iki", 3: "üç"}[len(cands)]
            # 2026-12-31 (K01): ayırt edici bilgi de söylenir (iş, kasaba): seçmek kolaylaşır, kalıp tek değil
            ayir = "job" if len({c.get("job") for c in cands}) == len(cands) and all(c.get("job") for c in cands) else \
                "town" if len({c.get("town") for c in cands}) == len(cands) else None
            adlar = [c["name"] + (f" ({c[ayir].lower() if ayir == 'job' else c[ayir]})" if ayir else "") for c in cands]
            a1 = f"Rehberde {num} {f} var: {_list(adlar)}. Hangisini soruyorsun?"
            c = cands[v["pick"]]
            sur = c["name"].split(" ", 1)[1]
            towns = [x["town"] for x in cands]
            q2 = (f"{c['town']}'taki." if towns.count(c["town"]) == 1 and rng.random() < 0.4 else
                  rng.choice([f"{sur} olanı.", f"{c['name']}.", f"{sur}."]))
            out.append(_row(ctx, [(q, a1), (q2, _fact_of(c, v["ask"]))], "netlestir-adas"))
        else:
            ta, tb = _town(d, v["a"]), _town(d, v["b"])
            ctx = " ".join(fact_line(d, {"k": "otobus", "line": t["name"]}) for t in (ta, tb))

            def bus(t: dict) -> str:
                deps = t["departures"]
                return (f"{t['name']} otobüsü ilk seferini {_sfx(deps[0], 'loc')}, sonuncusunu {_sfx(deps[-1], 'loc')} yapıyor; "
                        f"{_hw(deps)} dakikada bir geçiyor, yol {t['minutes']} dakika sürüyor.")
            if r["town"] == center and rng.random() < 0.5:
                # Merkezden her hatta otobüs var: soru belirsiz, önce sorulur
                turns = [(rng.choice(["Otobüs kaçta?", "Otobüs ne zaman kalkıyor?"]),
                          f"Merkezden {ta['name']} ve {tb['name']} dahil birkaç hatta otobüs var. Hangi kasabaya gideceksin?"),
                         (f"{ta['name']}.", bus(ta))]
                out.append(_row(ctx, turns, "netlestir-belirsiz"))
                continue
            turns = [(rng.choice([f"{ta['name']} otobüsü kaçta?", f"{ta['name']}'a otobüs ne zaman?"]), bus(ta)),
                     (rng.choice([f"Hayır, {tb['name']} demek istedim.", f"Pardon, {tb['name']} diyecektim.", f"Yanlış söyledim, {tb['name']}."]),
                      "Anladım. " + bus(tb))]
            out.append(_row(ctx, turns, "netlestir-duzelt"))
    return [x for x in out if x]


# ------------------------------------------------------------------ ton

def _takip(d: dict, f: dict, ctx: str, kisa: bool) -> tuple[str, str] | None:
    """M07 (2026-12-30): olgudan yeniden hesaplanan ikinci tur; seçimi satırın kendi olgusu yapar (ortak akış tüketilmez)."""
    g = random.Random(f"{ctx}|takip")
    if g.random() >= 0.5:
        return None
    if f["k"] == "hava":
        fark = f["max"] - f["min"]
        return ("En düşükle en yüksek arasında kaç derece fark var?",
                f"{fark} derece." if kisa else f"{fark} derece fark var.")
    if f["k"] == "otobus":
        if f.get("closed"):
            return None
        deps = _town(d, f["line"])["departures"]
        if len(deps) < 2:
            return None
        return ("İlk seferi kaçırırsam sonraki kaçta?", f"{deps[1]}." if kisa else f"Sonraki sefer {deps[1]}.")
    n = g.choice([2, 3])
    t = n * f["price"]
    return (f"{n} {f['unit']} alsam kaç lira tutar?",
            f"{t} lira." if kisa else f"{n} × {f['price']} = {t} lira.")


def ton_rows(d: dict, recs: list[dict], rng: random.Random) -> list[dict]:
    out = []
    for r in recs:
        v, f = r["v"], r["v"]["fact"]
        mood = v["mood"]
        ctx = fact_line(d, f)
        q0 = ask_fact(d, f, [], rng)
        if mood == "kizgin":
            why = v.get("why") or "yol"
            q = rng.choice([f"Yine yol kapanmış ({why}), bıktım artık! {_cap(q0)}", f"Of, yol gene kapalı! {_cap(q0)}"])
            a = rng.choice(["Haklısın, gerçekten sinir bozucu.", "Anlıyorum, can sıkıcı bir durum."]) + " " + answer(d, f, [], rng)
        elif mood == "uzgun":
            q = rng.choice(["Moralim çok bozuk bugün... ", "Hiç iyi değilim bugün. "]) + _cap(q0)
            a = rng.choice(["Bunu duyduğuma üzüldüm, umarım gün içinde biraz rahatlarsın.",
                            "Geçmiş olsun, zor bir dönem. Konuşmak istersen buradayım."]) + " " + answer(d, f, [], rng)
        elif mood == "neseli":
            q = rng.choice(["Maçı kazandık!! ", "Bugün maçı aldık, keyfim yerinde! "]) + _cap(q0)
            a = rng.choice(["Tebrikler, harika haber!", "Helal olsun, ne güzel!"]) + " " + answer(d, f, [], rng)
        elif mood == "heyecanli":
            job = v.get("why") or "iş"
            q = f"{_cap(job)} ilanına başvurdum, çok heyecanlıyım! {_cap(q0)}"
            a = rng.choice(["Başarılar, eminim iyi geçecek!", "Ne güzel, bol şans!"]) + " " + answer(d, f, [], rng)
        else:
            q = rng.choice([f"Acelem var. {q0}", f"Çabuk söyle, {q0}" if q0.startswith(tuple("ABCÇDEFGHIİJKLMNOÖPRSŞTUÜVYZ")) and not q0.startswith(("Bugün", "Pazarda", "Dışarısı", "Orion")) else f"Çabuk söyle. {q0}", f"Hızlı lütfen. {q0}"])
            a = answer(d, f, ["kisa"], rng)
        turns = [(q, a)]
        ek_tur = _takip(d, f, ctx + mood, mood == "aceleci")
        if ek_tur:
            turns.append(ek_tur)
        out.append(_row(ctx, turns, f"ton-{mood}"))
    return [x for x in out if x]


# ------------------------------------------------------------------ kavanoz (Leitner)

BOXES = 5
EVERY = {k: 2 ** (k - 1) for k in range(1, BOXES + 1)}  # kutu → kaç günde bir: 1, 2, 4, 8, 16
_WORDS: dict[str, list[tuple[str, list[str]]]] | None = None


def words(path: Path = SOURCE_DIR) -> dict[str, list[tuple[str, list[str]]]]:
    """Sözlükten (kelime, [anlamlar]); en: İngilizce kelime → Türkçe anlamlar; tr: Türkçe → İngilizce"""
    global _WORDS
    if _WORDS is None:
        s = json.loads(Path(path).read_text(encoding="utf-8"))
        _WORDS = {k: [(e["w"], [a[0] for a in e["an"]]) for e in s[k] if e.get("an")] for k in ("en", "tr")}
    return _WORDS


class Jar:
    """Bir öğrencinin kavanozu: kelime → (kutu, son soruluş günü)"""

    def __init__(self, lang: str, seed: int):
        self.lang, self.box, self.last, self.learned = lang, {}, {}, set()
        self.order = list(range(len(words()[lang])))
        random.Random(seed).shuffle(self.order)
        self.next_new = 0

    def due(self, day: int) -> list[int]:
        return sorted((i for i, b in self.box.items() if day - self.last[i] >= EVERY[b]), key=lambda i: (self.box[i], self.last[i]))

    def session(self, day: int, n: int) -> list[int]:
        pick = self.due(day)[:n]
        while len(pick) < n and self.next_new < len(self.order):
            i = self.order[self.next_new]
            self.next_new += 1
            self.box[i], self.last[i] = 1, day - 1
            pick.append(i)
        return pick

    def mark(self, i: int, day: int, ok: bool) -> int:
        b = self.box[i]
        self.last[i] = day
        if ok and b == BOXES:
            del self.box[i]
            self.learned.add(i)
            return 0
        self.box[i] = min(BOXES, b + 1) if ok else 1
        return self.box[i]


def _tally(oks: list[str], bads: list[str]) -> str:
    """Oturum sonu sayımı kelimeleriyle (2026-12-09, Oturum 3 karnesi: "3 doğru, 2 yanlış" sayısını geçmişten çıkaramıyordu)."""
    parts = []
    if oks:
        parts.append("doğrular " + ", ".join(f"'{w}'" for w in oks))
    if bads:
        parts.append("yanlışlar " + ", ".join(f"'{w}'" for w in bads))
    return "; ".join(parts) + f" → {len(oks)} doğru, {len(bads)} yanlış."


def _p_ok(word: str, box: int) -> float:
    base = 0.35 + (zlib.crc32(word.encode()) % 40) / 100  # kelimenin zorluğu: 0.35–0.74
    return min(0.95, base + 0.12 * (box - 1))


def _jar_line(jar: Jar, lang: str) -> str:
    ws = words()[lang]
    by: dict[int, list[str]] = {}
    for i, b in sorted(jar.box.items(), key=lambda x: x[0]):
        by.setdefault(b, []).append(ws[i][0])
    name = "İngilizce" if lang == "en" else "Türkçe→İngilizce"
    parts = [f"{b}. kutu: {', '.join(by[b][:4])}" + (f" (+{len(by[b]) - 4})" if len(by[b]) > 4 else "") for b in sorted(by)]
    return f"Asistan › Kavanoz ({name}): " + ("; ".join(parts) if parts else "boş") + f"; öğrenilen {len(jar.learned)}."


def kavanoz_rows(recs: list[dict], rng: random.Random) -> list[dict]:
    jars: dict[tuple[str, str], Jar] = {}
    out = []
    for r in sorted(recs, key=lambda x: x["day"]):
        who, lang, day = r["who"]["name"], r["v"]["lang"], r["day"]
        jar = jars.get((who, lang))
        if jar is None:
            jar = jars[(who, lang)] = Jar(lang, zlib.crc32(f"{who}|{lang}".encode()))
        due = set(jar.due(day))
        items = jar.session(day, int(r["v"]["n"]))
        if not items:
            continue
        ws = words()[lang]

        # Sonraki cevapları değil, yalnız çekilişten hemen sonraki durumu göster.
        plan = ", ".join(f"{ws[i][0]} ({jar.box[i] if i in due else 'yeni'})" for i in items)
        direction = "İngilizce→Türkçe" if lang == "en" else "Türkçe→İngilizce"
        ctx = f"Asistan › Kavanoz ({direction}), {day}. gün. Sıra (kutu numarası veya yeni): {plan}."
        repeats = len(due.intersection(items))
        def prompt(i: int) -> str:
            w = ws[i][0]
            return f"'{w}' ne demek?" if lang == "en" else f"'{w}' İngilizcesi ne?"
        turns: list[tuple[str, str]] = []
        q = rng.choice(["Kelime çalışalım.", "Kavanozdan sor.", "Bugünkü kelimeleri soralım."])
        right = wrong = 0
        oks: list[str] = []
        bads: list[str] = []
        for k, i in enumerate(items):
            w, means = ws[i]
            b = jar.box[i]
            ok = rng.random() < _p_ok(w, b)
            ask = prompt(i)
            if k == 0:
                lead = (f"{len(items)} yeni kelimeyle başlayalım." if not repeats else
                        f"Bugün {repeats} kelimenin tamamı tekrar." if repeats == len(items) else
                        f"Önce {repeats} tekrar, sonra {len(items) - repeats} yeni kelime var.")
                turns.append((q, f"{lead} {ask}"))
            if ok:
                said = means[0] if len(means) == 1 or rng.random() < 0.7 else rng.choice(means[1:])
            else:
                other = [m for j, (_, ms) in enumerate(ws) if j != i for m in ms[:1] if m not in means]
                said = rng.choice(other) if other and rng.random() < 0.7 else rng.choice(["Bilmiyorum.", "Hatırlamadım.", "Hmm, unuttum."])
            raw = said
            if (len(said) < 3 or rng.random() < 0.3) and said[-1] not in ".?":  # kısa cevap cümle içinde (süzgeç 3 harften kısayı atar)
                said = rng.choice([f"Sanırım {said}.", f"{_cap(said)} mi?", f"Bence {said}."])
            nb = jar.mark(i, day, ok)
            (oks if ok else bads).append(w)
            if ok:
                right += 1
                head = "Doğru!" if raw == means[0] else f"Doğru, o da olur; en yaygın anlamı '{means[0]}'."
                tail = "Bunu öğrendin, kavanozdan çıktı." if nb == 0 else f"'{w}' {nb}. kutuya çıktı."
            else:
                wrong += 1
                head = f"Olmadı: '{w}', '{means[0]}' demek."
                # İlk kutu sabit kuraldır; sayı yerine kelime kullan, gün ve karşı-olguyu koru.
                other = "kavanozdan çıkacaktı" if b == BOXES else f"{b + 1}. kutuya geçecekti"
                tail = ("Kavanozun başına, ilk kutuya döndü.",
                        "İlk kutuya geri koydum.",
                        "Baştaki kutuya döndü.")[len(w) % 3]
                tail += f" {day + EVERY[1]}. gün tekrara uygun."
                if wrong == 1:
                    tail += f" Doğru olsaydı {other}."
            nxt = (f" Sıradaki: {prompt(items[k + 1])}" if k + 1 < len(items)
                   else " Bugünlük bitti: " + _tally(oks, bads))
            turns.append((said, f"{head} {tail}{nxt}"))
        out.append(_row(ctx, turns, f"kavanoz-{lang}"))
    return [x for x in out if x]


def asistan_rows(d: dict, rng: random.Random) -> list[dict]:
    recs = d.get("asistan") or []
    by: dict[str, list[dict]] = {}
    for r in recs:
        by.setdefault(r["sys"], []).append(r)
    return (tarz_rows(d, by.get("tarz", []), rng) + hafiza_rows(by.get("hafiza", []), rng)
            + netlestir_rows(d, by.get("netlestir", []), rng) + ton_rows(d, by.get("ton", []), rng)
            + kavanoz_rows(by.get("kavanoz", []), rng))
