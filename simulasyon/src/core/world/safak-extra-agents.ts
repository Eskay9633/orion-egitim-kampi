/**
 * P25 (2026-12-01): ŞAFAK'ın yeni mahalleleri ve 100+ yeni kasabalı.
 *
 * Sahibin isteği: "farklı mahalleler ve bize uygun 100'den fazla agent". "Bize uygun": Orion'un 14 ajanının
 * alanları (takım lideri, araştırmacı, kişisel asistan, mesaj asistanı, tasarım, mimar, mühendis, veri analisti,
 * SEO, reklam, kripto analisti, kodcu, test ve inceleme denetçisi) kasabada meslek olarak yaşar; böylece
 * simülasyondan üretilen veriler Orion'un gerçek işlerine benzer.
 *
 * Kişiler elle tek tek yazılmaz; BELİRLENİMCİ üretici: aynı kod her zaman aynı 103 kişiyi verir (Math.random yok).
 * Her meslek: yer, özellik havuzu, açık/gizli hedef ve geçmiş kalıpları. Adlar Türkçe ad + soyad listesinden,
 * tekrar etmeden.
 */
import { createDistrict, District } from '../domain/district.js';
import { makeDistrictId, makeLocationId, TownId } from '../domain/types.js';
import { RawAgentData } from './world-helpers.js';

export function extraDistricts(townId: TownId): District[] {
  return [
    createDistrict({
      districtId: makeDistrictId('safak-teknopark'), townId, name: 'Teknopark Mah.', characterType: 'science',
      locationIds: ['yazilim_evi', 'kod_kulubu', 'tasarim_studyo'].map(makeLocationId),
      prosperityIndex: 0.7, unrestIndex: 0.14, dominantOrgId: null,
    }),
    createDistrict({
      districtId: makeDistrictId('safak-medya'), townId, name: 'Medya Mah.', characterType: 'trade',
      locationIds: ['reklam_ajansi', 'yayinevi', 'ceviri_burosu'].map(makeLocationId),
      prosperityIndex: 0.64, unrestIndex: 0.2, dominantOrgId: null,
    }),
    createDistrict({
      districtId: makeDistrictId('safak-hizmet'), townId, name: 'Hizmet Mah.', characterType: 'civic',
      locationIds: ['saglik_ocagi', 'eczane', 'finans_burosu', 'hukuk_burosu', 'oyun_sf'].map(makeLocationId), // oyun_sf: P29 Oyun Kulübü
      prosperityIndex: 0.6, unrestIndex: 0.18, dominantOrgId: null,
    }),
    // P28 (2026-12-01): kasaba borsası (EK BOT için mum, emir defteri, emir türleri dersi)
    createDistrict({
      districtId: makeDistrictId('safak-borsa'), townId, name: 'Borsa Mah.', characterType: 'trade',
      locationIds: ['borsa_sf'].map(makeLocationId),
      prosperityIndex: 0.62, unrestIndex: 0.22, dominantOrgId: null,
    }),
    // Kasaba 2.0 (2026-12-03): savana, orman, doğa gezisi, turistik yerler; Kasaba TV ve postane
    createDistrict({
      districtId: makeDistrictId('safak-doga'), townId, name: 'Doğa ve Turizm Böl.', characterType: 'trade',
      locationIds: ['turizm', 'savana_kapi', 'orman_evi', 'doga_kamp', 'kale_muze'].map(makeLocationId),
      prosperityIndex: 0.58, unrestIndex: 0.16, dominantOrgId: null,
    }),
    createDistrict({
      districtId: makeDistrictId('safak-yayin'), townId, name: 'Yayın ve Posta Mah.', characterType: 'civic',
      locationIds: ['tv', 'posta'].map(makeLocationId),
      prosperityIndex: 0.6, unrestIndex: 0.15, dominantOrgId: null,
    }),
  ];
}

interface Job {
  readonly job: string;
  readonly loc: string;
  readonly n: number;
  readonly traits: readonly (readonly string[])[];
  readonly goals: readonly string[];
  readonly secrets: readonly string[];
  readonly story: readonly string[];
  readonly age: readonly [number, number];
}

// n: bu meslekten kaç kişi. Toplam 119 (P28: +16 Borsa Mah.).
const JOBS: readonly Job[] = [
  { job: 'Yazılımcı', loc: 'yazilim_evi', n: 10, age: [22, 45], traits: [['analitik', 'titiz'], ['yaratıcı', 'bağımsız'], ['sistematik', 'meraklı'], ['pragmatik', 'kararlı']],
    goals: ['Kasabanın randevu uygulamasını yazmak', 'Eski sunucuları yenilemek', 'Açık kaynak bir proje başlatmak', 'Kod kulübüne ders vermek'],
    secrets: ['Kendi şirketini kurmak', 'Büyük şehre taşınmak', 'Rakibinin kodundaki hatayı herkese göstermek'],
    story: ['Gece geç saatlere kadar kod yazan, sessiz bir geliştirici.', 'Üniversiteden sonra kasabaya dönüp yazılım evine katıldı.', 'Hatalı kodu görünce rahat edemeyen titiz bir yazılımcı.'] },
  { job: 'Test Uzmanı', loc: 'yazilim_evi', n: 5, age: [24, 50], traits: [['titiz', 'temkinli'], ['sistematik', 'güvenilir']],
    goals: ['Her sürümden önce hataları yakalamak', 'Otomatik test düzeni kurmak'],
    secrets: ['Yazılımcıların aceleciliğini yönetime şikâyet etmek', 'Test ekibinin başına geçmek'],
    story: ['Kimsenin bakmadığı köşelerde hata arayan biri.', 'Bir hatanın büyük kayba yol açtığını görmüş, o günden beri titiz.'] },
  { job: 'Kod İnceleyici', loc: 'yazilim_evi', n: 4, age: [28, 55], traits: [['analitik', 'sert'], ['güvenilir', 'metodolojik']],
    goals: ['Kodun okunabilir kalmasını sağlamak', 'Genç yazılımcılara geri bildirim vermek'],
    secrets: ['Kendi yazdığı kuralların her yerde uygulanmasını istemek', 'Eski bir hatasını gizlemek'],
    story: ['Her satırı iki kez okuyan, sözü dinlenen bir inceleyici.', 'Yıllarca büyük bir firmada çalıştı, kasabaya sakinlik için geldi.'] },
  { job: 'Sistem Mimarı', loc: 'yazilim_evi', n: 3, age: [35, 58], traits: [['stratejik', 'analitik'], ['sistematik', 'bağımsız']],
    goals: ['Kasabanın bilgi sistemlerini tek çatıda toplamak', 'Uzun vadeli teknik plan yazmak'],
    secrets: ['Teknopark yönetimine aday olmak', 'Eski sistemi bilerek yavaşlatan kişiyi bulmak'],
    story: ['Büyük resmi gören, ayrıntıyı ekibe bırakan bir mimar.', 'Kasabanın ilk ağını kuranlardan.'] },
  { job: 'Veri Analisti', loc: 'yazilim_evi', n: 5, age: [23, 48], traits: [['analitik', 'meraklı'], ['titiz', 'pragmatik']],
    goals: ['Pazar fiyatlarının raporunu çıkarmak', 'Mahalle harcamalarını grafiğe dökmek'],
    secrets: ['Rakamlarda gördüğü bir usulsüzlüğü kanıtlamak', 'Kendi danışmanlık bürosunu açmak'],
    story: ['Sayılardan hikâye çıkaran bir analist.', 'Pazardaki fiyat oynamalarını ilk fark eden kişi.'] },
  { job: 'Arayüz Tasarımcısı', loc: 'tasarim_studyo', n: 5, age: [22, 44], traits: [['yaratıcı', 'empatik'], ['yenilikçi', 'sıcak']],
    goals: ['Kasaba uygulamasının ekranlarını sadeleştirmek', 'Yaşlılar için okunaklı bir tasarım yapmak'],
    secrets: ['Kendi tasarım ajansını kurmak', 'Bir tasarım ödülü kazanmak'],
    story: ['Renk ve boşlukla düşünen bir tasarımcı.', 'Kullanıcıyı dinlemeden tek çizgi çizmeyen biri.'] },
  { job: 'Ürün Yöneticisi', loc: 'tasarim_studyo', n: 3, age: [28, 50], traits: [['karizmatik', 'stratejik'], ['kararlı', 'sempatik']],
    goals: ['Ekiplerin aynı hedefe yürümesini sağlamak', 'Kasabalıların isteklerini toplamak'],
    secrets: ['Teknopark müdürü olmak', 'Bir projeyi kendi adına sunmak'],
    story: ['Herkesle konuşup kimseyi kırmadan karar aldıran biri.', 'İşe alım ve planlamadan sorumlu.'] },
  { job: 'Kodlama Öğretmeni', loc: 'kod_kulubu', n: 2, age: [30, 52], traits: [['empatik', 'metodolojik'], ['sabırlı', 'meraklı']],
    goals: ['Çocuklara ilk programlarını yazdırmak', 'Kod kulübünü büyütmek'],
    secrets: ['Okul müfredatına kodlamayı sokmak', 'Bir eğitim kitabı yazmak'],
    story: ['Hatayı cezalandırmayan, açıklayan bir öğretmen.', 'Kod kulübünü kendi parasıyla kuran öğretmen.'] },
  { job: 'Reklamcı', loc: 'reklam_ajansi', n: 5, age: [24, 50], traits: [['karizmatik', 'yaratıcı'], ['fırsatçı', 'sempatik']],
    goals: ['Pazar esnafına kampanya hazırlamak', 'Kasaba festivalinin tanıtımını yapmak'],
    secrets: ['Rakip ajansın müşterilerini kapmak', 'Abartılı reklamlarla çabuk kazanmak'],
    story: ['Tek cümleyle akılda kalan sloganlar yazan biri.', 'Ajansın en çok müşteri getiren çalışanı.'] },
  { job: 'SEO Uzmanı', loc: 'reklam_ajansi', n: 4, age: [23, 45], traits: [['analitik', 'meraklı'], ['pragmatik', 'titiz']],
    goals: ['Kasaba esnafının sitelerini aramada üste çıkarmak', 'Anahtar kelime raporu hazırlamak'],
    secrets: ['Kendi sitesini büyütüp ajanstan ayrılmak', 'Rakip sitenin açığını bulmak'],
    story: ['Arama motorlarını bir bulmaca gibi çözen biri.', 'Esnafa internetin dilini anlatan uzman.'] },
  { job: 'Metin Yazarı', loc: 'reklam_ajansi', n: 4, age: [22, 48], traits: [['yaratıcı', 'empatik'], ['meraklı', 'bağımsız']],
    goals: ['Kısa ve doğru reklam metinleri yazmak', 'Kasaba için bir hikâye kitabı derlemek'],
    secrets: ['Roman yazıp yayımlatmak', 'Ajanstaki adaletsizliği yazmak'],
    story: ['Her kelimeyi tartarak yazan biri.', 'Kütüphanenin en düzenli ziyaretçilerinden.'] },
  { job: 'Gazeteci', loc: 'yayinevi', n: 5, age: [25, 60], traits: [['meraklı', 'cesur'], ['analitik', 'bağımsız']],
    goals: ['Kasabada olan biteni doğru haberlemek', 'Adliye kararlarını halka açıklamak'],
    secrets: ['Büyük bir yolsuzluğu ortaya çıkarmak', 'Gizli örgütlerin izini sürmek'],
    story: ['Kaynağını hiçbir zaman ele vermeyen bir muhabir.', 'Her haberi iki kaynaktan doğrulamadan yazmaz.'] },
  { job: 'Çevirmen', loc: 'ceviri_burosu', n: 4, age: [24, 62], traits: [['titiz', 'empatik'], ['meraklı', 'sistematik']],
    goals: ['Liman tüccarlarına çeviri desteği vermek', 'Kütüphaneye yeni çeviriler kazandırmak'],
    secrets: ['Kendi şiirlerini yayımlatmak', 'Yurt dışına taşınmak'],
    story: ['Dört dil bilen, sözlüklerle dolu bir masada çalışan biri.', 'Limandaki yabancı tüccarların güvendiği çevirmen.'] },
  { job: 'Araştırmacı', loc: 'yayinevi', n: 5, age: [26, 60], traits: [['meraklı', 'analitik'], ['titiz', 'bağımsız']],
    goals: ['Kasabanın tarihini belgelerle yazmak', 'Kaynakları doğrulanmış bir arşiv kurmak'],
    secrets: ['Kayıp bir el yazmasını bulmak', 'Akademiye geri dönmek'],
    story: ['Bir bilginin kaynağını bulmadan rahat etmeyen biri.', 'Kütüphanenin arşivini en iyi bilen kişi.'] },
  { job: 'Kişisel Asistan', loc: 'finans_burosu', n: 5, age: [21, 45], traits: [['sistematik', 'sıcak'], ['güvenilir', 'empatik']],
    goals: ['Büro müdürünün takvimini düzenlemek', 'Hiçbir randevunun kaçmamasını sağlamak'],
    secrets: ['Kendi işini kurmak', 'Müdürün gizli görüşmelerini öğrenmek'],
    story: ['Herkesin randevusunu ezbere bilen biri.', 'Notları ve hatırlatıcılarıyla büroyu ayakta tutan kişi.'] },
  { job: 'Muhasebeci', loc: 'finans_burosu', n: 4, age: [28, 60], traits: [['titiz', 'güvenilir'], ['sistematik', 'temkinli']],
    goals: ['Esnafın vergi işlerini düzene sokmak', 'Mahalle bütçesini şeffaf tutmak'],
    secrets: ['Bir müşterinin hesabındaki tutarsızlığı araştırmak', 'Erken emekli olmak'],
    story: ['Kuruşu kuruşuna hesap tutan biri.', 'Kasabanın yarısının defterini tutan muhasebeci.'] },
  { job: 'Finans Analisti', loc: 'finans_burosu', n: 4, age: [25, 50], traits: [['analitik', 'stratejik'], ['hesaplı', 'kararlı']],
    goals: ['Liman ticaretinin riskini ölçmek', 'Kasabalılara birikim danışmanlığı vermek'],
    secrets: ['Kendi yatırımlarıyla zengin olmak', 'Bir rakibin batmasını beklemek'],
    story: ['Piyasa grafikleri arasında yaşayan biri.', 'Riskini ölçmediği hiçbir işe girmez.'] },
  { job: 'Avukat', loc: 'hukuk_burosu', n: 4, age: [30, 62], traits: [['analitik', 'karizmatik'], ['kararlı', 'stratejik']],
    goals: ['Adliyede kasabalıları savunmak', 'Kasaba yasalarının açık yazılmasını sağlamak'],
    secrets: ['Hâkimlik makamına geçmek', 'Eski bir davayı yeniden açtırmak'],
    story: ['Yasa metnini kelime kelime bilen bir avukat.', 'Kaybettiği tek davayı hiç unutmayan biri.'] },
  { job: 'Doktor', loc: 'saglik_ocagi', n: 4, age: [30, 62], traits: [['empatik', 'titiz'], ['güvenilir', 'kararlı']],
    goals: ['Sağlık ocağının bekleme süresini kısaltmak', 'Kasabada aşı kampanyası düzenlemek'],
    secrets: ['Kasabaya bir hastane kazandırmak', 'Büyük şehirdeki teklifi kabul etmek'],
    story: ['Gece yarısı da kapısı çalınan bir doktor.', 'Kasabanın her ailesini tanıyan hekim.'] },
  { job: 'Eczacı', loc: 'eczane', n: 3, age: [27, 60], traits: [['titiz', 'sıcak'], ['güvenilir', 'temkinli']],
    goals: ['İlaç stoklarını hiç bitirmemek', 'Yaşlılara ilaç saatlerini hatırlatmak'],
    secrets: ['İkinci bir eczane açmak', 'Tedarikçideki aksaklığı ortaya çıkarmak'],
    story: ['Her müşterisine ilacını nasıl kullanacağını iki kez anlatan biri.', 'Kasabanın tek nöbetçi eczanesini işleten kişi.'] },
  { job: 'Fen Öğretmeni', loc: 'okul_sf', n: 2, age: [29, 55], traits: [['meraklı', 'metodolojik'], ['analitik', 'sıcak']],
    goals: ['Okula bir deney laboratuvarı kurmak', 'Öğrencilere bilimsel düşünmeyi öğretmek'],
    secrets: ['Bilim fuarında kasabayı birinci yapmak', 'Araştırma merkezine geçmek'],
    story: ['Her dersi bir deneyle açan öğretmen.', 'Soru soran öğrenciyi ödüllendiren biri.'] },
  { job: 'Öğrenci', loc: 'okul_sf', n: 13, age: [10, 15], traits: [['meraklı', 'titiz'], ['cesur', 'fırsatçı'], ['sistematik', 'sadık'], ['yaratıcı', 'bağımsız'], ['hesaplı', 'sempatik'], ['temkinli', 'güvenilir'], ['endişeli', 'empatik'], ['gizlici', 'pragmatik']],
    goals: ['Notlarını yükseltmek', 'Kod kulübüne katılmak', 'Okuma kulübünde söz almak', 'Bilim fuarına proje yapmak'],
    secrets: ['Ödevleri kestirmeden geçmek', 'Sınıf başkanı olmak', 'Gizlice bir oyun yazmak'],
    story: ['Okula yeni başlayan, çekingen bir öğrenci.', 'Sınıfın en çok soru soran öğrencisi.', 'Dersten çok teneffüsü seven bir öğrenci.'] },
  // P28: Borsa Mah. — sona eklendi ki önceki 103 kişinin kimliği ve adı değişmesin
  { job: 'Borsa Eğitmeni', loc: 'borsa_sf', n: 2, age: [34, 60], traits: [['metodolojik', 'temkinli'], ['analitik', 'disiplinli']],
    goals: ['Kasabalılara grafik okumayı öğretmek', 'Kimsenin kaldıraçla batmamasını sağlamak'],
    secrets: ['Kendi sinyal kanalını açmak', 'Eski bir büyük zararını unutturmak'],
    story: ['Yıllarca vadeli işlemde çalışmış, şimdi yalnız spot ve eğitim yapıyor.', 'Bankadan ayrılıp kasabanın borsasını kuranlardan.'] },
  { job: 'Kripto Analisti', loc: 'borsa_sf', n: 5, age: [23, 48], traits: [['analitik', 'meraklı'], ['hesaplı', 'temkinli'], ['fırsatçı', 'kararlı']],
    goals: ['Her gün piyasa özetini yazmak', 'Sinyallerinin kaçının tuttuğunu ölçmek', 'Emir defterini okumada ustalaşmak'],
    secrets: ['Büyük bir balinanın kim olduğunu bulmak', 'Kendi pozisyonunu analizine katmak', 'Rakip analisti gözden düşürmek'],
    story: ['Gece mum izleyen, sabah rapor yazan bir analist.', 'Veri analizinden borsaya geçmiş biri.', 'Bir kez sahte duvara kanmış, o günden beri temkinli.'] },
  { job: 'Piyasa Yapıcı', loc: 'borsa_sf', n: 3, age: [28, 55], traits: [['sistematik', 'ihtiyatlı'], ['hesaplı', 'pragmatik']],
    goals: ['Makası dar tutmak', 'Defterin iki tarafında da emir bulundurmak'],
    secrets: ['Büyük emirleri önceden görüp öne geçmek', 'Duvar gösterip çekmek'],
    story: ['Borsada her iki tarafa da emir koyan sakin bir tüccar.', 'Eskiden döviz bürosu işletmiş.'] },
  { job: 'Yatırımcı', loc: 'borsa_sf', n: 6, age: [21, 66], traits: [['fırsatçı', 'cesur'], ['temkinli', 'disiplinli'], ['endişeli', 'meraklı']],
    goals: ['Birikimini korumak', 'Grafik okumayı öğrenmek', 'Zararı-durdur kullanmayı alışkanlık edinmek'],
    secrets: ['Kaybını ailesinden saklamak', 'Bir söylentiyle hızlı zengin olmak', 'Eğitmenin portföyünü kopyalamak'],
    story: ['Emekli maaşının bir kısmıyla borsaya başlamış.', 'İlk alımını tepe noktasında yapmış genç biri.', 'Pazardaki dükkânından artanı borsaya yatıran esnaf.'] },
  // Kasaba 2.0 (2026-12-03, sahibin isteği "nüfus artmalı, yeni bölgeler"): sona eklendi, önceki kişiler değişmez. +69 kişi
  { job: 'Turist Rehberi', loc: 'turizm', n: 6, age: [24, 58], traits: [['sıcak', 'meraklı'], ['karizmatik', 'sabırlı'], ['titiz', 'empatik']],
    goals: ['Turistlere kasabayı doğru anlatmak', 'Rehberlik kitapçığını iki dilde yazmak', 'Yeni bir doğa rotası açmak'],
    secrets: ['Kendi tur şirketini kurmak', 'Rakip rehberin müşterilerini kapmak'],
    story: ['İki dil bilen, her turistin adını aklında tutan rehber.', 'Eskiden çevirmenlik yapmış, şimdi turları yönetiyor.'] },
  { job: 'Safari Bekçisi', loc: 'savana_kapi', n: 5, age: [25, 60], traits: [['cesur', 'disiplinli'], ['temkinli', 'güvenilir']],
    goals: ['Hayvanlarla turistler arasındaki mesafeyi korumak', 'Kaçak avcıları durdurmak'],
    secrets: ['Koruma alanının müdürü olmak', 'Bir kaçak av çetesini tek başına yakalamak'],
    story: ['Gün doğmadan savanayı dolaşan bir bekçi.', 'Aslan sürüsünü yıllardır izleyen koruyucu.'] },
  { job: 'Orman Bekçisi', loc: 'orman_evi', n: 4, age: [28, 62], traits: [['titiz', 'sakin'], ['güvenilir', 'disiplinli']],
    goals: ['Av sezonu kurallarını uygulatmak', 'Yangın riskini sıfıra indirmek'],
    secrets: ['Ormanda kayıp bir köyün izini bulmak', 'Avcı derneğinin başkanını görevden aldırmak'],
    story: ['Ormandaki her patikayı adıyla bilen bekçi.', 'Bir orman yangınını erken fark edip söndürmüş.'] },
  { job: 'Avcı', loc: 'orman_evi', n: 6, age: [22, 66], traits: [['sabırlı', 'pragmatik'], ['cesur', 'fırsatçı'], ['disiplinli', 'temkinli']],
    goals: ['Yalnız sezonunda ve izinli türde avlanmak', 'Avcı derneğinde söz sahibi olmak', 'Gençlere doğa bilgisi öğretmek'],
    secrets: ['Koruma altındaki geyiği avlamak', 'Sezon dışında gizlice avlanmak', 'Derneğin kasasını ele geçirmek'],
    story: ['Babasından av ve doğa bilgisini öğrenmiş biri.', 'İzin belgesi olmadan tüfeğe dokunmayan eski avcı.'] },
  { job: 'Kamp Görevlisi', loc: 'doga_kamp', n: 4, age: [20, 50], traits: [['sıcak', 'pratik'], ['titiz', 'enerjik']],
    goals: ['Kamp alanını temiz tutmak', 'Ateş yasağını ziyaretçilere anlatmak'],
    secrets: ['Göl kıyısına kendi pansiyonunu açmak', 'Kurallara uymayan kampçıyı ifşa etmek'],
    story: ['Her çadırın yerini kendi gösteren görevli.', 'Doğa yürüyüşlerine gönüllü önderlik eden genç.'] },
  { job: 'Müze Görevlisi', loc: 'kale_muze', n: 4, age: [26, 64], traits: [['titiz', 'meraklı'], ['sakin', 'güvenilir']],
    goals: ['Bilet ve indirim kurallarını doğru uygulamak', 'Kale tarihini panolarla anlatmak'],
    secrets: ['Müze müdürü olmak', 'Depodaki kayıp eseri bulmak'],
    story: ['Kalenin her taşını tanıyan görevli.', 'Ziyaretçiye bileti kuruşu kuruşuna hesaplayan biri.'] },
  { job: 'Otelci', loc: 'kale_muze', n: 5, age: [30, 64], traits: [['sıcak', 'hesaplı'], ['karizmatik', 'pragmatik']],
    goals: ['Turist sezonunda odaları doldurmak', 'Yabancı misafirlere iyi hizmet vermek'],
    secrets: ['Rakip oteli satın almak', 'Vergi kaydını küçük göstermek'],
    story: ['Kıyıdaki küçük otelini ailesiyle işleten biri.', 'Her misafirine kasabanın haritasını çizen otelci.'] },
  { job: 'Postacı', loc: 'posta', n: 5, age: [21, 60], traits: [['güvenilir', 'disiplinli'], ['sıcak', 'enerjik']],
    goals: ['Her siparişi zamanında teslim etmek', 'Adres kayıtlarını düzene sokmak'],
    secrets: ['Postane müdürü olmak', 'Kaybolan bir paketin peşine düşmek'],
    story: ['Kasabanın her kapısını tanıyan postacı.', 'Yağmurda da çantasını bırakmayan biri.'] },
  { job: 'Kargo Görevlisi', loc: 'posta', n: 4, age: [20, 50], traits: [['pratik', 'hızlı'], ['titiz', 'temkinli']],
    goals: ['Gecikmeleri nedeniyle birlikte bildirmek', 'Yanlış ürün iadesini hızlandırmak'],
    secrets: ['Kendi kargo firmasını kurmak', 'Depodaki usulsüzlüğü ortaya çıkarmak'],
    story: ['Sipariş numaralarını ezbere bilen görevli.', 'Her paketi iki kez kontrol eden biri.'] },
  { job: 'Dükkân Sahibi', loc: 'posta', n: 6, age: [28, 66], traits: [['hesaplı', 'sıcak'], ['fırsatçı', 'pragmatik'], ['güvenilir', 'titiz']],
    goals: ['İnternetten gelen siparişleri artırmak', 'Müşteri şikâyetlerini hızlı çözmek', 'Kasaba TV\'de reklam vermek'],
    secrets: ['Rakip dükkânı kapatmak', 'Fiyatları sessizce yükseltmek'],
    story: ['Babasından kalan bakkalı işleten biri.', 'Siparişleri kendi eliyle paketleyen esnaf.'] },
  { job: 'Spiker', loc: 'tv', n: 3, age: [26, 58], traits: [['karizmatik', 'titiz'], ['sakin', 'güvenilir']],
    goals: ['Bülteni doğru ve kısa sunmak', 'Hatalı haberi ertesi gün açıkça düzeltmek'],
    secrets: ['Ana haber spikeri olmak', 'Kendi programını açmak'],
    story: ['Sesini duyan herkesin tanıdığı spiker.', 'Bir yanlış haberi canlı yayında düzeltmekten çekinmeyen biri.'] },
  { job: 'Muhabir', loc: 'tv', n: 4, age: [22, 50], traits: [['meraklı', 'cesur'], ['analitik', 'enerjik']],
    goals: ['Her haberi iki kaynaktan doğrulamak', 'Günün kelimesi köşesini hazırlamak'],
    secrets: ['Büyük bir haber atlatmak', 'Gazeteye geçmek'],
    story: ['Kamerası omzunda kasabayı dolaşan muhabir.', 'Sözlükle uyuyan, kelime meraklısı bir genç.'] },
  { job: 'Yarışma Sunucusu', loc: 'tv', n: 2, age: [30, 60], traits: [['karizmatik', 'esprili'], ['sakin', 'adil']],
    goals: ['Adil ve eğlenceli bir bilgi yarışması sunmak', 'Pas demenin ayıp olmadığını anlatmak'],
    secrets: ['Yarışmayı büyük şehre satmak', 'Kendi soru kitabını yayımlatmak'],
    story: ['Her soruyu kartından okuyan, asla ipucu vermeyen sunucu.', 'Eski bir öğretmen; yarışmayı ders gibi sunar.'] },
  { job: 'Kameraman', loc: 'tv', n: 3, age: [22, 55], traits: [['titiz', 'sakin'], ['yaratıcı', 'pratik']],
    goals: ['Yayını aksatmadan çekmek', 'Doğa belgeseli çekmek'],
    secrets: ['Kendi belgesel şirketini kurmak', 'Savanada nadir bir hayvanı ilk görüntüleyen olmak'],
    story: ['Savanada aslan çekmek için günlerce bekleyen biri.', 'Kasaba TV\'nin ilk yayınını çeken kameraman.'] },
  { job: 'Öğrenci', loc: 'okul_sf', n: 8, age: [10, 15], traits: [['meraklı', 'titiz'], ['cesur', 'fırsatçı'], ['sistematik', 'sadık'], ['yaratıcı', 'bağımsız']],
    goals: ['Bilgi yarışmasına katılmak', 'İngilizce kelime öğrenmek', 'Doğa kulübüne girmek'],
    secrets: ['Yarışma sorularını önceden görmek', 'Sınıf başkanı olmak'],
    story: ['Yarışmayı her cuma kaçırmadan izleyen öğrenci.', 'Günün kelimesini defterine yazan öğrenci.'] },
];

export const FIRST = ['Ahmet', 'Ayla', 'Berk', 'Beril', 'Cem', 'Cansu', 'Doruk', 'Dilan', 'Eren', 'Esra', 'Furkan', 'Feyza', 'Gökhan', 'Gülsüm',
  'Hakan', 'Hande', 'İlker', 'İpek', 'Kerem', 'Kübra', 'Levent', 'Lale', 'Mustafa', 'Merve', 'Necati', 'Nihan', 'Onur', 'Özge',
  'Polat', 'Pınar', 'Rıza', 'Rana', 'Serkan', 'Sibel', 'Taner', 'Tülay', 'Uğur', 'Ülkü', 'Volkan', 'Vildan', 'Yiğit', 'Yasemin',
  'Zafer', 'Zübeyde', 'Alper', 'Aslı', 'Batuhan', 'Bengü', 'Cihan', 'Ceyda', 'Deniz', 'Duygu', 'Emir', 'Eda', 'Fatih', 'Filiz'];
export const LAST = ['Akın', 'Balcı', 'Coşkun', 'Doğru', 'Ekinci', 'Fidan', 'Gündüz', 'Hekimoğlu', 'Işıklı', 'Karaca', 'Lale', 'Metin',
  'Nalbant', 'Oral', 'Parlak', 'Sarıkaya', 'Tunç', 'Uçar', 'Varol', 'Yalın', 'Zengin', 'Altun', 'Bilgin', 'Cömert', 'Duman',
  'Erol', 'Gezer', 'Karakaş', 'Okur', 'Saygın'];

/** Belirlenimci: aynı kod → aynı 103 kişi (s100…s202). Ad-soyad çiftleri tekrar etmez. */
export function extraAgents(): RawAgentData[] {
  let seed = 20261201;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const used = new Set<string>();
  const out: RawAgentData[] = [];
  let id = 100;
  for (const j of JOBS) {
    for (let i = 0; i < j.n; i++) {
      let name = '';
      do { name = `${FIRST[Math.floor(rnd() * FIRST.length)]} ${LAST[Math.floor(rnd() * LAST.length)]}`; } while (used.has(name));
      used.add(name);
      const age = j.age[0] + Math.floor(rnd() * (j.age[1] - j.age[0] + 1));
      out.push({
        agentId: `s${id++}`,
        name,
        occupation: j.job,
        location: j.loc,
        traits: [...j.traits[i % j.traits.length]!],
        publicGoalDesc: j.goals[i % j.goals.length]!,
        privateGoalDesc: j.secrets[(i + Math.floor(rnd() * 3)) % j.secrets.length]!,
        backstory: j.story[i % j.story.length]!,
        age,
      });
    }
  }
  return out;
}
