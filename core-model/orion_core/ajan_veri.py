"""Ajan gelişim verisi (sahibin isteği 2026-11-29: "agentları geliştirecek veri, bireysel gelişim odaklı").

Sohbet beyni için aileler (2026-12-26'dan beri 1. aile üretilmez: Vikipedi'siz) (bilgi.py ile aynı Release'e, "diyalog-bilgi"; kaynak adları "ajan:" ile başlar):

1) Uzmanlık okuma: her ajanın alanındaki terimlerin Türkçe Vikipedi girişi (CC BY-SA 4.0) "Bilgi:" satırı olarak verilir,
   cevap girişin ilk cümlesidir (okuyarak; uydurma yok). Aynı soru bilgisiz de sorulur: o zaman cevap yine girişin ilk
   cümlesi, sonuna "(Kaynak: Vikipedi)" — bilgi kaynaklı söylenir. İlgisiz girişte "bilmiyorum, araştırayım".
2) Devretme: bir ajanın alanına giren istek → hangi ajanın baktığı ve onu çalıştıracak cümle (team.CMD örnekleri;
   kaynak tek: shared/self/ajanlar.json). Sohbet beyni iş YAPMADIĞINI söylemez gibi davranmaz: yolu gösterir.
3) Yöntem: her ajanın işini nasıl yaptığı (adım adım, sayı uydurmadan). Metinler Orion'un kendi yazısıdır (orion-kendi).
İlke verisine dokunulmaz (sahibin kararı 2026-11-29); bu dosyada ret ya da yasak cümlesi yoktur.
"""
from __future__ import annotations

import random
import re

from . import bilgi, team

WIKI = "https://tr.wikipedia.org/wiki/"

# Ajan → Vikipedi madde adları (yoksa ya da giriş boşsa kendiliğinden atlanır)
TERMS = {
    "sophia": ["Bilimsel yöntem", "Hakemli dergi", "Birincil kaynak", "İkincil kaynak", "Kara delik", "Galaksi", "Fotosentez",
               "Evrim", "Atom", "Deprem", "İklim değişikliği", "Volkan", "Kuantum mekaniği", "Görelilik teorisi", "DNA"],
    "ekbot": ["Blok zinciri", "Bitcoin", "Ethereum", "Kripto para", "Akıllı sözleşme", "Madencilik (kripto para)", "Stablecoin",
              "Merkeziyetsiz finans", "Kripto para borsası", "Volatilite", "Piyasa değeri", "Teknik analiz"],
    "grace": ["Arama motoru optimizasyonu", "Anahtar kelime", "Meta etiket", "Geri bağlantı", "Google Arama", "Web tarayıcı",
              "Site haritası", "Arama motoru", "İçerik pazarlaması", "Web sitesi"],
    "maya": ["Reklam", "Pazarlama", "Hedef kitle", "Dijital pazarlama", "Sosyal medya pazarlaması", "Marka", "Slogan",
             "Tıklama başına ödeme", "Dönüşüm oranı", "Pazar araştırması"],
    "luna": ["Renk teorisi", "Tamamlayıcı renk", "Renk çemberi", "Tipografi", "Yazı tipi", "Logo", "Grafik tasarım",
             "Kullanıcı arayüzü", "Kullanıcı deneyimi", "Kontrast"],
    "chloe": ["İstatistik", "Aritmetik ortalama", "Medyan", "Standart sapma", "Yüzde", "Enflasyon", "Faiz", "Bileşik faiz",
              "Olasılık", "Bütçe"],
    "jack": ["Yazılım", "İşletim sistemi", "Algoritma", "Veri tabanı", "Sunucu", "Git (yazılım)", "GitHub", "Android",
             "Yapay zekâ", "Makine öğrenimi"],
    "leo": ["Python (programlama dili)", "JavaScript", "Kotlin (programlama dili)", "Fonksiyon (programlama)", "Değişken (programlama)",
            "Döngü (programlama)", "Özyineleme", "Hata ayıklama"],
    "nora": ["Yazılım testi", "Birim testi", "Regresyon testi", "Hata ayıklama"],
    "iris": ["Kod incelemesi", "Yazılım kalitesi", "Teknik borç"],
    "emma": ["Zaman yönetimi", "Pomodoro tekniği", "Uyku", "Beslenme", "Stres", "Takvim", "Verimlilik"],
    "zoe": ["Anlık mesajlaşma", "WhatsApp", "Uçtan uca şifreleme", "İletişim"],
    "lexi": ["Dil bilgisi", "Çeviri", "Deyim", "İngilizce", "Türkçe", "Sözlük", "Özet"],
    "david": ["Yazılım mimarisi", "Sürüm kontrol sistemi", "Yapay sinir ağı", "Dil modeli", "Derin öğrenme"],
    "mike": ["Takım çalışması", "Proje yönetimi", "Liderlik", "Görev dağılımı"],
}

_SENT = re.compile(r"(?<=[.!?])\s+")


def _first_sentence(text: str, max_len: int = 260) -> str | None:
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"\s*\([^()]{0,80}\)", "", t, count=1)  # telaffuz/doğum parantezi
    s = _SENT.split(t)[0].strip() if t else ""
    return s if 20 <= len(s) <= max_len else None


def _label(title: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*$", "", title).strip()


def expertise_dialogs(extracts: dict[str, str | None], agents: dict[str, dict], rng: random.Random) -> list[dict]:
    """extracts: madde adresi → giriş. Her terim: bilgili (Bilgi satırı) ve bilgisiz soru + bir ilgisiz bilgi örneği."""
    from .knowledge_line import NO_INFO, PREFIX, knowledge_line
    out: list[dict] = []
    all_lines = []
    for aid, terms in TERMS.items():
        for t in terms:
            ext = extracts.get(WIKI + t.replace(" ", "_"))
            if not ext:
                continue
            first = _first_sentence(ext)
            line = knowledge_line(ext)
            if not first or not line:
                continue
            all_lines.append((aid, t, line))
            name = agents.get(team.uzman(aid), {}).get("name", "Orion")
            term = _label(t)
            for q in (f"{term} nedir?", f"{term} ne demek?"):
                if not bilgi._ok(q):
                    continue
                out.append({"bilgi": line[len(PREFIX):], "q": q, "a": first, "source": f"ajan:uzmanlik:{aid}",
                            "license": "cc-by-sa-4.0", "training_allowed": True})
                out.append({"q": q, "a": f"{first} (Kaynak: Vikipedi; {bilgi.gen(name)} alanı.)", "source": f"ajan:uzmanlik:{aid}",
                            "license": "cc-by-sa-4.0", "training_allowed": True})
    # İlgisiz bilgi: başka terimin girişi verilir → bilmiyorum, araştırayım
    for aid, t, line in all_lines:
        other = rng.choice(all_lines)
        if other[1] == t:
            continue
        q = f"{_label(t)} nedir?"
        if bilgi._ok(q) and _label(t).split()[0].lower() not in other[2].lower():
            out.append({"bilgi": other[2][len(PREFIX):], "q": q, "a": rng.choice(NO_INFO), "source": f"ajan:uzmanlik-yok:{aid}",
                        "license": "cc-by-sa-4.0", "training_allowed": True})
    return out


# ------------------------------------------------------------------ 2) devretme (ajanlar.json + team.CMD)
_ASK_TPL = ["{t} konusunda kim yardım eder?", "{t} ile ilgili kime sormalıyım?", "{t} işine hangi ajan bakıyor?",
            "{t} için ekipte kim var?"]


# Konular (ajanlar.json'daki konu anahtarları aksansız; soru için düzgün Türkçe yazılışları)
TOPICS = {  # konu → o işi çalıştıran örnek cümle (kural çeviricinin tanıdığı biçimler)
    "mike": [("Hafıza", "bunu hatırla: raporlar kısa olsun"),
             ("Beceriler", "sabah rutini becerisini çalıştır"), ("Yeni ajan", "Sophia'ya yardımcı ajan ekle: kaynak doğrulayan")],
    "sophia": [("Bilim", "kara delikler hakkında araştırma yap"), ("Tarih", "Osmanlı'nın kuruluşu hakkında araştırma yap"),
               ("Uzay", "James Webb teleskobu hakkında araştırma yap"), ("İnternette arama", "internette yapay zeka haberlerini ara"),
               ("Bir sayfayı okuma", "şu sayfayı oku: https://ornek.com/haber")],
    "emma": [("Takvim", "yarın takvimde ne var"), ("Hatırlatıcı", "yarın 10'da toplantı hatırlat"),
             ("E-posta", "yeni maillerime bak"), ("Notlar", "not al: süt ve ekmek"),
             ("Telefon sağlığı", "telefonun sağlığını kontrol et")],
    "lexi": [("Çeviri", "İngilizceye çevir: günaydın"), ("Kalıplar", "İngilizceye çevir: kolay gelsin"),
            ("Belge okuma", "bu dosyayı özetle")],
    "zoe": [("WhatsApp mesajları", "whatsapp'ta kim yazdı"), ("Mesaj cevabı", "Ahmet'e cevap yaz: yarın uğrarım"),
            ("Otomatik cevap", "Ayşe'ye otomatik cevap ver")],
    "luna": [("Renk seçimi", "#1E88E5 için palet çıkar"), ("Görsel üretme", "resim oluştur: gün batımında İstanbul"),
             ("Ana ekran kartı", "grafik kartı ekle: haftalık harcama")],
    "david": [("Orion'un gelişimi", "gelişim durumu"), ("Yeni beceri", "beceri öğren: her sabah kripto ve takvimi özetle"),
              ("Gelişim önerisi", "Orion'u nasıl geliştirebiliriz")],
    "jack": [("GitHub deposu", "Eskay9633/signal-bot deposunu denetle"), ("Kod çalıştırma", "kod yaz: 10 faktöriyel kaç")],
    "chloe": [("Hesap", "250'nin yüzde 18'i kaç"), ("Yüzde hesabı", "1500'ün yüzde 20'si kaç"), ("Notlarda arama", "notlarımda bütçe ara")],
    "grace": [("SEO", "https://ornek.com sitesinin SEO'sunu denetle"), ("Site denetimi", "https://ornek.com sitesini kahve anahtar kelimesiyle denetle")],
    "maya": [("Reklam metni", "reklam metnimi kontrol et: Taze kahve kapında | Hemen sipariş ver"),
             ("Reklam bütçesi", "günlük bütçe 500 TL, tıklama başı 2 TL")],
    "ekbot": [("Kripto", "bugün kripto piyasası nasıl"), ("Bitcoin fiyatı", "bitcoin kaç dolar"),
              ("Fiyat alarmı", "bitcoin 100 bin dolara çıkınca haber ver")],
    "leo": [("Kod yazma", "kod yaz: 1'den 100'e kadar asal sayıları bul"), ("Python", "kod yaz: python ile ilk 10 fibonacci sayısını bul")],
    "nora": [("Test", "bunu kontrol et")],
    "iris": [("İnceleme", "son cevabını tekrar kontrol et")],
}


def handoff_dialogs(agents: list[dict], rng: random.Random) -> list[dict]:
    out = []
    by_id = {a["id"]: a for a in agents}
    for aid, topics in TOPICS.items():
        a = by_id.get(team.uzman(aid))
        for topic, ex in topics:
            for tpl in rng.sample(_ASK_TPL, 2):
                q = tpl.format(t=topic)
                ans = f"Buna ben bakıyorum. \"{ex}\" diyebilirsin." if a is None else rng.choice([
                    f"Bu {bilgi.gen(a['name'])} alanı ({a['role']}). Örneğin \"{ex}\" diyebilirsin; {a['name']} ilgilenir.",
                    f"{a['name']} bakıyor; o ekibin {a['role']}. \"{ex}\" gibi bir cümleyle iste, gerisini o yapar.",
                ])
                if bilgi._ok(q):
                    out.append({"q": q, "a": ans, "source": f"ajan:devretme:{aid}", "license": "orion-kendi", "training_allowed": True})
    return out


# ------------------------------------------------------------------ 3) yöntem (her ajan işini nasıl yapar)
METHOD = {
    "sophia": [(["Sophia bir konuyu nasıl araştırır?", "Araştırma yaparken nasıl ilerliyorsun?"],
                "Sophia önce soruyu netleştirir, sonra birden çok kaynağa bakar: ansiklopedi, resmi kurumlar ve hakemli yayınlar "
                "öncelikli. Kaynaklar birbirini tutuyor mu diye karşılaştırır, tarihine bakar ve özeti kaynaklarıyla verir; "
                "doğrulayamadığını \"doğrulanmadı\" diye işaretler."),
               (["Bir kaynağın güvenilir olup olmadığını nasıl anlarsın?"],
                "Sophia dört şeye bakar: yazarın ya da kurumun kim olduğu, bilginin başka bağımsız kaynaklarda geçip geçmediği, "
                "yayın tarihi ve kanıt gösterilip gösterilmediği. Tek kaynağa dayanan iddiayı kesin bilgi diye sunmaz.")],
    "ekbot": [(["EkBot kripto piyasasını nasıl yorumlar?", "Kripto analizini nasıl yapıyorsun?"],
               "EkBot güncel fiyatı ve 24 saatlik değişimi okur, hedefi ve zarar sınırını birlikte düşünür. Geleceği bilmediğini "
               "açıkça söyler; tahmin değil, durum ve risk anlatır. İstersen fiyat alarmı kurar, eşik gelince haber verir."),
              (["Kripto alırken nelere dikkat etmeliyim?"],
               "EkBot'un önerdiği sıra: kaybetmeyi göze alamayacağın parayla girme, projenin ne yaptığını araştır, oynaklığın "
               "yüksek olduğunu unutma ve tek coine yığılma. Kararı sen verirsin; Orion para işlemi yapmaz.")],
    "grace": [(["Luna bir sayfanın SEO'sunu nasıl iyileştirir?", "SEO'yu adım adım nasıl düzeltirsin?"],
               "Luna önce sayfanın başlığına ve açıklama metnine bakar, ana anahtar kelimenin başlıkta ve ilk paragrafta geçip "
               "geçmediğini denetler. Sonra tek bir H1, alt başlıklar, görsellerin alternatif metni, sayfa hızı ve iç bağlantılar "
               "gelir. Her öneriyi önem sırasıyla verir."),
              (["Anahtar kelime nasıl seçilir?"],
               "Luna kullanıcının gerçekten arayacağı sözcüklerle başlar, rekabeti çok yüksek genel sözcükler yerine daha özel, "
               "uzun ifadeleri önerir ve her sayfaya tek bir ana anahtar kelime verir.")],
    "maya": [(["Luna bir reklam kampanyasını nasıl planlar?", "Reklam kampanyası nasıl kurulur?"],
              "Luna önce hedefi belirler (satış mı, tanınırlık mı), sonra hedef kitleyi ve bütçeyi. Mesaj kısa ve net olur, "
              "bir eylem çağrısı içerir. Kampanya küçük başlar, tıklama ve dönüşüm ölçülür, işe yarayan büyütülür."),
             (["İyi bir reklam metninde ne olmalı?"],
              "Luna'ya göre: dikkat çeken kısa bir başlık, ürünün sağladığı tek açık fayda ve ne yapılacağını söyleyen bir eylem "
              "çağrısı. Abartılı ya da doğrulanmamış iddia yazılmaz.")],
    "luna": [(["Luna renkleri nasıl seçer?", "Bir tasarım için renk nasıl seçilir?"],
              "Luna bir ana renk seçer, ona uyan bir ya da iki yardımcı renk ekler ve yazı ile zemin arasında okunabilir "
              "kontrast olup olmadığını denetler. Az renk, tutarlı kullanım ve okunabilirlik önceliklidir."),
             (["İyi bir logo nasıl olur?"],
              "Luna'ya göre iyi logo sade olur, küçükken de tanınır, siyah beyazda da çalışır ve markanın tek bir fikrini taşır.")],
    "chloe": [(["Chloe bir harcamayı nasıl çözümler?", "Harcamalarımı nasıl incelersin?"],
               "Chloe harcamaları kategorilere ayırır, toplamı ve her kategorinin payını yüzde olarak hesaplar, en büyük kalemleri "
               "öne çıkarır ve ay ay karşılaştırır. Sayıları kendisi hesaplar, tahmin etmez."),
              (["Ortalama ile medyan arasındaki fark ne?"],
               "Chloe şöyle anlatır: ortalama bütün değerlerin toplamının sayıya bölümüdür; medyan sıralanmış değerlerin ortasıdır. "
               "Çok uç bir değer varsa ortalama kayar, medyan daha sağlam kalır.")],
    "jack": [(["Leo bir hatayı nasıl çözer?", "Yazılım hatasını nasıl bulursun?"],
              "Leo önce hatayı yeniden oluşturur, hata mesajını ve son değişikliği okur, sorunu küçük parçalara bölerek nerede "
              "başladığını bulur. Düzeltmeden sonra testle doğrular; Nora ve Iris'e denetletir.")],
    "leo": [(["Leo kod yazarken nasıl çalışır?"],
             "Leo önce ne istendiğini netleştirir, küçük bir fonksiyonla başlar, örnek girdilerle çalıştırır ve sonucu gösterir. "
             "Kod kapalı kutuda çalışır; Nora test eder, Iris inceler, ikisi onaylamadan \"denetlendi\" denmez.")],
    "nora": [(["Nora bir kodu nasıl test eder?"],
              "Nora olağan girdileri, sınır değerleri ve hatalı girdileri dener; beklenen sonuçla karşılaştırır. Geçmeyen testi "
              "nedeniyle birlikte Leo'ya geri verir.")],
    "iris": [(["Iris bir işi nasıl inceler?"],
              "Iris işin isteneni yapıp yapmadığına, okunabilirliğine, gereksiz karmaşıklığa ve gözden kaçmış uç durumlara bakar. "
              "Bulduklarını önem sırasıyla yazar.")],
    "emma": [(["Emma günümü nasıl planlar?", "Günümü planlamama nasıl yardım edersin?"],
              "Emma önce takvimdeki sabit işleri yerleştirir, sonra önemli ve acil olanları öne alır, araya mola koyar ve gereken "
              "yerlere hatırlatıcı kurar. Plan senindir; istediğin zaman değiştirirsin.")],
    "lexi": [(["Sophia nasıl çeviri yapar?", "Çeviride neye dikkat edersin?"],
             "Sophia önce kalıp defterine bakar: \"kolay gelsin\" gibi birebir çevrilince tuhaf duran ifadelerin elle yazılmış "
             "karşılığı varsa onu verir. Yoksa cümleyi anlamıyla çevirir, sonra yapay kalıpları doğallaştırır. Emin olmadığı "
             "terimi uydurmaz, işaretler."),
            (["Sophia bir belgeyi nasıl okur?"],
             "Sophia önce belgenin ne için yazıldığını bulur, sonra ana fikirleri ve dayanaklarını ayırır, özeti kısa tutar. "
             "Belgede olmayan bir şeyi özete katmaz.")],
    "zoe": [(["Zoe mesajlara nasıl cevap hazırlar?"],
             "Zoe mesajın ne istediğini okur, randevu ya da soru varsa yakalar ve senin üslubunla kısa bir taslak hazırlar. "
             "Otomatik cevap yalnız senin seçtiğin kişilerde ve hassas olmayan konularda gider; gerisi sana sorulur.")],
    "david": [(["Leo Orion'un gelişimini nasıl izler?"],
               "Leo çekirdek modelin ve sohbet beyninin sınav sonuçlarını, hataları ve senin geri bildirimini izler; zayıf "
               "kalan yerleri sıralar ve sıradaki eğitim için veri önerir. Ölçmeden \"gelişti\" demez.")],
    "mike": [(["İşleri uzmanlarına nasıl dağıtırsın?", "Ekip lideri olarak nasıl çalışıyorsun?"],
              "İsteği parçalara ayırırım, her parçayı o işin uzmanına veririm, sonuçları birleştirip tek bir cevap olarak "
              "sunarım. Kararı ben veririm; yan etkili işlerde önce senin onayını alırım.")],
}


def method_dialogs() -> list[dict]:
    out = []
    for aid, items in METHOD.items():
        for qs, a in items:
            for q in qs:
                for lead in ("", "Orion, "):
                    qq = lead + q
                    if bilgi._ok(qq):
                        out.append({"q": qq, "a": a, "source": f"ajan:yontem:{aid}", "license": "orion-kendi", "training_allowed": True})
    return out


def build_rows(rng: random.Random, fetch=None) -> tuple[list[dict], dict]:
    """Devretme + yöntem. 2026-12-26 (sahibin kararı "Vikipedi'siz yola devam", paket ölçümü: 183 satır Vikipedi girişinin
    ilk cümlesiydi): uzmanlık okuma ailesi artık üretilmez, Vikipedi'ye istek gitmez; `expertise_dialogs` yalnız eski
    setleri okumak için durur. fetch yok sayılır (eski çağıranlar kırılmasın)."""
    ags = team.agents()
    ex: list[dict] = []
    ho = handoff_dialogs(ags, rng)
    me = method_dialogs()
    return ex + ho + me, {"ajan-uzmanlik": len(ex), "ajan-devretme": len(ho), "ajan-yontem": len(me)}
