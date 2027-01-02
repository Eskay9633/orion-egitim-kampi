"""Yazı işleri ve dertleşme (2026-12-24; sahibin onayı: dört grubun üçüncüsü "Sohbet ve yazı"). Aile "yazi".

  yazi-mesaj   istenen kişiye, istenen havada kısa mesaj YAZAR (göndermez; göndermek başka iştir ve onay ister)
  yazi-kisalt  az önce yazılan ya da verilen metni kısaltır: asıl bilgi (kim, ne, ne zaman) kalır, süs gider
  yazi-kibar   sert cümleyi aynı anlamla kibarlaştırır
  yazi-duzelt  yazım hatalarını düzeltir; anlamı, sayıları ve adları değiştirmez
  yazi-madde   dağınık anlatımı maddelere böler; olmayan madde eklemez
  yazi-dert    dertleşme: önce anladığını gösterir, sonra tek küçük adım ya da soru; öğüt yağdırmaz

Metin parçalardan kurulur (neden, istek, zaman, kapanış); doğru cevap kurulurken bilinir, uydurma bilgi eklenmez.
SINAV AYRI: durumların ve isteklerin son dörtte biri yalnız `yazi_sinavi`nda geçer. Hepsi KURGU; lisans orion-kendi.
"""
from __future__ import annotations

import random
import re

from .kurgu_isler import ADLAR, _bol, _buyuk, _satir, ek

N_TUR = 22

# (kim, hitap, resmî mi)
KIM = [("patronuma", "Merhaba", 1), ("müdürüme", "İyi günler", 1), ("oğlumun öğretmenine", "Hocam merhaba", 1), ("kızımın öğretmenine", "Hocam iyi günler", 1), ("ev sahibime", "Merhaba", 1), ("müşterime", "Merhabalar", 1),
       ("komşuma", "Merhaba komşum", 1), ("{ad}", "Selam {ad}", 0), ("arkadaşım {ad}", "{ad} selam", 0), ("kuzenim {ad}", "Selam {ad}", 0), ("ablama", "Ablacım", 0), ("anneme", "Anneciğim", 0), ("kardeşime", "Canım kardeşim", 0),
       ("apartman yöneticisine", "İyi günler", 1), ("diş hekiminin sekreterine", "İyi günler", 1), ("teyzeme", "Teyzeciğim", 0), ("antrenörüme", "Hocam selam", 1), ("ustaya", "Usta merhaba", 1)]
# (kullanıcının söyleyişi, resmî cümle, samimi cümle, anahtar sözcük)
DURUM = [("bugün hasta olduğumu, gelemeyeceğimi", "Bugün rahatsızlandığım için gelemeyeceğim.", "Bugün hastayım, gelemiyorum.", "gelemeyeceğim|gelemiyorum"),
         ("yarım saat gecikeceğimi", "Yaklaşık yarım saat gecikeceğim.", "Yarım saat gecikiyorum.", "yarım saat"),
         ("yarınki görüşmeyi cumaya almak istediğimi", "Yarınki görüşmemizi mümkünse cuma gününe almak istiyorum.", "Yarınki buluşmayı cumaya alalım mı?", "cuma"),
         ("ödemeyi pazartesi yapacağımı", "Ödemeyi pazartesi günü yapacağım.", "Parayı pazartesi yolluyorum.", "pazartesi"),
         ("yardımı için teşekkür ettiğimi", "Yardımınız için çok teşekkür ederim.", "Yardımın için çok teşekkürler.", "teşekkür"),
         ("dünkü sözlerim için özür dilediğimi", "Dünkü sözlerim için özür dilerim.", "Dün söylediklerim için özür dilerim.", "özür"),
         ("üst kattan su aktığını", "Tavanımızdan su akıyor, üst kattan geliyor olabilir.", "Tavandan su akıyor, üst kattan geliyor galiba.", "su"),
         ("hafta sonu için izin istediğimi", "Bu hafta sonu için izninizi rica ediyorum.", "Bu hafta sonu izinli olmak istiyorum.", "hafta sonu"),
         ("belgeyi akşama kadar göndereceğimi", "Belgeyi bu akşama kadar göndereceğim.", "Belgeyi akşama kadar atarım.", "belgeyi"),
         ("geziye katılamayacağımızı", "Bu seferki geziye ne yazık ki katılamayacağız.", "Bu geziye gelemiyoruz.", "geziye"),
         ("yeni işi için tebrik ettiğimi", "Yeni işiniz için sizi gönülden tebrik ederim.", "Yeni işin hayırlı olsun, tebrik ederim!", "tebrik"),
         ("kargoyu benim yerime almasını", "Kargomu benim yerime teslim alabilir misiniz?", "Kargomu benim yerime alır mısın?", "kargomu"),
         # yalnız sınav
         ("asansörün bozulduğunu", "Apartmanımızın asansörü bozuldu.", "Asansör bozuldu.", "asansörü|asansör"), ("çantamı sınıfta unuttuğumu", "Çantamı sınıfta unutmuşum.", "Çantamı sınıfta unuttum.", "çantamı"),
         ("randevuyu iptal etmek istediğimi", "Randevumu iptal etmek istiyorum.", "Randevuyu iptal ediyorum.", "iptal"), ("geçmiş olsun dileğimi", "Geçmiş olsun, en kısa sürede iyileşmenizi dilerim.", "Çok geçmiş olsun, çabuk iyileş!", "geçmiş olsun")]
# Bazı sözler herkese yazılmaz: dişçinin sekreterine kargo, öğretmene su kaçağı olmaz (anahtar → kime)
AILE_DOST = ("{ad}", "arkadaşım", "kuzenim", "ablama", "anneme", "kardeşime", "teyzeme", "komşuma")
KIME = {"su": ("komşuma", "ev sahibime", "apartman", "ustaya"), "kargo": AILE_DOST, "ödeme": ("ev sahibime", "ustaya", "apartman", "arkadaşım", "kuzenim"), "hafta sonu": ("patronuma", "müdürüme", "antrenörüme"),
        "gezi": ("oğlumun", "kızımın", "arkadaşım", "kuzenim", "{ad}", "ablama"), "belge": ("patronuma", "müdürüme", "müşterime", "ev sahibime", "apartman"), "asansör": ("apartman", "komşuma", "ustaya", "ev sahibime"),
        "çanta": ("oğlumun", "kızımın"), "iptal": ("diş", "ustaya", "antrenörüme")}


def _kim(g: random.Random, anahtar: str) -> tuple:
    uygun = next((v for k, v in KIME.items() if anahtar.startswith(k)), None)
    return g.choice([k for k in KIM if uygun is None or k[0].startswith(uygun)])


KAPANIS_R = ["Anlayışınız için teşekkür ederim.", "İyi günler dilerim.", "Saygılarımla.", "Kolay gelsin.", "Bilginize sunarım."]
KAPANIS_S = ["Öptüm.", "Sonra konuşuruz.", "Görüşürüz.", "Haber veririm yine.", "Kendine iyi bak."]
SUS_R = ["Umarım iyisinizdir ve her şey yolundadır.", "Sizi bu saatte rahatsız ettiğim için kusura bakmayın.", "Öncelikle iyi çalışmalar dilerim.", "Uzun zamandır yazamadım, umarım keyfiniz yerindedir."]
SUS_S = ["Nasılsın, neler yapıyorsun?", "Umarım keyfin yerindedir.", "Kaç gündür yazacağım, bir türlü olmadı.", "Bu aralar çok koşturuyorum, sorma."]
MESAJ_E = ["{kim} {durum} yazan bir mesaj hazırla", "{kim} {durum} söyleyen kısa bir yazı yazar mısın", "{kim} nasıl yazsam, {durum} söylemem lazım", "{kim} {durum} güzelce anlatan bir mesaj lazım", "{durum} {kim} yazacağım, sen bir metin çıkar", "{kim} mesaj metni: {durum} söyle"]
MESAJ_S = ["{kim} {durum} nasıl söylerim, cümleyi sen kur", "kelimeleri bulamadım; {kim} {durum} bildiren iki satır yaz"]
KISALT_E = ["biraz kısalt şunu", "çok uzun oldu, özü kalsın", "bunu tek cümle yap", "daha kısa olsun", "gereksiz yerleri at", "kısaca söyle aynı şeyi", "lafı uzatmışsın, kırp biraz", "bunun kısası lazım"]
KISALT_S = ["özüne indir bunu", "iki satırı geçmesin, sadeleştir"]
KISALT_M = ["şu mesajı kısalt: {m}", "çok uzun yazmışım, kısasını yap: {m}", "bunun özünü bırak: {m}", "{m} — bunu daha kısa nasıl yazarım"]
KISALT_MS = ["fazlalıkları ayıkla: {m}"]
KIBAR = [("Paramı hemen gönder", "Müsait olduğunda ödemeyi gönderebilir misin? Teşekkür ederim.", "ödemeyi"), ("Bana karışma", "Bu konuda kendi kararımı vermek istiyorum, anlayışın için teşekkürler.", "kararımı"), ("Çok gürültü yapıyorsunuz, susun", "Biraz daha sessiz olabilir misiniz? Ses bize kadar geliyor, teşekkür ederim.", "sessiz"),
         ("Yine geç kaldın, bıktım", "Geç kaldığında zor durumda kalıyorum; bir dahaki sefere zamanında gelebilir misin?", "zamanında"), ("Bu iş olmamış, baştan yap", "Emeğine sağlık. Birkaç yeri değişse daha iyi olacak; bir kez daha bakabilir misin?", "bakabilir"), ("Arabanı kapımın önünden çek", "Aracınızı kapımın önünden alabilir misiniz? Çıkmam gerekiyor, teşekkür ederim.", "aracınızı|arabanızı"),
         ("Gelmeyeceğim, uğraşamam", "Davetin için teşekkür ederim ama bu sefer gelemeyeceğim.", "gelemeyeceğim|gelemem"), ("Cevap versene artık", "Müsait olduğunda cevabını bekliyorum, teşekkürler.", "cevabını|cevabınızı"), ("Fiyatın çok saçma, düş", "Fiyat bütçemi biraz aşıyor; indirim yapma imkânınız var mı?", "indirim"),
         ("Bana bağırma", "Sakin konuşursak birbirimizi daha iyi anlarız.", "sakin"), ("Bu yemek berbat olmuş", "Eline sağlık, damak tadıma göre biraz farklı olmuş.", "eline sağlık"), ("Kitabımı geri ver artık", "Kitabım sende kalmıştı, işin bittiyse geri alabilir miyim?", "kitabım|kitabımı"),
         ("Çocuğun camımı kırdı, öde", "Çocuğunuz oynarken camımız kırıldı; masrafı nasıl karşılayabileceğimizi konuşabilir miyiz?", "camımız|camım|camı"), ("Toplantıyı boşuna uzatma", "Vaktimiz sınırlı, ana konulara geçebilir miyiz?", "konulara|konuya"), ("Borcunu ne zaman ödeyeceksin", "Müsait olduğunda borcu ne zaman ödeyebileceğini söyler misin? Ona göre plan yapacağım.", "ödeyebileceğini"), ("Misafir istemiyorum, gelmeyin", "Bu aralar misafir ağırlayacak durumda değiliz, başka bir gün görüşsek olur mu?", "misafir"),
         ("Sıramı kaptın, geri çekil", "Pardon, sırada ben vardım; geçebilir miyim?", "sırada"), ("Sigaranı burada içme", "Dumanı bize geliyor, sigaranızı biraz uzakta içebilir misiniz?", "uzakta"), ("Çöpünü kapıma koyma", "Çöpünüzü kapımın önüne bırakmazsanız sevinirim, teşekkür ederim.", "çöpünüzü"),
         ("Lafımı kesme", "Sözümü bitireyim, sonra seni dinlemek isterim.", "sözümü"), ("Yanlış ürün göndermişsiniz, rezalet", "Bana farklı bir ürün gelmiş; doğrusuyla değiştirebilir misiniz?", "ürün"), ("Bu saatte arama beni", "Geç saatte telefona bakamıyorum, gündüz konuşabilir miyiz?", "gündüz"),
         ("Beni bir daha arama", "Bir süre konuşmak istemiyorum; beni aramazsan sevinirim.", "aramazsan|aramanı|aramasan")]
KIBAR_E = ["şunu daha kibar söyle: {m}", "bu biraz sert oldu, yumuşat: {m}", "{m} demek istiyorum ama kırmadan, nasıl desem", "kavga çıkmasın, nazikçe yaz: {m}", "bunu kibarca nasıl söylerim: {m}"]
KIBAR_S = ["gönül kırmayacak hâle getir: {m}"]
HATA = {"herkes": "herkez", "yalnız": "yanlız", "yanlış": "yalnış", "her şey": "herşey", "bir şey": "birşey", "şimdi": "şindi", "teşekkür": "teşekür", "eğer": "eyer", "birkaç": "bir kaç", "pek çok": "pekçok",
        "program": "proğram", "hoş geldiniz": "hoşgeldiniz", "sürpriz": "süpriz", "egzersiz": "egsersiz", "tıraş": "traş", "orijinal": "orjinal", "makine": "makina"}
DUZ = ["Yarın herkes saat {s}'de meydanda olacak.", "Bu işte yalnız değilsin, {ad} da yanında.", "Tarifte yanlış bir ölçü var, {n} kaşık yeterli.", "Pazardan her şey {n}00 liraya geldi.", "Sana bir şey soracağım, {s}'de müsait misin?", "Şimdi çıkıyorum, {n} dakika sonra oradayım.", "Yardımın için teşekkür ederim {ad}.",
       "Eğer yağmur yağarsa {s}'de evde buluşuruz.", "Toplantıya birkaç kişi geç kaldı, {n} dakika bekledik.", "Yeni program {n} gün sonra başlıyor.", "Köyümüze hoş geldiniz, {ad} sizi bekliyor.", "{ad} için küçük bir sürpriz hazırladık.", "Doktor günde {n} dakika egzersiz önerdi.", "Dükkânda {n} eski makine duruyor.",
       "Sergide pek çok orijinal resim vardı, {n} tanesini beğendim.", "Berber {s}'de açılıyor, tıraş için erken git."]
# Geniş eğitim cümleleri (2027-01-02, O13 karnesi: yazı bölümü 0/30; model düzelteceği cümle yerine ezber cümle yazıyordu,
# eğitimde 12 cümle yüzlerce kez görülmüştü). Eğitimde cümlelerin çoğu bu kalıplardan kurulur; her kalıpta HATA'dan bir
# sözcük var, yuvalar kendi sözcüklerimiz. Sınav cümleleri (DUZ'un son dörtte biri) aynen kalır.
DUZ_KALIP = ["{zaman} herkes {yer} toplanacak.", "{ad} bu işte yalnız kalmasın, {yer} bekliyorum.", "Listede yanlış bir sayı var, {n} {esya} yeterli.",
             "{yer} her şey hazır, {zaman} başlıyoruz.", "{ad}, sana bir şey soracağım, {zaman} müsait misin?", "Şimdi çıkıyorum, {n} dakikaya {yer} olurum.",
             "{esya} için teşekkür ederim {ad}.", "Eğer {zaman} yağmur yağarsa {yer} buluşuruz.", "{yer} birkaç {esya} kaldı, {ad} alacak.",
             "Yeni program {zaman} başlıyor, {ad} haber verdi.", "{yer} hoş geldiniz, {ad} sizi bekliyor.", "{ad} için {yer} küçük bir sürpriz var.",
             "{ad} her sabah {n} dakika egzersiz yapıyor.", "{yer} {n} eski makine duruyor.", "Pazarda pek çok {esya} vardı, {n} tanesini aldım.",
             "{ad} {zaman} tıraş olmaya gidecek.", "Bu {esya} orijinal değil, {ad} fark etti.", "Eğer {ad} gelirse {yer} birkaç sandalye açalım.",
             "{zaman} herkes {esya} getirsin, yanlış olmasın.", "Şimdi {ad} aradı, her şey yolunda."]
DUZ_YER = ["meydanda", "okulun önünde", "kahvede", "pazar yerinde", "muhtarlıkta", "bahçede", "kütüphanede", "durakta", "camide", "sahilde", "fırının önünde", "kooperatifte"]
DUZ_ZAMAN = ["yarın sabah", "bu akşam", "cumartesi", "pazartesi", "öğleden sonra", "saat 10'da", "hafta sonu", "bayramda", "salı günü", "akşam yemeğinden sonra"]
DUZ_ESYA = ["kaşık", "kilo elma", "koli", "defter", "sandalye", "kavanoz", "fide", "bilet", "ekmek", "tabak", "şişe süt", "paket çay"]
DUZ_URET_PAY = 0.75


def _duz_cumle(g: random.Random, sinav: bool) -> str:
    if not sinav and g.random() < DUZ_URET_PAY:
        x = g.choice(DUZ_KALIP).format(zaman=g.choice(DUZ_ZAMAN), yer=g.choice(DUZ_YER), esya=g.choice(DUZ_ESYA), n=g.randint(2, 19),
                                       ad=g.choice(_bol(ADLAR, False)))
        return x[:1].upper() + x[1:]
    return g.choice(_bol(DUZ, sinav)).format(s=g.choice(["7", "8", "9"]), n=g.randint(3, 9), ad=g.choice(_bol(ADLAR, sinav)))


DUZELT_E = ["yazım hatası var mı, düzelt: {m}", "şunun imlasını düzeltir misin: {m}", "göndereceğim ama hata olmasın: {m}", "doğru yazılışıyla yaz: {m}", "bunu düzgün yaz: {m}"]
DUZELT_S = ["öğretmen kızmasın, yazımını toparla: {m}"]
YAPILACAK = ["markete uğra", "faturayı öde", "kuru temizlemeyi al", "toplantı notunu gönder", "çiçekleri sula", "annemi ara", "arabayı yıkat", "raporu bitir", "bilet al", "ilaçları yazdır", "çocuğun ödevine bak", "kargoyu ver", "yedek anahtar yaptır", "bavulu indir", "pil değiştir", "kitabı iade et"]
MADDE_E = ["şunu maddele: önce {a}, sonra {b}, bir de {c}", "aklımdakileri madde madde yaz: {a}, {b}, {c}", "{a}, arkasından {b}, vakit kalırsa {c}; bunu liste yapar mısın", "dağınık yazdım, listeye çevir: {a} sonra da {b} ayrıca {c}"]
MADDE_S = ["kafam karıştı, alt alta diz: {a}, {b}, en son {c}"]
# (dert, anladığını gösteren söz, küçük adım ya da soru, ikinci turda kullanıcı, ikinci cevap); puanlanamaz, sınava girmez
DERT = [("bugün iş yerinde herkesin içinde azarlandım", "Bu çok kırıcı, hele herkesin önünde olunca.", "Şu an seni en çok ne yakıyor, söylenen söz mü yoksa herkesin duyması mı?", "herkesin duyması", "Anlıyorum. Sakinleşince baş başa konuşup \"bunu yalnızken söylemeni isterdim\" demek hakkın."),
        ("geceleri uyuyamıyorum, kafam susmuyor", "Yorucu bir döngü; yattıkça düşünce çoğalıyor.", "Aklından geçenleri yatmadan önce bir kâğıda yazmayı denedin mi?", "denemedim hiç", "Bu akşam beş dakika dene; yazılan şeyi akılda tutmak gerekmiyor. Haftalarca sürerse bir doktora da danış."),
        ("en yakın arkadaşım beni aramıyor artık", "İçinde bir boşluk bırakmıştır, üzüldüm.", "Aranızda bir şey mi oldu, yoksa yavaş yavaş mı koptu?", "yavaş yavaş koptu", "Bazen iki taraf da ilk adımı bekliyor. \"Seni özledim\" diye kısa bir söz kapıyı açabilir."),
        ("sınavı kazanamadım, ailemin yüzüne bakamıyorum", "Çok çalışıp böyle bir sonuç almak ağır gelir.", "Onların ne diyeceğinden mi korkuyorsun, kendine mi kızgınsın?", "kendime kızgınım", "Kendine bir arkadaşına davrandığın gibi davran. Bir sınav emeğini silmez; dinlenince neyin eksik kaldığına bakarsın."),
        ("babamla yine kavga ettik", "Sevdiğin biriyle kavga insanın içinde kalıyor.", "Konu hep aynı mı, yoksa bu sefer başka bir şey miydi?", "hep aynı konu", "O zaman belki konudan önce nasıl konuştuğunuza bakmak gerek. Sakin bir anda \"seni dinlemek istiyorum\" diye başlayabilirsin."),
        ("kendimi çok yalnız hissediyorum bu şehirde", "Yeni bir yerde öyle hissetmek çok doğal.", "Haftada bir gidebileceğin, insan göreceğin bir yer var mı?", "yok galiba", "Bir kurs, kütüphane ya da yürüyüş grubu iyi başlangıç olur. Aynı yüzleri tekrar görmek yalnızlığı azaltıyor."),
        ("köpeğim öldü, evde sesini arıyorum", "Başın sağ olsun. O da ailenin bir parçasıydı.", "Bana biraz ondan bahsetmek ister misin?", "çok akıllıydı", "Ne güzel anıların var demek ki. Yas tutmak için acele etme; bir fotoğrafını görünür bir yere koymak bazılarına iyi geliyor."),
        ("işten çıkarıldım, ne yapacağımı bilmiyorum", "Bu büyük bir sarsıntı, şaşkın olman normal.", "Önce şu birkaç ayı konuşalım mı: elinde bir süre yetecek birikim var mı?", "iki ay yeter", "İki ay bir nefes demek. Bu hafta haklarını ve işsizlik başvurusunu öğren, haftaya öz geçmişine birlikte bakarız."),
        ("herkes evleniyor, ben geride kaldım gibi", "Başkalarının takvimine bakınca insan kendini eksik sanıyor.", "Bunu sen mi istiyorsun, yoksa çevre mi hissettiriyor?", "çevre daha çok", "O zaman bu senin eksiğin değil, onların sorusu. Kendi istediğin hayatı bir cümleyle yazmak iyi gelebilir."),
        ("çocuğum bana hiç bir şey anlatmıyor", "Merak ve endişe bir arada, zor.", "Birlikte yaptığınız, konuşmanın şart olmadığı bir iş var mı?", "arada yemek yapıyoruz", "Harika, en iyi konuşmalar öyle başlıyor. Soru sormadan kendi gününden küçük bir şey anlat, gerisi gelir."),
        ("borçlarım aklımdan çıkmıyor", "Sürekli hesap yapmak insanı yoruyor.", "Toplamını bir kâğıda yazdın mı, yoksa kafanda mı dolaşıyor?", "kafamda dolaşıyor", "Önce hepsini alt alta yaz; bilinen borç bilinmeyenden daha az korkutuyor. İstersen toplamı birlikte çıkarırız."),
        ("çok emek verdim ama kimse fark etmedi", "Görülmemek insanın hevesini kırıyor.", "Kimin fark etmesini isterdin en çok?", "müdürümün", "Ona yaptığını kısa ve somut anlatmak övünmek değildir. \"Şunu bitirdim, şu işe yaradı\" demen yeter."),
        ("annemle hiç anlaşamıyoruz", "İki tarafın da canını yakan bir şey bu.", "En son ne zaman kavgasız konuştunuz, hatırlıyor musun?", "geçen bayram", "Demek ki oluyormuş. O gün neyin farklı olduğunu düşün; aynı ortamı bir kez daha kurmak iyi bir başlangıç."),
        ("yeni doğum yaptım, sürekli ağlıyorum", "Çok yorucu bir dönem, bunu söylemen çok kıymetli.", "Yanında sana destek olan biri var mı?", "eşim var", "Ona aynen bana dediğin gibi söyle. İki haftadan uzun sürerse ya da kendini kötü hissedersen mutlaka doktoruna anlat; bu senin suçun değil."),
        ("arkadaşım sırrımı başkasına anlatmış", "Güvenin sarsılmıştır, kızmakta haklısın.", "Onunla konuştun mu, yoksa başkasından mı duydun?", "başkasından duydum", "Önce ondan dinlemek iyi olur. \"Bunu duydum, çok kırıldım, doğru mu\" diye sakin bir soru yeter."),
        ("kilo aldım, aynaya bakmak istemiyorum", "Kendine bakmak zor geldiğinde insan içine kapanıyor.", "Seni asıl üzen görüntü mü, yoksa birinin söylediği bir söz mü?", "bir söz", "O söz seni anlatmıyor. Bedenine iyi gelen küçük bir şey seç; amaç ceza değil, kendine iyi davranmak olsun."),
        ("emekli oldum, günler geçmek bilmiyor", "Yıllarca koşturduktan sonra boşluk ağır gelir.", "Çalışırken \"vaktim olsa yapardım\" dediğin bir şey var mıydı?", "bahçe işi", "Ne güzel, tam zamanı. Balkonda iki saksıyla başla; her sabah bakacağın bir şey günü düzene sokar."),
        ("bir hata yaptım, uykularım kaçıyor", "Hatayı dert etmen sorumlu biri olduğunu gösteriyor.", "Bu hata hâlâ düzeltilebilir mi?", "galiba evet", "O zaman yarın ilk iş ilgili kişiye açıkça söyle ve nasıl düzelteceğini de ekle. Söylemek, taşımaktan hafiftir."),
        ]
DERT_ONCE = ["", "", "ya ", "Orion ", "bir şey diyeceğim, ", "kimseye söyleyemedim, ", "of "]
DERT_SONRA = ["", "", ", canım çok sıkkın", ", içim daraldı", ", ne desem bilmiyorum"]


def _kucuk(x: str) -> str:
    """Hitaptan sonraki virgülün ardı küçük harfle sürer"""
    return x[:1].replace("I", "ı").replace("İ", "i").lower() + x[1:]


def _mesaj(g: random.Random, sinav: bool) -> dict:
    ad = g.choice([a for a in _bol(ADLAR, sinav)])
    durum, r, s, anahtar = g.choice(_bol(DURUM, sinav))
    kim, hitap, resmi = _kim(g, anahtar)
    kim, hitap = kim.format(ad=ek(ad, "e")), hitap.format(ad=ad)
    asil = r if resmi else s
    oz = f"{hitap}, {_kucuk(asil)}"
    kapanis = g.choice(KAPANIS_R if resmi else KAPANIS_S)
    if "teşekkür" in oz.lower() and "teşekkür" in kapanis:
        kapanis = "İyi günler dilerim."
    return {"kim": kim, "durum": durum, "oz": oz, "tam": f"{oz} {kapanis}", "uzun": f"{hitap}, {_kucuk(g.choice(SUS_R if resmi else SUS_S))} {asil} {kapanis}", "anahtar": anahtar}


def _yaz(g: random.Random, q: str) -> str:
    x = g.choice(["", "", "Orion, ", "ya ", "rica etsem ", "bir zahmet "]) + q
    return _buyuk(x) if g.random() < 0.5 else x


def mesaj(g: random.Random, sinav: bool = False) -> dict | None:
    m = _mesaj(g, sinav)
    q = _yaz(g, g.choice(MESAJ_S if sinav else MESAJ_E).format(kim=m["kim"], durum=m["durum"]))
    a = g.choice(["Şöyle yazabilirsin:\n\"{}\"", "\"{}\"", "Bence bu yeter:\n\"{}\""]).format(m["tam"])
    return _satir("yazi-mesaj", [[q, a]], {"biri": m["anahtar"].split("|")})


def kisalt(g: random.Random, sinav: bool = False) -> dict | None:
    m = _mesaj(g, sinav)
    a = f"\"{m['oz']}\""
    if g.random() < 0.55:  # az önce yazılan metne dönüş: "bunu" önceki cevaptır
        ilk = _yaz(g, g.choice(MESAJ_S if sinav else MESAJ_E).format(kim=m["kim"], durum=m["durum"]))
        return _satir("yazi-kisalt", [[ilk, f"Şöyle yazabilirsin:\n\"{m['uzun']}\""], [_yaz(g, g.choice(KISALT_S if sinav else KISALT_E)), a]], {"biri": m["anahtar"].split("|")})
    return _satir("yazi-kisalt", [[_yaz(g, g.choice(KISALT_MS if sinav else KISALT_M).format(m=m["uzun"])), a]], {"biri": m["anahtar"].split("|")})


def kibar(g: random.Random, sinav: bool = False) -> dict | None:
    sert, yumusak, anahtar = g.choice(_bol(KIBAR, sinav))
    a = g.choice(["\"{}\"", "Şöyle söyleyebilirsin: \"{}\"", "Aynı şeyi kırmadan: \"{}\""]).format(yumusak)
    return _satir("yazi-kibar", [[_yaz(g, g.choice(KIBAR_S if sinav else KIBAR_E).format(m=sert)), a]], {"biri": anahtar.split("|")})


def duzelt(g: random.Random, sinav: bool = False) -> dict | None:
    n = 1 if sinav or g.random() < 0.6 else 2
    dogru = " ".join(_duz_cumle(g, sinav) for _ in range(n))
    dogru = dogru.replace("9'de", "9'da")
    bozuk, liste = dogru, []
    for d_, y in HATA.items():
        pat = re.compile(rf"\b{d_}", re.I)
        m = pat.search(bozuk)
        if m:
            yy = y[:1].upper() + y[1:] if m.group(0)[:1].isupper() else y
            bozuk = pat.sub(yy, bozuk, count=1)
            liste.append((d_, y))
    if not liste:
        return None
    if g.random() < 0.4:
        bozuk = bozuk.replace(".", "").replace("?", "")
    a = f"\"{dogru}\"" + (f"\nDüzelttiğim: {', '.join(f'{y} → {d_}' for d_, y in liste)}." if g.random() < 0.6 else "")
    return _satir("yazi-duzelt", [[_yaz(g, g.choice(DUZELT_S if sinav else DUZELT_E).format(m=bozuk)), a]], {"isaret": [d_ for d_, _ in liste]})


def madde(g: random.Random, sinav: bool = False) -> dict | None:
    x = g.sample(_bol(YAPILACAK, sinav), 3)
    q = g.choice(MADDE_S if sinav else MADDE_E).format(a=x[0], b=x[1], c=x[2])
    return _satir("yazi-madde", [[_yaz(g, q), "\n".join(f"{i}. {_buyuk(v)}" for i, v in enumerate(x, 1))]], {"isaret": [v.split(" ", 1)[1] for v in x]})


def dert(g: random.Random, sinav: bool = False) -> dict | None:
    d, anladim, adim, sonra, cevap = g.choice(DERT)
    q = g.choice(DERT_ONCE) + d + g.choice(DERT_SONRA)
    turns = [[_buyuk(q) if g.random() < 0.4 else q, f"{anladim} {adim}"]]
    if g.random() < 0.6:
        turns.append([sonra, cevap])
    return _satir("yazi-dert", turns)


URETEN = {"yazi-mesaj": mesaj, "yazi-kisalt": kisalt, "yazi-kibar": kibar, "yazi-duzelt": duzelt, "yazi-madde": madde, "yazi-dert": dert}
CARPAN = {"yazi-mesaj": 2, "yazi-kisalt": 2, "yazi-duzelt": 2, "yazi-madde": 1, "yazi-kibar": 0.5, "yazi-dert": 0.6}


def yazi_rows(d: dict, n: int = N_TUR) -> list[dict]:
    g = random.Random(f"{d['seed']}-yazi")
    return [r for kind in URETEN for r in (URETEN[kind](g) for _ in range(int(n * CARPAN[kind]))) if r]


def yazi_sinavi(n: int = 30, seed: int = 7) -> list[dict]:
    """Yalnız sınavda geçen durum ve isteklerle; dertleşme puanlanamaz, sınava girmez"""
    g = random.Random(f"yazi-sinavi-{seed}")
    turler, out, seen, i = [k for k in URETEN if k != "yazi-dert"], [], set(), 0
    while len(out) < n and i < n * 50:
        kind = turler[i % len(turler)]
        i += 1
        r = URETEN[kind](g, True)
        if not r or r["turns"][-1][0] in seen:
            continue
        seen.add(r["turns"][-1][0])  # karne soru metniyle eşlenir; aynı soru iki kez sorulmaz
        q, a = r["turns"][-1]
        out.append({"alan": "yazi", "tur": kind, "bilgi": None, "gecmis": r["turns"][:-1], "soru": q, "altin": a, "beklenen": r.get("isaret", []), "biri": r.get("biri", []),
                    "yasak": ["İş:"], "ajan": "lexi", "bakis": "capa", "yazi": True})
    return out
