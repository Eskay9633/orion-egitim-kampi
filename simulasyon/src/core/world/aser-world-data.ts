import { PhaseClock } from '../domain/phase-clock.js';
import {
  makeAgentId, makeLocationId, makeDistrictId, makeGuildId, makeOrgId, makeTownId,
  AgentId, DistrictId, GuildId, OrgId, TownId,
} from '../domain/types.js';
import { createDistrict, createDistrictEconomy, District, DistrictEconomy } from '../domain/district.js';
import { createGuildState, GuildFaction, GuildState } from '../domain/guild.js';
import { createOrgState, OrgState } from '../domain/organization.js';
import { AgentEntry, RawAgentData, buildAgentEntry } from './world-helpers.js';

export const ASER_TOWN_ID: TownId = makeTownId('aser');

// ============================================================
// Districts
// ============================================================

export const ASER_DISTRICTS: readonly District[] = [
  createDistrict({
    districtId: makeDistrictId('aser-merkez'),
    townId: ASER_TOWN_ID,
    name: 'Merkez Mah.',
    characterType: 'civic',
    locationIds: ['belediye','adliye','karakol','park','kafe'].map(makeLocationId),
    prosperityIndex: 0.65, unrestIndex: 0.25,
    dominantOrgId: null,
  }),
  createDistrict({
    districtId: makeDistrictId('aser-ticaret'),
    townId: ASER_TOWN_ID,
    name: 'Ticaret Mah.',
    characterType: 'trade',
    locationIds: ['pazar','lonca','atolye','gazete'].map(makeLocationId),
    prosperityIndex: 0.60, unrestIndex: 0.30,
    dominantOrgId: makeOrgId('tuccarlar_loncasi'),
  }),
  createDistrict({
    districtId: makeDistrictId('aser-kirsal'),
    townId: ASER_TOWN_ID,
    name: 'Kırsal Mah.',
    characterType: 'rural',
    locationIds: ['ciftlik','degirmen'].map(makeLocationId),
    prosperityIndex: 0.50, unrestIndex: 0.20,
    dominantOrgId: makeOrgId('ciftciler_birligi'),
  }),
  createDistrict({
    districtId: makeDistrictId('aser-egitim'),
    townId: ASER_TOWN_ID,
    name: 'Eğitim Mah.',
    characterType: 'science',
    locationIds: ['okul','kutuphane','laboratuvar','hastane'].map(makeLocationId),
    prosperityIndex: 0.70, unrestIndex: 0.15,
    dominantOrgId: makeOrgId('akademisyenler_kurulu'),
  }),
];

export const ASER_DISTRICT_ECONOMIES: readonly DistrictEconomy[] = [
  createDistrictEconomy({ districtId: makeDistrictId('aser-merkez'),  prosperityIndex: 0.65, grain: 80,  materials: 90,  currency: 150 }),
  createDistrictEconomy({ districtId: makeDistrictId('aser-ticaret'), prosperityIndex: 0.60, grain: 60,  materials: 120, currency: 200 }),
  createDistrictEconomy({ districtId: makeDistrictId('aser-kirsal'),  prosperityIndex: 0.50, grain: 200, materials: 50,  currency: 60  }),
  createDistrictEconomy({ districtId: makeDistrictId('aser-egitim'),  prosperityIndex: 0.70, grain: 40,  materials: 80,  currency: 120 }),
];

// ============================================================
// Guilds
// ============================================================

const tuccarlarFactions: GuildFaction[] = [
  { name:'Geleneksel Tüccarlar',  leaderId:makeAgentId('a08'), memberIds:[makeAgentId('a08')], influence:45, stance:'muhafazakâr', goal:'Mevcut ticaret güzergahlarını korumak' },
  { name:'Genişleme Koalisyonu',  leaderId:makeAgentId('f01'), memberIds:[makeAgentId('f01')], influence:60, stance:'agresif',     goal:'Doğu güzergahı ve pazar egemenliği' },
  { name:'Serbest Piyasa',        leaderId:makeAgentId('a22'), memberIds:[makeAgentId('a22')], influence:30, stance:'liberal',     goal:'Lonca düzenlemelerini kaldırmak' },
];
const esnafFactions: GuildFaction[] = [
  { name:'Korumacılar', leaderId:makeAgentId('f05'), memberIds:[makeAgentId('f05')], influence:55, stance:'savunmacı', goal:'Lonca korumacılığını sürdürmek' },
  { name:'Reformcular', leaderId:makeAgentId('a06'), memberIds:[makeAgentId('a06')], influence:40, stance:'ılımlı',    goal:'Çıraklık programını modernleştirmek' },
];
const gazetecilerFactions: GuildFaction[] = [
  { name:'Araştırmacı Kanat', leaderId:makeAgentId('f04'), memberIds:[makeAgentId('f04')], influence:60, stance:'aktivisit', goal:'Yolsuzluk soruşturmaları' },
  { name:'Haber Masası',      leaderId:makeAgentId('a05'), memberIds:[makeAgentId('a05')], influence:50, stance:'nötr',      goal:'Günlük haber ve tarafsız yayıncılık' },
];
const ciftcilerFactions: GuildFaction[] = [
  { name:'Gelenekçiler',       leaderId:makeAgentId('a14'), memberIds:[makeAgentId('a14')], influence:50, stance:'muhafazakâr', goal:'Geleneksel tarım yöntemlerini korumak' },
  { name:'Pazar Reformcuları', leaderId:makeAgentId('f03'), memberIds:[makeAgentId('f03')], influence:60, stance:'reformcu',    goal:'Doğrudan pazar erişimi' },
];
const akademisyenlerFactions: GuildFaction[] = [
  { name:'Teorik Okul',          leaderId:makeAgentId('f02'), memberIds:[makeAgentId('f02')], influence:50, stance:'akademik',  goal:'Saf bilimi ilerletmek' },
  { name:'Uygulamalı Bilim',     leaderId:makeAgentId('a20'), memberIds:[makeAgentId('a20')], influence:60, stance:'pratik',    goal:'Endüstriyel uygulamalar geliştirmek' },
  { name:'Bağımsızlık Hareketi', leaderId:makeAgentId('a11'), memberIds:[makeAgentId('a11')], influence:35, stance:'bağımsız', goal:'Lonca baskısından özerk araştırma' },
];

export const ASER_GUILDS: readonly GuildState[] = [
  createGuildState({ guildId:makeGuildId('tuccarlar_loncasi'),     name:'Tüccarlar Loncası',     townId:ASER_TOWN_ID, leaderId:makeAgentId('f01'), memberIds:[makeAgentId('a08'),makeAgentId('a22'),makeAgentId('f01'),makeAgentId('a25'),makeAgentId('a49'),makeAgentId('a57'),makeAgentId('a64')], influence:82, factions:tuccarlarFactions, dominantFactionIndex:1 }),
  createGuildState({ guildId:makeGuildId('esnaf_birligi'),         name:'Esnaf Birliği',         townId:ASER_TOWN_ID, leaderId:makeAgentId('f05'), memberIds:[makeAgentId('a06'),makeAgentId('a19'),makeAgentId('a21'),makeAgentId('f05'),makeAgentId('a28'),makeAgentId('a29'),makeAgentId('a31'),makeAgentId('a32'),makeAgentId('a45'),makeAgentId('a48'),makeAgentId('a58'),makeAgentId('a59'),makeAgentId('a65')], influence:65, factions:esnafFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('gazeteciler_cemiyeti'),  name:'Gazeteciler Cemiyeti',  townId:ASER_TOWN_ID, leaderId:makeAgentId('f04'), memberIds:[makeAgentId('a05'),makeAgentId('a17'),makeAgentId('f04'),makeAgentId('a51')], influence:58, factions:gazetecilerFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('ciftciler_birligi'),     name:'Çiftçiler Birliği',     townId:ASER_TOWN_ID, leaderId:makeAgentId('f03'), memberIds:[makeAgentId('a14'),makeAgentId('a23'),makeAgentId('f03'),makeAgentId('a26'),makeAgentId('a34'),makeAgentId('a42'),makeAgentId('a46'),makeAgentId('a55')], influence:55, factions:ciftcilerFactions, dominantFactionIndex:1 }),
  createGuildState({ guildId:makeGuildId('akademisyenler_kurulu'), name:'Akademisyenler Kurulu', townId:ASER_TOWN_ID, leaderId:makeAgentId('f02'), memberIds:[makeAgentId('a03'),makeAgentId('a11'),makeAgentId('a20'),makeAgentId('f02'),makeAgentId('a37'),makeAgentId('a52'),makeAgentId('a56'),makeAgentId('a62'),makeAgentId('a63')], influence:72, factions:akademisyenlerFactions, dominantFactionIndex:1 }),
];

// ============================================================
// Organizations
// ============================================================

export const ASER_ORGS: readonly OrgState[] = [
  createOrgState({ orgId:makeOrgId('tuccarlar_loncasi'),     name:'Tüccarlar Loncası',           townScope:ASER_TOWN_ID, leaderId:makeAgentId('f01'), memberIds:[makeAgentId('a08'),makeAgentId('a22'),makeAgentId('f01')], influence:82, agenda:'Doğu güzergahı tekeli ve pazar egemenliği',            conflictTargets:[makeOrgId('esnaf_birligi'),makeOrgId('ciftciler_birligi')], cooperationTargets:[makeOrgId('gazeteciler_cemiyeti')] }),
  createOrgState({ orgId:makeOrgId('esnaf_birligi'),         name:'Esnaf Birliği',               townScope:ASER_TOWN_ID, leaderId:makeAgentId('f05'), memberIds:[makeAgentId('a06'),makeAgentId('a19'),makeAgentId('a21'),makeAgentId('f05')], influence:65, agenda:'Fiyat stabilitesi ve çıraklık programı',           conflictTargets:[makeOrgId('tuccarlar_loncasi')], cooperationTargets:[makeOrgId('ciftciler_birligi')] }),
  createOrgState({ orgId:makeOrgId('gazeteciler_cemiyeti'),  name:'Gazeteciler Cemiyeti',        townScope:ASER_TOWN_ID, leaderId:makeAgentId('f04'), memberIds:[makeAgentId('a05'),makeAgentId('a17'),makeAgentId('f04')], influence:58, agenda:'Belediye hesap verebilirliği ve lonca araştırması', conflictTargets:[], cooperationTargets:[] }),
  createOrgState({ orgId:makeOrgId('ciftciler_birligi'),     name:'Çiftçiler Birliği',           townScope:ASER_TOWN_ID, leaderId:makeAgentId('f03'), memberIds:[makeAgentId('a14'),makeAgentId('a23'),makeAgentId('f03')], influence:55, agenda:'Doğrudan pazar erişimi ve meclis temsili',           conflictTargets:[makeOrgId('tuccarlar_loncasi')], cooperationTargets:[makeOrgId('esnaf_birligi')] }),
  createOrgState({ orgId:makeOrgId('akademisyenler_kurulu'), name:'Akademisyenler Kurulu',       townScope:ASER_TOWN_ID, leaderId:makeAgentId('f02'), memberIds:[makeAgentId('a03'),makeAgentId('a11'),makeAgentId('a20'),makeAgentId('f02')], influence:72, agenda:'Araştırma özerkliği ve Orion ağı entegrasyonu',  conflictTargets:[], cooperationTargets:[makeOrgId('orion_aser_branch')] }),
  createOrgState({ orgId:makeOrgId('orion_aser_branch'),     name:'Orion Research ASER Branch',  townScope:ASER_TOWN_ID, leaderId:makeAgentId('a20'), memberIds:[makeAgentId('a20'),makeAgentId('a11'),makeAgentId('a06')], influence:60, agenda:'Orion ağıyla entegrasyon ve patent başvuruları',     conflictTargets:[], cooperationTargets:[makeOrgId('akademisyenler_kurulu')] }),
];

// ============================================================
// Agent raw data — 70 ASER agents
// ============================================================

const ASER_RAW: readonly RawAgentData[] = [
  // ── Founders (critical: a01 protected, others protected by replaceable=false in world data)
  { agentId:'a01', name:'Mira Aksoy',         occupation:'Belediye Başkanı',     location:'belediye',   traits:['karizmatik','pragmatik'],         publicGoalDesc:'Doğu ticaret güzergahını yeniden açmak',            privateGoalDesc:'Seçimi kazanarak iktidarını pekiştirmek',      backstory:'ASER\'in seçilmiş belediye başkanı. Dengeci ve seçim odaklıdır.',    isProtectedFounder:false },
  { agentId:'a05', name:'Leyla Kurt',         occupation:'Gazeteci',             location:'gazete',     traits:['cesur','meraklı','bağımsız'],      publicGoalDesc:'Kasabada hesap verebilirliği sağlamak',             privateGoalDesc:'Gizli lonca anlaşmalarını ifşa etmek',         backstory:'Cesur araştırmacı gazeteci. Belediyenin kör noktasıdır.', isProtectedFounder:false },
  { agentId:'a08', name:'Yusuf Aydın',        occupation:'Tüccar',               location:'pazar',      traits:['hesaplı','fırsatçı','stratejik'],  publicGoalDesc:'Ticaret gelirlerini artırmak',                      privateGoalDesc:'Lonca üzerinde kendi hizibini kurmak',         backstory:'Uzun yıllar ASER pazarında alım-satım yapan deneyimli tüccar.', isProtectedFounder:false },
  { agentId:'a10', name:'Kemal Yıldız',       occupation:'Avukat',               location:'belediye',   traits:['analitik','güvenilir'],            publicGoalDesc:'Kasabada yasal düzeni korumak',                     privateGoalDesc:'Belediyeye hukuki bağımsızlık kazandırmak',    backstory:'ASER\'in baş avukatı. Adaleti siyasetten üstün tutar.', isProtectedFounder:false },
  { agentId:'a16', name:'Orhan Polat',        occupation:'Komiser',              location:'karakol',    traits:['disiplinli','güvenilir','kararlı'], publicGoalDesc:'Kasabada güvenliği sürdürmek',                     privateGoalDesc:'Kundaklama davasını çözmek',                   backstory:'Karakolun çelik yumruğu. Kurallara körü körüne bağlıdır.', isProtectedFounder:false },
  { agentId:'f01', name:'Hatice Ozan',        occupation:'Lonca Başkanı',        location:'lonca',      traits:['hırslı','karizmatik','stratejik'],  publicGoalDesc:'Lonca ticaret gelirlerini artırmak',               privateGoalDesc:'Ticaret Mahallesi üzerinde tam kontrol kurmak', backstory:'Tüccarlar Loncası\'nın demir başkanı. Gücü pazar egemenliğinde arar.', isProtectedFounder:false },
  { agentId:'f02', name:'Selma Arslan',       occupation:'Akademisyen',          location:'kutuphane',  traits:['analitik','sistematik','meraklı'],  publicGoalDesc:'Bilim ve eğitim altyapısını güçlendirmek',         privateGoalDesc:'Orion araştırmalarını ASER adına sahiplenmek', backstory:'ASER\'in en köklü akademik kurumunun başkanı.', isProtectedFounder:false },
  { agentId:'f03', name:'Rıza Güneş',         occupation:'Çiftçi Lideri',        location:'ciftlik',    traits:['kararlı','geleneksel'],             publicGoalDesc:'Çiftçi haklarını meclis gündemine taşımak',        privateGoalDesc:'Pazar kontrolünü tüccarlardan geri almak',     backstory:'Kırsal Mah. çiftçilerinin sesi. Toprağa olan bağlılığı tartışılmaz.', isProtectedFounder:false },
  { agentId:'f04', name:'Sena Yıldırım',      occupation:'Araştırmacı Gazeteci', location:'gazete',     traits:['meraklı','cesur','inatçı'],          publicGoalDesc:'Kasabadaki yolsuzlukları gün yüzüne çıkarmak',    privateGoalDesc:'Belediyenin gizli anlaşmalarını deşifre etmek',backstory:'Genç ama ısrarcı araştırmacı. Korku bilmez.', isProtectedFounder:false },
  { agentId:'f05', name:'Cevdet Konak',       occupation:'Esnaf Lideri',         location:'atolye',     traits:['güvenilir','geleneksel','adaletçi'], publicGoalDesc:'Esnafın refahını ve pazar düzenini korumak',       privateGoalDesc:'Lonca içindeki hizipler arasında arabulucu olmak',backstory:'Atölyenin yaşlı ustası. Herkesi barıştırmak ister.', isProtectedFounder:false },
  // ── Population (a02-a04, a06-a07, a09, a11-a15, a17-a24)
  { agentId:'a02', name:'Berk Doğan',         occupation:'Fırıncı',              location:'kafe',       traits:['güvenilir','sıcak'],                publicGoalDesc:'Kasabaya kaliteli ekmek sağlamak',                 privateGoalDesc:'Fırının kapasitesini genişletmek',            backstory:'Her sabah erkenden kalkan ASER fırıncısı.' },
  { agentId:'a03', name:'Ayşe Kaya',          occupation:'Öğretmen',             location:'okul',       traits:['empatik','metodolojik'],             publicGoalDesc:'Çocuklar için daha iyi eğitim sağlamak',           privateGoalDesc:'Okula yeni sınıf açtırmak',                   backstory:'Okul öğretmeni; köy çocuklarına gönülden adanmış.' },
  { agentId:'a04', name:'Mehmet Arslan',       occupation:'Doktor',              location:'hastane',    traits:['analitik','güvenilir'],              publicGoalDesc:'Kasabada sağlık hizmetini iyileştirmek',           privateGoalDesc:'Hastaneye modern ekipman sağlamak',            backstory:'Yorgun ama vazgeçmez kasaba doktoru.' },
  { agentId:'a06', name:'Kasım Kılıç',         occupation:'Demirci',             location:'atolye',     traits:['güvenilir','geleneksel'],             publicGoalDesc:'Kaliteli demircilik hizmeti sunmak',              privateGoalDesc:'Ustası olmak',                                backstory:'Atölyenin deneyimli demircisi.' },
  { agentId:'a07', name:'Fatma Çelik',         occupation:'Bitkisel Hekim',      location:'park',       traits:['empatik','meraklı','bağımsız'],      publicGoalDesc:'Bitkisel tedavi bilgisini yaymak',                 privateGoalDesc:'Şifalı otlar bahçesi kurmak',                 backstory:'Parktan şifalı ot toplayan hekim.' },
  { agentId:'a09', name:'Selin Öztürk',        occupation:'Sanatçı',             location:'park',       traits:['yaratıcı','bağımsız'],               publicGoalDesc:'Kasabada sanatı canlandırmak',                     privateGoalDesc:'Galeri açmak',                                backstory:'Tablo yapan sessiz sanatçı.' },
  { agentId:'a11', name:'Nalan Demir',         occupation:'Kütüphaneci',         location:'kutuphane',  traits:['sistematik','güvenilir'],             publicGoalDesc:'Kütüphane arşivini genişletmek',                   privateGoalDesc:'Dijital katalog sistemi kurmak',               backstory:'Arşivin düzenini bilen kütüphaneci.' },
  { agentId:'a12', name:'Hasan Güler',         occupation:'Hancı',               location:'kafe',       traits:['sıcak','stratejik'],                 publicGoalDesc:'Kafesini kasabada buluşma merkezi yapmak',         privateGoalDesc:'Bilgi ağını genişletmek',                     backstory:'Kasabanın dedikodularını bilen hancı.' },
  { agentId:'a13', name:'Zeynep Bulut',        occupation:'Ebe',                 location:'hastane',    traits:['empatik','kararlı'],                  publicGoalDesc:'Güvenli doğum hizmetini artırmak',                privateGoalDesc:'Ebelik merkezi açmak',                        backstory:'Doğumlarına koşan deneyimli ebe.' },
  { agentId:'a14', name:'Ahmet Şahin',         occupation:'Çiftçi',              location:'ciftlik',    traits:['güvenilir','geleneksel'],             publicGoalDesc:'Verimli hasat sağlamak',                           privateGoalDesc:'Çiftliği genişletmek',                        backstory:'Çiftlik sahibi; toprağını sever.' },
  { agentId:'a15', name:'Pınar Koç',           occupation:'Eczacı',              location:'hastane',    traits:['analitik','güvenilir'],               publicGoalDesc:'İlaç güvenliğini sağlamak',                        privateGoalDesc:'Eczanede AR-GE bölümü kurmak',                backstory:'Hastane eczacısı; ilaçları denetler.' },
  { agentId:'a17', name:'Ceren Erdoğan',       occupation:'Katip',               location:'gazete',     traits:['ihtiyatlı','gizlici'],                publicGoalDesc:'Gazete arşivini düzenlemek',                       privateGoalDesc:'Belirli haberlerin yayılmasını önlemek',       backstory:'Görünmez katip. Çok şey biliyor.' },
  { agentId:'a18', name:'Sibel Yılmaz',        occupation:'Meyhane Sahibi',      location:'kafe',       traits:['sıcak','pragmatik'],                  publicGoalDesc:'İşletmesini büyütmek',                             privateGoalDesc:'Rakip kafeyi satın almak',                    backstory:'Neşeli meyhane sahibi.' },
  { agentId:'a19', name:'Tarık Güneş',         occupation:'Mimar',               location:'atolye',     traits:['yaratıcı','stratejik'],               publicGoalDesc:'Kasaba altyapısını geliştirmek',                   privateGoalDesc:'Büyük bir inşaat projesi kazanmak',           backstory:'Sessiz mimar; planlarını kimseyle paylaşmaz.' },
  { agentId:'a20', name:'Deniz Çetin',         occupation:'Bilim Kadını',        location:'laboratuvar',traits:['analitik','meraklı'],                 publicGoalDesc:'Yeni kimyasal bileşim keşfetmek',                  privateGoalDesc:'Patent başvurusunu tescil ettirmek',           backstory:'Laboratuvarın zeki bilim kadını.' },
  { agentId:'a21', name:'Volkan Kurt',         occupation:'Marangoz',            location:'atolye',     traits:['kararlı'],                            publicGoalDesc:'İş bulmak ve ailesini geçindirmek',               privateGoalDesc:'İthamdan aklını temizlemek',                  backstory:'İş arayan ve suçlanan talihsiz marangoz.' },
  { agentId:'a22', name:'Elif Kara',           occupation:'Terzi',               location:'pazar',      traits:['yaratıcı','pragmatik'],               publicGoalDesc:'En kaliteli kumaşları temin etmek',               privateGoalDesc:'Kendi marka terziliği kurmak',                backstory:'Pazar terzisi; zevkli işler çıkarır.' },
  { agentId:'a23', name:'İbrahim Tunç',        occupation:'Çoban',               location:'ciftlik',    traits:['bağımsız','güvenilir'],               publicGoalDesc:'Sürüyü korumak',                                   privateGoalDesc:'Yeni mera alanı bulmak',                      backstory:'Kırsal Mah. çobanı.' },
  { agentId:'a24', name:'Gülcan Aslan',        occupation:'Hemşire',             location:'hastane',    traits:['empatik','güvenilir'],                publicGoalDesc:'Hasta bakımını iyileştirmek',                      privateGoalDesc:'Hemşirelik müdürü olmak',                     backstory:'Hastanede her yerde olan hemşire.' },
  // ── Extended ASER population (a25-a65)
  { agentId:'a25', name:'Nurten Akgül',        occupation:'Kasap',               location:'pazar',      traits:['güvenilir','pragmatik'],              publicGoalDesc:'Dükkanını genişletmek',                            privateGoalDesc:'Yerel et üretimini desteklemek',              backstory:'Pazar kasabı; kaliteye önem verir.' },
  { agentId:'a26', name:'Mustafa Erdem',       occupation:'Veteriner',           location:'ciftlik',    traits:['empatik','analitik'],                 publicGoalDesc:'Hayvan sağlığını korumak',                         privateGoalDesc:'Model veterinerlik kliniği kurmak',            backstory:'Çiftlik hayvanlarına bakan sabırlı veteriner.' },
  { agentId:'a27', name:'Gözde Aktaş',         occupation:'Terapi Uzmanı',       location:'hastane',    traits:['empatik','güvenilir'],                publicGoalDesc:'Ruh sağlığı farkındalığını artırmak',              privateGoalDesc:'Terapi merkezi açmak',                        backstory:'Kasabada psikolojik destek sunan uzman.' },
  { agentId:'a28', name:'Erdoğan Çakır',       occupation:'İnşaat Ustası',       location:'atolye',     traits:['güvenilir','pragmatik'],              publicGoalDesc:'Kışlık proje sözleşmesi almak',                    privateGoalDesc:'Kendi firmasını kurmak',                      backstory:'Sessiz ve güçlü inşaat ustası.' },
  { agentId:'a29', name:'Hatice Kılıç',        occupation:'Aşçı',                location:'kafe',       traits:['sıcak','meraklı'],                    publicGoalDesc:'Menüye yeni yemekler eklemek',                     privateGoalDesc:'Kendi lokantasını açmak',                     backstory:'Kafeye lezzet katan aşçı.' },
  { agentId:'a30', name:'Servet Demir',        occupation:'Çöpçü',               location:'park',       traits:['güvenilir'],                          publicGoalDesc:'Belediyeden ücret artışı almak',                   privateGoalDesc:'Çocuklarını okutmak',                         backstory:'Mütevazı ama vazgeçilmez temizlik görevlisi.' },
  { agentId:'a31', name:'Tülay Öz',            occupation:'Terzi Yardımcısı',    location:'atolye',     traits:['meraklı'],                            publicGoalDesc:'Usta terzi olmak',                                 privateGoalDesc:'Kendi atölyesini açmak',                      backstory:'Çırak terzi; yetenekli ama sessiz.' },
  { agentId:'a32', name:'Necmi Acar',          occupation:'Saat Tamircisi',      location:'atolye',     traits:['titiz','geleneksel'],                 publicGoalDesc:'Nadir saat koleksiyonu kurmak',                    privateGoalDesc:'Mesleği yaşatmak',                            backstory:'Sabırlı saat tamircisi; her saate anlam yükler.' },
  { agentId:'a33', name:'Lütfiye Sarı',        occupation:'Çamaşırcı',           location:'park',       traits:['güvenilir'],                          publicGoalDesc:'Çocuğu için okul parası biriktirmek',              privateGoalDesc:'Küçük bir dükkan açmak',                      backstory:'Sakin çamaşırcı; çocuğu için her şey.' },
  { agentId:'a34', name:'Ferit Turan',         occupation:'Değirmenci',          location:'degirmen',   traits:['güvenilir','geleneksel'],             publicGoalDesc:'Değirmen kapasitesini artırmak',                   privateGoalDesc:'Gıda güvenliğini sağlamak',                   backstory:'Kırsal Mah. değirmencisi; kasabayı besler.' },
  { agentId:'a35', name:'Belma Kaya',          occupation:'Ebe Yardımcısı',      location:'hastane',    traits:['empatik'],                            publicGoalDesc:'Ebe sertifikası almak',                            privateGoalDesc:'Anne-bebek sağlığı merkezini geliştirmek',    backstory:'Doğumlarda ebe yanında olan yardımcı.' },
  { agentId:'a36', name:'Osman Yıldız',        occupation:'Güvenlik Görevlisi',  location:'karakol',    traits:['disiplinli','güvenilir'],             publicGoalDesc:'Komiser yardımcısı olmak',                         privateGoalDesc:'Karakolun profesyonelleşmesine katkı',        backstory:'Karakolda devriye atan genç güvenlik görevlisi.' },
  { agentId:'a37', name:'Mehlika Arslan',      occupation:'Kütüphane Asistanı',  location:'kutuphane',  traits:['meraklı','titiz'],                    publicGoalDesc:'Kütüphane yöneticisi olmak',                       privateGoalDesc:'Dijital arşiv sistemi kurmak',                backstory:'Kitapları dizerek hayal kuran asistan.' },
  { agentId:'a38', name:'Cemil Öztürk',        occupation:'Seyyar Satıcı',       location:'pazar',      traits:['pragmatik'],                          publicGoalDesc:'Sabit dükkan açmak',                               privateGoalDesc:'Bu haftanın kirasını ödemek',                 backstory:'Her sabah pazar tezgahı kuran satıcı.' },
  { agentId:'a39', name:'Funda Bulut',         occupation:'Çocuk Bakıcısı',      location:'okul',       traits:['empatik','güvenilir'],                publicGoalDesc:'Küçük bir yuva açmak',                             privateGoalDesc:'Eğitim alanında meslek edinmek',              backstory:'Okul çıkışında çocukları bekleyen bakıcı.' },
  { agentId:'a40', name:'Kamil Şen',           occupation:'Postacı',             location:'belediye',   traits:['güvenilir','meraklı'],                publicGoalDesc:'Posta hizmetini geliştirmek',                      privateGoalDesc:'Kasabalar arası posta ağı kurmak',            backstory:'Kasabayı karış karış bilen postacı.' },
  { agentId:'a41', name:'Sema Koç',            occupation:'Sağlık Teknisyeni',   location:'hastane',    traits:['analitik','titiz'],                   publicGoalDesc:'Doktor yardımcısı sertifikası almak',              privateGoalDesc:'Hastane laboratuvarını geliştirmek',          backstory:'Kanlar analiz eden dikkatli teknisyen.' },
  { agentId:'a42', name:'Yılmaz Doğan',        occupation:'Çiftçi',              location:'ciftlik',    traits:['güvenilir','geleneksel'],             publicGoalDesc:'Hasadı en iyi fiyata satmak',                      privateGoalDesc:'Aile çiftliğini büyütmek',                   backstory:'Toprağına bağlı sessiz çiftçi.' },
  { agentId:'a43', name:'Nermin Yıldız',       occupation:'Sosyal Hizmet Uzmanı',location:'belediye',   traits:['empatik','kararlı'],                  publicGoalDesc:'Sosyal yardım programını genişletmek',             privateGoalDesc:'Çocuk koruma sistemi kurmak',                 backstory:'İhtiyaç sahipleri için mücadele eden uzman.' },
  { agentId:'a44', name:'Gazi Polat',          occupation:'Bekçi',               location:'karakol',    traits:['güvenilir','geleneksel'],             publicGoalDesc:'Emekliliğe kadar görevini sürdürmek',              privateGoalDesc:'Torunlarına güzel bir kasaba bırakmak',       backstory:'Eski usul bekçi; kasabayı yürekten sever.' },
  { agentId:'a45', name:'Şükran Çelik',        occupation:'El Sanatları Ustası', location:'atolye',     traits:['yaratıcı','güvenilir'],               publicGoalDesc:'El sanatları fuarı organize etmek',               privateGoalDesc:'Geleneksel el sanatlarını yaşatmak',          backstory:'El sanatları kursları veren yaratıcı usta.' },
  { agentId:'a46', name:'Ayhan Tunç',          occupation:'Çoban',               location:'ciftlik',    traits:['bağımsız'],                           publicGoalDesc:'Yeni mera alanı bulmak',                           privateGoalDesc:'Sürüyü büyütmek',                             backstory:'Kırsal mah. ikinci çobanı.' },
  { agentId:'a47', name:'Perihan Aslan',       occupation:'Hemşire',             location:'hastane',    traits:['empatik','güvenilir'],                publicGoalDesc:'Hemşirelik yöneticisi olmak',                      privateGoalDesc:'Mobil sağlık birimi kurmak',                  backstory:'Enerjik hemşire; her yere yetişir.' },
  { agentId:'a48', name:'Fikri Şahin',         occupation:'Berber',              location:'kafe',       traits:['sıcak','meraklı'],                    publicGoalDesc:'Dükkanını yenilemek',                              privateGoalDesc:'Kasabada tanınan esnaf olmak',                backstory:'Konuşkan berber; haberleri ilk o duyar.' },
  { agentId:'a49', name:'Zekeriya Kara',       occupation:'Bakkal',              location:'pazar',      traits:['güvenilir','pragmatik'],              publicGoalDesc:'Tedarik zincirini güçlendirmek',                   privateGoalDesc:'Gıda güvenliğine katkı sağlamak',             backstory:'Pazar bakkalı; stoklarını titizlikle takip eder.' },
  { agentId:'a50', name:'Ümit Kaya',           occupation:'Çiçekçi',             location:'pazar',      traits:['sıcak','yaratıcı'],                   publicGoalDesc:'Çiçek bahçesi kurmak',                             privateGoalDesc:'Çevre güzelleştirme projesine öncülük',       backstory:'Neşeli çiçekçi; parkı sever.' },
  { agentId:'a51', name:'Mesut Güneş',         occupation:'Fotoğrafçı',          location:'gazete',     traits:['meraklı','yaratıcı'],                 publicGoalDesc:'Sergi açmak',                                      privateGoalDesc:'Kasabanın tarihini görsel olarak belgelemek', backstory:'Kasabayı fotoğraflayan gözlemci.' },
  { agentId:'a52', name:'Raziye Demirtaş',     occupation:'Öğretmen',            location:'okul',       traits:['güvenilir','metodolojik'],            publicGoalDesc:'STEM eğitimini güçlendirmek',                      privateGoalDesc:'Sınıf donanımını iyileştirmek',               backstory:'Matematik öğretmeni; sabırlı ve sistemli.' },
  { agentId:'a53', name:'İsmet Yılmaz',        occupation:'Bahçıvan',            location:'park',       traits:['bağımsız'],                           publicGoalDesc:'Parka yeni çiçek türleri eklemek',                 privateGoalDesc:'Botanik park yaratmak',                       backstory:'Parkı seven sakin bahçıvan.' },
  { agentId:'a54', name:'Nihal Aksoy',         occupation:'Öğrenci',             location:'okul',       traits:['meraklı','kararlı'],                  publicGoalDesc:'Sınıfı birinci bitirmek',                          privateGoalDesc:'Üniversiteye gitmek',                         backstory:'Hırslı öğrenci; Aksoy ailesinin genci.' },
  { agentId:'a55', name:'Sabahat Demir',       occupation:'Çiftçi Eşi',         location:'ciftlik',    traits:['güvenilir'],                          publicGoalDesc:'Hasadı başarıyla tamamlamak',                      privateGoalDesc:'Çocuklarını iyi eğitmek',                     backstory:'Çiftlik ailesinin güçlü annesi.' },
  { agentId:'a56', name:'Kenan Arslan',        occupation:'Arkeoloji Meraklısı', location:'kutuphane',  traits:['meraklı','analitik'],                 publicGoalDesc:'Yerel kazı izni almak',                            privateGoalDesc:'Kasabanın kadim tarihini keşfetmek',          backstory:'Tarih araştırmacısı; kütüphanede vakit geçirir.' },
  { agentId:'a57', name:'Bahar Öz',            occupation:'Manav',               location:'pazar',      traits:['sıcak','güvenilir'],                  publicGoalDesc:'Organik ürün çeşitliliğini artırmak',              privateGoalDesc:'Organik çiftliği olan manav işlevi görmek',   backstory:'Neşeli manav; mevsimlik ürünlerle çalışır.' },
  { agentId:'a58', name:'Hüseyin Koç',         occupation:'Demirci Çırağı',      location:'atolye',     traits:['meraklı','güvenilir'],                publicGoalDesc:'Usta demirci olmak',                               privateGoalDesc:'Atölyesini açmak',                            backstory:'Genç çırak; demir dövmeyi öğreniyor.' },
  { agentId:'a59', name:'Emine Dağ',           occupation:'Büfe İşletmecisi',    location:'kafe',       traits:['pragmatik','sıcak'],                  publicGoalDesc:'Büfe ürün çeşitliliğini artırmak',                 privateGoalDesc:'Tanınan bir işletme kurmak',                  backstory:'Öğle vakti koşturan büfe sahibi.' },
  { agentId:'a60', name:'Bülent Özer',         occupation:'Avukat Katibi',       location:'adliye',     traits:['titiz','analitik'],                   publicGoalDesc:'Avukatlık sınavına girmek',                        privateGoalDesc:'Bağımsız avukat olmak',                       backstory:'Dava dosyalarını hazırlayan genç katip.' },
  { agentId:'a61', name:'Rukiye Şahin',        occupation:'Dilenci',             location:'park',       traits:['güvenilir'],                          publicGoalDesc:'Bu akşam yatacak yer bulmak',                      privateGoalDesc:'Torunlarıyla buluşmak',                       backstory:'Yaşlı ve kırılgan; yardıma muhtaç.' },
  { agentId:'a62', name:'Çetin Doğru',         occupation:'Mühendis',            location:'atolye',     traits:['analitik','pragmatik'],               publicGoalDesc:'Sulama sistemi projesini bitirmek',                privateGoalDesc:'Altyapı modernizasyonuna öncülük',            backstory:'Çözüm odaklı inşaat mühendisi.' },
  { agentId:'a63', name:'Sevgi Yıldırım',      occupation:'Sosyolog',            location:'kutuphane',  traits:['analitik','empatik'],                 publicGoalDesc:'Kasaba sosyolojisi raporu tamamlamak',             privateGoalDesc:'Toplumsal dönüşüm programı geliştirmek',      backstory:'Kasabayı araştıran sosyolog.' },
  { agentId:'a64', name:'Recep Kara',          occupation:'Nakliyeci',           location:'pazar',      traits:['güvenilir','pragmatik'],              publicGoalDesc:'Nakliye kapasitesini artırmak',                    privateGoalDesc:'Kasabalar arası taşımacılık ağı kurmak',      backstory:'Malları zamanında teslim eden nakliyeci.' },
  { agentId:'a65', name:'Havva Güneş',         occupation:'Çay Ocağı İşletmecisi',location:'kafe',     traits:['sıcak','güvenilir'],                  publicGoalDesc:'Çay ocağını modernize etmek',                      privateGoalDesc:'Sosyal buluşma merkezi oluşturmak',           backstory:'Sabah çayını servişiyle ünlü misafirperver kadın.' },
  // ── Specialist Hacker Network (P19B) — 2 ASER specialists
  { agentId:'a66', name:'Emre Fontaine',       occupation:'Ağ Analisti',          location:'gazete',   traits:['analitik','stratejik','meraklı'],      publicGoalDesc:'ASER finansal bilgi akışını haritalandırmak',       privateGoalDesc:'Lonca\'nın gizli hesaplarını ifşa etmek',     backstory:'Eski uluslararası finansal izleme ajansı analisti, şimdi serbest. Leyla Kurt ve Sena Yıldırım ile istihbarat paylaşıyor. En yüksek teklifi veren alır — Perde bunu biliyor.', age:38 },
  { agentId:'a67', name:'Saoirse Brennan',     occupation:'Altyapı Denetçisi',    location:'laboratuvar',traits:['titiz','metodolojik','güvenilir'],   publicGoalDesc:'ASER kritik altyapısının güvenlik açıklarını denetlemek',privateGoalDesc:'Hiçbir fraksiyonun kritik sistemler üzerinde tekel kurmasını önlemek',backstory:'Akademisyenler Kurulu\'nun işe aldığı İrlandalı denetçi. Selma Arslan ve Deniz Çetin ile ortak çalışıyor. Prensipte tarafsız; Fener\'in şeffaflık misyonuna sempati duyuyor. Perde onu tehdit unsuru görüyor.', age:45 },
];

// ============================================================
// Public export
// ============================================================

/** Build all 70 ASER AgentEntries from raw data. */
export function buildAserAgents(clock: PhaseClock): readonly AgentEntry[] {
  return ASER_RAW.map(r => buildAgentEntry(r, clock));
}
