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
];

const FIRST = ['Ahmet', 'Ayla', 'Berk', 'Beril', 'Cem', 'Cansu', 'Doruk', 'Dilan', 'Eren', 'Esra', 'Furkan', 'Feyza', 'Gökhan', 'Gülsüm',
  'Hakan', 'Hande', 'İlker', 'İpek', 'Kerem', 'Kübra', 'Levent', 'Lale', 'Mustafa', 'Merve', 'Necati', 'Nihan', 'Onur', 'Özge',
  'Polat', 'Pınar', 'Rıza', 'Rana', 'Serkan', 'Sibel', 'Taner', 'Tülay', 'Uğur', 'Ülkü', 'Volkan', 'Vildan', 'Yiğit', 'Yasemin',
  'Zafer', 'Zübeyde', 'Alper', 'Aslı', 'Batuhan', 'Bengü', 'Cihan', 'Ceyda', 'Deniz', 'Duygu', 'Emir', 'Eda', 'Fatih', 'Filiz'];
const LAST = ['Akın', 'Balcı', 'Coşkun', 'Doğru', 'Ekinci', 'Fidan', 'Gündüz', 'Hekimoğlu', 'Işıklı', 'Karaca', 'Lale', 'Metin',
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
