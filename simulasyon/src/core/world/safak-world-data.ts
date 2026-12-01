import { PhaseClock } from '../domain/phase-clock.js';
import {
  makeAgentId, makeLocationId, makeDistrictId, makeGuildId, makeOrgId, makeTownId,
  makeAgentId as _mA, makeOrgId as _mO,
  AgentId, DistrictId, GuildId, OrgId, TownId,
} from '../domain/types.js';
import { createDistrict, createDistrictEconomy, District, DistrictEconomy } from '../domain/district.js';
import { createGuildState, GuildFaction, GuildState } from '../domain/guild.js';
import { createOrgState, createSecretOrgState, OrgState, SecretOrgState, OperativeRole } from '../domain/organization.js';
import { AgentEntry, RawAgentData, buildAgentEntry } from './world-helpers.js';
import { extraAgents, extraDistricts } from './safak-extra-agents.js';

export const SAFAK_TOWN_ID: TownId = makeTownId('safak');

// ============================================================
// Districts
// ============================================================

export const SAFAK_DISTRICTS: readonly District[] = [
  createDistrict({
    districtId: makeDistrictId('safak-guvenlik'),
    townId: SAFAK_TOWN_ID,
    name: 'Güvenlik Böl.',
    characterType: 'military',
    locationIds: ['karakol_sf','kriz','acil'].map(makeLocationId),
    prosperityIndex: 0.55, unrestIndex: 0.30,
    dominantOrgId: makeOrgId('guvenlik_konseyi'),
  }),
  createDistrict({
    districtId: makeDistrictId('safak-sanayi'),
    townId: SAFAK_TOWN_ID,
    name: 'Sanayi Mah.',
    characterType: 'industrial',
    locationIds: ['atolye_sf','fabrika','enerji','prototip'].map(makeLocationId),
    prosperityIndex: 0.65, unrestIndex: 0.20,
    dominantOrgId: makeOrgId('sanayi_muh_odasi'),
  }),
  createDistrict({
    districtId: makeDistrictId('safak-liman'),
    townId: SAFAK_TOWN_ID,
    name: 'Liman/Ticaret',
    characterType: 'trade',
    locationIds: ['liman','ticaret','nakliye'].map(makeLocationId),
    prosperityIndex: 0.68, unrestIndex: 0.18,
    dominantOrgId: makeOrgId('liman_lojistik_birligi'),
  }),
  createDistrict({
    districtId: makeDistrictId('safak-bilim'),
    townId: SAFAK_TOWN_ID,
    name: 'Bilim Mah.',
    characterType: 'science',
    locationIds: ['orion_lab','arastirma','veri'].map(makeLocationId),
    prosperityIndex: 0.72, unrestIndex: 0.12,
    dominantOrgId: makeOrgId('orion_safak_branch'),
  }),
  createDistrict({
    districtId: makeDistrictId('safak-yerlsm'),
    townId: SAFAK_TOWN_ID,
    name: 'Yerleşim Böl.',
    characterType: 'residential',
    locationIds: ['konut','sosyal','kucuk_isletme'].map(makeLocationId),
    prosperityIndex: 0.58, unrestIndex: 0.22,
    dominantOrgId: null,
  }),
  // P23 (2026-11-30): okul ve kütüphane — Türkçe dersi, okuma ödevi, okuma kulübü (engines/education)
  createDistrict({
    districtId: makeDistrictId('safak-egitim'),
    townId: SAFAK_TOWN_ID,
    name: 'Eğitim Mah.',
    characterType: 'civic',
    locationIds: ['okul_sf','kutuphane_sf'].map(makeLocationId),
    prosperityIndex: 0.6, unrestIndex: 0.12,
    dominantOrgId: null,
  }),
  // P24 (2026-11-30): pazar (fiyatlar, alışveriş, matematik problemleri) ve adliye (yasalar, dava, tanık)
  createDistrict({
    districtId: makeDistrictId('safak-carsi'),
    townId: SAFAK_TOWN_ID,
    name: 'Çarşı Mah.',
    characterType: 'trade',
    locationIds: ['pazar_sf','adliye_sf'].map(makeLocationId),
    prosperityIndex: 0.62, unrestIndex: 0.2,
    dominantOrgId: null,
  }),
  // P25 (2026-12-01): Teknopark, Medya, Hizmet mahalleleri (safak-extra-agents.ts)
  ...extraDistricts(SAFAK_TOWN_ID),
];

export const SAFAK_DISTRICT_ECONOMIES: readonly DistrictEconomy[] = [
  createDistrictEconomy({ districtId: makeDistrictId('safak-guvenlik'), prosperityIndex: 0.55, grain: 40,  materials: 100, currency: 120 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-sanayi'),   prosperityIndex: 0.65, grain: 30,  materials: 200, currency: 150 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-liman'),    prosperityIndex: 0.68, grain: 60,  materials: 80,  currency: 250 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-bilim'),    prosperityIndex: 0.72, grain: 20,  materials: 120, currency: 180 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-egitim'),  prosperityIndex: 0.6,  grain: 20,  materials: 40,  currency: 90 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-carsi'),   prosperityIndex: 0.62, grain: 70,  materials: 50,  currency: 160 }),
  createDistrictEconomy({ districtId: makeDistrictId('safak-yerlsm'),   prosperityIndex: 0.58, grain: 90,  materials: 60,  currency: 100 }),
];

// ============================================================
// Guilds
// ============================================================

const robotisFactions: GuildFaction[] = [
  { name:'Hızlı Otomasyon', leaderId:makeAgentId('s05'), memberIds:[makeAgentId('s05')], influence:70, stance:'agresif',   goal:'Maksimum otomasyon hızı' },
  { name:'İnsan Denetimi',  leaderId:makeAgentId('s04'), memberIds:[makeAgentId('s04')], influence:55, stance:'temkinli', goal:'İnsan-robot iş birliği modeli' },
];
const energyFactions: GuildFaction[] = [
  { name:'Temiz Enerji',    leaderId:makeAgentId('s07'), memberIds:[makeAgentId('s07')], influence:65, stance:'çevreci',   goal:'Yenilenebilir enerji altyapısı' },
  { name:'Verimlilik Önce', leaderId:makeAgentId('s10'), memberIds:[makeAgentId('s10')], influence:40, stance:'pragmatik', goal:'Mevcut enerji kaynaklarını optimize etmek' },
];
const guvenlikFactions: GuildFaction[] = [
  { name:'Askeri Kanat',   leaderId:makeAgentId('s02'), memberIds:[makeAgentId('s02')], influence:70, stance:'agresif',    goal:'Güvenlik konseyi üstünlüğü' },
  { name:'Sivil Denge',    leaderId:makeAgentId('s08'), memberIds:[makeAgentId('s08')], influence:45, stance:'savunmacı',  goal:'Sivil-askeri denge' },
];
const limanFactions: GuildFaction[] = [
  { name:'Genişleme Kanadı', leaderId:makeAgentId('s06'), memberIds:[makeAgentId('s06')], influence:65, stance:'agresif',  goal:'Liman kapasitesini üç katına çıkarmak' },
  { name:'Güvenlik Odaklı',  leaderId:makeAgentId('s09'), memberIds:[makeAgentId('s09')], influence:50, stance:'temkinli', goal:'Liman güvenliği öncelikli' },
];

export const SAFAK_GUILDS: readonly GuildState[] = [
  createGuildState({ guildId:makeGuildId('robotics_division'),    name:'Robotics Division',        townId:SAFAK_TOWN_ID, leaderId:makeAgentId('s05'), memberIds:[makeAgentId('s05'),makeAgentId('s22'),makeAgentId('s34'),makeAgentId('s47'),makeAgentId('s66')], influence:76, factions:robotisFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('energy_systems_div'),   name:'Energy Systems Division',  townId:SAFAK_TOWN_ID, leaderId:makeAgentId('s07'), memberIds:[makeAgentId('s07'),makeAgentId('s10'),makeAgentId('s20'),makeAgentId('s30'),makeAgentId('s37'),makeAgentId('s49'),makeAgentId('s60')], influence:71, factions:energyFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('guvenlik_konseyi'),     name:'Güvenlik Konseyi',         townId:SAFAK_TOWN_ID, leaderId:makeAgentId('s02'), memberIds:[makeAgentId('s02'),makeAgentId('s03'),makeAgentId('s09'),makeAgentId('s14'),makeAgentId('s18'),makeAgentId('s28'),makeAgentId('s43'),makeAgentId('s50'),makeAgentId('s65')], influence:85, factions:guvenlikFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('liman_lojistik_birligi'),name:'Liman Lojistik Birliği', townId:SAFAK_TOWN_ID, leaderId:makeAgentId('s06'), memberIds:[makeAgentId('s06'),makeAgentId('s09'),makeAgentId('s11'),makeAgentId('s16'),makeAgentId('s19'),makeAgentId('s24'),makeAgentId('s32'),makeAgentId('s36'),makeAgentId('s46'),makeAgentId('s55'),makeAgentId('s59'),makeAgentId('s63')], influence:67, factions:limanFactions, dominantFactionIndex:0 }),
  createGuildState({ guildId:makeGuildId('sanayi_muh_odasi'),     name:'Sanayi Mühendisleri Odası',townId:SAFAK_TOWN_ID, leaderId:makeAgentId('s04'), memberIds:[makeAgentId('s04'),makeAgentId('s13'),makeAgentId('s26'),makeAgentId('s39'),makeAgentId('s48'),makeAgentId('s57'),makeAgentId('s62')], influence:74, factions:[], dominantFactionIndex:0 }),
];

// ============================================================
// Organizations (public)
// ============================================================

export const SAFAK_PUBLIC_ORGS: readonly OrgState[] = [
  createOrgState({ orgId:makeOrgId('orion_safak_branch'),      name:'Orion Research ŞAFAK Branch', townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s01'), memberIds:[makeAgentId('s01'),makeAgentId('s07'),makeAgentId('s10')], influence:88, agenda:'Kasabalar arası bilim köprüsü', conflictTargets:[], cooperationTargets:[makeOrgId('orion_aser_branch')] }),
  createOrgState({ orgId:makeOrgId('robotics_division'),       name:'Robotics Division',           townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s05'), memberIds:[makeAgentId('s05')], influence:76, agenda:'Otomasyon kapasitesini artırma', conflictTargets:[makeOrgId('energy_systems_div')], cooperationTargets:[makeOrgId('orion_safak_branch')] }),
  createOrgState({ orgId:makeOrgId('energy_systems_div'),      name:'Energy Systems Division',     townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s07'), memberIds:[makeAgentId('s07'),makeAgentId('s10')], influence:71, agenda:'Temiz enerji altyapısı', conflictTargets:[makeOrgId('robotics_division')], cooperationTargets:[makeOrgId('orion_safak_branch')] }),
  createOrgState({ orgId:makeOrgId('guvenlik_konseyi'),        name:'Güvenlik Konseyi',            townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s02'), memberIds:[makeAgentId('s02'),makeAgentId('s03'),makeAgentId('s09')], influence:85, agenda:'Askeri kontrolü koruma', conflictTargets:[makeOrgId('liman_lojistik_birligi')], cooperationTargets:[] }),
  createOrgState({ orgId:makeOrgId('liman_lojistik_birligi'), name:'Liman Lojistik Birliği',      townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s06'), memberIds:[makeAgentId('s06'),makeAgentId('s09')], influence:67, agenda:'Ticaret kapasitesi ve liman genişlemesi', conflictTargets:[makeOrgId('guvenlik_konseyi')], cooperationTargets:[makeOrgId('sanayi_muh_odasi')] }),
  createOrgState({ orgId:makeOrgId('sanayi_muh_odasi'),       name:'Sanayi Mühendisleri Odası',   townScope:SAFAK_TOWN_ID, leaderId:makeAgentId('s04'), memberIds:[makeAgentId('s04')], influence:74, agenda:'Sanayi modernizasyonu', conflictTargets:[], cooperationTargets:[makeOrgId('liman_lojistik_birligi')] }),
];

// ============================================================
// Secret Organizations — Veil & Beacon
// ============================================================

// Veil operatives use ŞAFAK-resident agents to fix zero-operative audit finding
const veilRoles = new Map<AgentId, OperativeRole>([
  [makeAgentId('s52'), 'media_mole'],          // Farida Yılmaz — translator controls info flow
  [makeAgentId('s28'), 'information_broker'],  // Ercan Toprak — security informant
  [makeAgentId('s03'), 'bureaucratic_mole'],   // Murat Demir — intelligence director
]);

export const VEIL_ORG: SecretOrgState = createSecretOrgState({
  orgId: makeOrgId('the_veil'),
  name: 'Perde (The Veil)',
  townScope: 'both',
  leaderId: null,          // Damien Blackwood — not an engine-tracked agent
  memberIds: [makeAgentId('s52'), makeAgentId('s28'), makeAgentId('s03')],
  influence: 72,
  agenda: 'Bilgi kontrolü, siyasi manipülasyon, güç dengeleri',
  conflictTargets: [makeOrgId('the_beacon')],
  cooperationTargets: [],
  visibilityToPlayer: 'hidden',
  operativeRoles: veilRoles,
});

// Beacon operatives use ŞAFAK-resident agents (transparency/accountability focus)
const beaconRoles = new Map<AgentId, OperativeRole>([
  [makeAgentId('s25'), 'crisis_mediator'],     // Meseret Güzel — international relations
  [makeAgentId('s44'), 'public_communicator'], // Dilek Salman — social media coordinator
  [makeAgentId('s63'), 'logistics_monitor'],   // Işık Demir — cargo tracking coordinator
]);

export const BEACON_ORG: SecretOrgState = createSecretOrgState({
  orgId: makeOrgId('the_beacon'),
  name: 'Fener (The Beacon)',
  townScope: 'both',
  leaderId: null,          // Selçuk Aydın / "Lantern" — not an engine-tracked agent
  memberIds: [makeAgentId('s25'), makeAgentId('s44'), makeAgentId('s63')],
  influence: 58,
  agenda: 'Şeffaflık, hesap verebilirlik, kamu yararı',
  conflictTargets: [makeOrgId('the_veil')],
  cooperationTargets: [],
  visibilityToPlayer: 'hidden',
  operativeRoles: beaconRoles,
});

// ============================================================
// Agent raw data — 70 ŞAFAK agents
// ============================================================

const SAFAK_RAW: readonly RawAgentData[] = [
  // ── Founders (s01 = Dr. Orion Vale — CRITICAL PROTECTED)
  { agentId:'s01', name:'Orion Vale',              occupation:'Baş Bilim İnsanı',      location:'orion_lab',   traits:['analitik','meraklı','bağımsız','stratejik'], publicGoalDesc:'Kasabalar arası bilimsel köprü kurmak', privateGoalDesc:'Hem ASER hem ŞAFAK\'ta araştırma tekeli elde etmek', backstory:'İki kasabada da saygın bilim insanı. Kökenli belirsiz, bilgisi sınırsız.', isProtectedFounder:true, age:48 },
  { agentId:'s02', name:'Zeynep Arslan',          occupation:'Güvenlik Komutanı',     location:'karakol_sf',  traits:['disiplinli','kararlı','sert'],                publicGoalDesc:'ŞAFAK güvenliğini mutlak koruma altına almak', privateGoalDesc:'Askeri kontrolü sivil yönetimin üstüne çıkarmak', backstory:'Güvenlik konseyinin demir eli.', age:45 },
  { agentId:'s03', name:'Murat Demir',            occupation:'İstihbarat Direktörü',  location:'kriz',        traits:['gizlici','hesaplı','analitik'],               publicGoalDesc:'ŞAFAK güvenlik bilgi akışını yönetmek', privateGoalDesc:'Her fraksiyonda ajan bulundurmak', backstory:'İstihbarat ağlarını seven gölge direktörü.', age:52 },
  { agentId:'s04', name:'Kaya Bulut',             occupation:'Baş Mühendis',          location:'atolye_sf',   traits:['analitik','geleneksel','güvenilir'],           publicGoalDesc:'Sanayi altyapısını modernleştirmek', privateGoalDesc:'Robotik otomasyona karşı insan denetimini korumak', backstory:'Sanayi mühendislerinin deneyimli başı.', age:55 },
  { agentId:'s05', name:'Selim Orhan',            occupation:'Robotik Direktörü',     location:'prototip',    traits:['yenilikçi','kararlı','hırslı'],               publicGoalDesc:'ŞAFAK robot üretimini zirveye taşımak', privateGoalDesc:'Kaya Bulut\'un konumunu devralmak', backstory:'Prototip atölyesinin parlak direktörü.', age:42 },
  { agentId:'s06', name:'Nuri Çınar',             occupation:'Liman Direktörü',       location:'liman',       traits:['karizmatik','stratejik','pragmatik'],         publicGoalDesc:'Liman kapasitesini üç katına çıkarmak', privateGoalDesc:'Liman bölgesini yarı özerk ticaret merkezine dönüştürmek', backstory:'Liman lojistiğinin kurnaz direktörü.', age:50 },
  { agentId:'s07', name:'Selin Kaya',             occupation:'Enerji Araştırmacısı',  location:'arastirma',   traits:['analitik','sistematik'],                      publicGoalDesc:'Temiz enerji altyapısı kurmak', privateGoalDesc:'Orion Vale\'nin enerji teknolojilerini sahiplenmek', backstory:'Enerji fizikçisi; sabırlı ve sistematik.', age:38 },
  { agentId:'s08', name:'Tarık Yılmaz',           occupation:'Belediye Başkanı',      location:'kriz',        traits:['pragmatik','empatik'],                        publicGoalDesc:'ŞAFAK\'ta sivil düzen ve refah', privateGoalDesc:'Askeri fraksiyonlardan bağımsız kalmak', backstory:'ŞAFAK\'ın sivil belediye başkanı; baskı altında.', age:51 },
  { agentId:'s09', name:'Berk Salman',            occupation:'Deniz Komutanı',        location:'nakliye',     traits:['güvenilir','disiplinli','kararlı'],           publicGoalDesc:'Deniz güvenliğini ve liman düzenini sağlamak', privateGoalDesc:'ŞAFAK\'ı korumak', backstory:'Onurlu amiral; göreve adanmış.', age:82 },
  { agentId:'s10', name:'Elif Avcı',              occupation:'Veri Bilimci',          location:'veri',        traits:['analitik','titiz','bağımsız'],                publicGoalDesc:'ŞAFAK\'ın veri altyapısını güçlendirmek', privateGoalDesc:'Orion Vale\'nin sırlarını çözümlemek', backstory:'Veri merkezinin sessiz analisti.', age:35 },
  // ── Extended ŞAFAK population (s11-s70)
  { agentId:'s11', name:'Leyla Demir',            occupation:'Deniz Subayı',          location:'nakliye',     traits:['disiplinli','güvenilir'],         publicGoalDesc:'Nakliye güvenliğini artırmak',             privateGoalDesc:'Deniz filosunu genişletmek',              backstory:'Nakliye protokolünü denetleyen kaptan.' },
  { agentId:'s12', name:'Ahmet Kılıç',             occupation:'Biyokimyacı',           location:'arastirma',   traits:['analitik','titiz','meraklı'],      publicGoalDesc:'Yeni bileşim formülü tescil ettirmek',     privateGoalDesc:'Uluslararası yayın çıkarmak',             backstory:'Protein sentezi deneyleri yapan biyokimyacı.' },
  { agentId:'s13', name:'Seda Acar',               occupation:'Fabrika Mühendisi',     location:'fabrika',     traits:['pragmatik','analitik'],            publicGoalDesc:'Üretim verimliliğini artırmak',            privateGoalDesc:'Akıllı fabrika modeline geçişi sağlamak', backstory:'Üretim hattını optimize eden mühendis.' },
  { agentId:'s14', name:'Ali Çetin',              occupation:'Ordu Subayı',           location:'karakol_sf',  traits:['disiplinli','kararlı'],            publicGoalDesc:'Bölge güvenliğini artırmak',               privateGoalDesc:'Konsey içinde üst rütbeye yükselmek',     backstory:'Karakol devriye subayı; kurallara bağlı.' },
  { agentId:'s15', name:'Elif Bozkurt',            occupation:'Veri Analisti',         location:'veri',        traits:['analitik','titiz'],                publicGoalDesc:'Veri pipeline\'ı iyileştirmek',            privateGoalDesc:'AI destekli kasaba yönetim sistemi',      backstory:'Büyük veri analistinin dikkatli asistanı.' },
  { agentId:'s16', name:'Turgay Arslan',           occupation:'Liman Operatörü',       location:'liman',       traits:['güvenilir','pragmatik'],           publicGoalDesc:'Liman yükleme kapasitesini artırmak',      privateGoalDesc:'Liman şefi olmak',                        backstory:'Konteyner yükleme uzmanı.' },
  { agentId:'s17', name:'Şule Yılmaz',             occupation:'Konut Yöneticisi',      location:'konut',       traits:['empatik','titiz'],                 publicGoalDesc:'Konut bekleyenler listesini kısaltmak',    privateGoalDesc:'Sürdürülebilir konut modeli oluşturmak',  backstory:'Konut tahsisini koordine eden yönetici.' },
  { agentId:'s18', name:'Özkan Demir',             occupation:'Güvenlik Analisti',     location:'kriz',        traits:['analitik','ihtiyatlı'],            publicGoalDesc:'Güvenlik açıklarını kapatmak',             privateGoalDesc:'Dijital savunma mimarisi oluşturmak',     backstory:'Siber güvenlik protokolü hazırlayan analist.' },
  { agentId:'s19', name:'Pelin Çınar',             occupation:'Ticaret Koordinatörü',  location:'ticaret',     traits:['titiz','pragmatik'],               publicGoalDesc:'Depo verimliliğini artırmak',              privateGoalDesc:'Ticaret koordinasyonunda uzman olmak',    backstory:'Depo envanterini titizlikle yöneten koordinatör.' },
  { agentId:'s20', name:'Serhan Bozkurt',          occupation:'Enerji Teknisyeni',     location:'enerji',      traits:['güvenilir','analitik'],            publicGoalDesc:'Enerji verimini artırmak',                 privateGoalDesc:'Yenilenebilir enerji uzmanı olmak',       backstory:'Enerji tesisi bakım teknisyeni.' },
  { agentId:'s21', name:'Canan Kaya',              occupation:'Sosyal Hizmet Uzmanı',  location:'sosyal',      traits:['empatik','kararlı'],               publicGoalDesc:'Sosyal destek ağını genişletmek',          privateGoalDesc:'Toplumsal refah merkezini kurmak',        backstory:'Sosyal destek programlarını koordine eden uzman.' },
  { agentId:'s22', name:'Faruk Koç',               occupation:'Robot Teknisyeni',      location:'prototip',    traits:['meraklı','analitik'],              publicGoalDesc:'İlk tam otomatik prototip testi',          privateGoalDesc:'Baş robot tasarımcısı olmak',             backstory:'Robot prototiplerini test eden genç teknisyen.' },
  { agentId:'s23', name:'Nilüfer Arslan',          occupation:'Kimya Mühendisi',       location:'arastirma',   traits:['analitik','yaratıcı'],             publicGoalDesc:'Patent başvurusu tamamlamak',              privateGoalDesc:'Malzeme bilimi alanında öncü olmak',      backstory:'Yeni malzeme sentezi araştıran kimya mühendisi.' },
  { agentId:'s24', name:'Cumhur Yıldız',           occupation:'Liman Kaptanı',         location:'liman',       traits:['güvenilir','kararlı'],             publicGoalDesc:'Sefer planını optimize etmek',             privateGoalDesc:'Deniz kargo kapasitesini iki katına çıkarmak',backstory:'Deneyimli filo yöneticisi.' },
  { agentId:'s25', name:'Meseret Güzel',           occupation:'Uluslararası İlişkiler',location:'kriz',        traits:['analitik','empatik'],              publicGoalDesc:'ASER-ŞAFAK diplomatik kanalını açmak',     privateGoalDesc:'Kasabalar arası resmi anlaşma imzalatmak',backstory:'Diplomatik iletişim koordinatörü.' },
  { agentId:'s26', name:'İbrahim Karaman',         occupation:'Sanayi Kontrolörü',     location:'fabrika',     traits:['titiz','güvenilir'],               publicGoalDesc:'Fabrikada sıfır hata performansı',         privateGoalDesc:'Kalite güvence sistemini kurmak',         backstory:'Üretim kalite denetimini yapan kontrolör.' },
  { agentId:'s27', name:'Türkan Salman',           occupation:'Deniz Biyologu',        location:'arastirma',   traits:['meraklı','empatik'],               publicGoalDesc:'Deniz ekosistemi haritası çıkarmak',       privateGoalDesc:'Çevre koruma programı oluşturmak',        backstory:'Liman çevresinde ekosistem araştıran biyolog.' },
  { agentId:'s28', name:'Ercan Toprak',            occupation:'Güvenlik Muhbiri',      location:'karakol_sf',  traits:['ihtiyatlı','stratejik'],           publicGoalDesc:'Güvende kalmak',                           privateGoalDesc:'Bu oyunu kazanarak emekliye ayrılmak',    backstory:'Gergin muhbir; çift taraflı oynar.' },
  { agentId:'s29', name:'Çiçek Orhan',             occupation:'Sağlık Görevlisi',      location:'acil',        traits:['pragmatik','kararlı'],              publicGoalDesc:'Acil müdahale ekibini güçlendirmek',      privateGoalDesc:'Model acil sağlık sistemi kurmak',        backstory:'Acil durum müdahale uzmanı.' },
  { agentId:'s30', name:'Kerem Çelik',             occupation:'Enerji Araştırmacısı',  location:'arastirma',   traits:['meraklı','analitik'],              publicGoalDesc:'Güneş paneli verimliliğini ölçmek',        privateGoalDesc:'Sıfır karbon enerji modeli geliştirmek',  backstory:'Güneş enerjisi verimliliği analizi yapan araştırmacı.' },
  { agentId:'s31', name:'Semra Bulut',             occupation:'Küçük İşletme Sahibi', location:'kucuk_isletme',traits:['pragmatik','kararlı'],             publicGoalDesc:'Müşteri tabanını büyütmek',                privateGoalDesc:'Küçük işletme ekosistemini güçlendirmek', backstory:'Girişimci küçük işletme sahibi.' },
  { agentId:'s32', name:'Tolga Şen',               occupation:'Nakliye Şoförü',        location:'nakliye',     traits:['güvenilir'],                       publicGoalDesc:'Güzergah haritasını iyileştirmek',         privateGoalDesc:'Nakliye kooperatifi kurmak',              backstory:'Liman-şehir güzergahında çalışan şoför.' },
  { agentId:'s33', name:'Aylin Kara',              occupation:'Konut Tasarımcısı',     location:'konut',       traits:['yaratıcı','meraklı'],              publicGoalDesc:'Sürdürülebilir konut tasarımı tamamlamak', privateGoalDesc:'Yeşil mimari standardını belirlemek',     backstory:'Yeşil mimari uygulayan tasarımcı.' },
  { agentId:'s34', name:'Ufuk Yıldırım',           occupation:'Robot Programcısı',     location:'prototip',    traits:['analitik','meraklı'],              publicGoalDesc:'Algoritma optimizasyonunu bitirmek',       privateGoalDesc:'Yapay zeka laboratuvarı kurmak',          backstory:'Otonom hareket algoritması yazan programcı.' },
  { agentId:'s35', name:'Güneş Arslan',            occupation:'Sivil Savunma Uzmanı',  location:'acil',        traits:['analitik','güvenilir'],            publicGoalDesc:'Kasaba afet planını güncellemek',          privateGoalDesc:'En hazırlıklı kasabayı oluşturmak',       backstory:'Afet müdahale senaryoları geliştiren uzman.' },
  { agentId:'s36', name:'Sevda Öz',                occupation:'Muhasebeci',            location:'ticaret',     traits:['titiz','güvenilir'],               publicGoalDesc:'Mali raporları temizlemek',                privateGoalDesc:'Liman muhasebe sistemini dijitalleştirmek',backstory:'Depo ticaret kayıtlarını inceleyen muhasebeci.' },
  { agentId:'s37', name:'Hüseyin Demir',           occupation:'Elektrik Teknisyeni',   location:'enerji',      traits:['güvenilir','titiz'],               publicGoalDesc:'Kesintisiz enerji dağıtımını sağlamak',    privateGoalDesc:'Enerji altyapısını modernize etmek',      backstory:'Trafo bakım uzmanı.' },
  { agentId:'s38', name:'Işıl Çınar',              occupation:'Küçük İşletme Danışmanı',location:'kucuk_isletme',traits:['empatik','güvenilir'],           publicGoalDesc:'10 yeni işletme açılışını desteklemek',    privateGoalDesc:'Güçlü girişimcilik ekosistemi kurmak',    backstory:'Yeni girişimcilere danışmanlık veren uzman.' },
  { agentId:'s39', name:'Burhan Kılıç',            occupation:'Fabrika Operatörü',     location:'fabrika',     traits:['güvenilir'],                       publicGoalDesc:'Makineleri çalışır tutmak',                privateGoalDesc:'Bölüm şefine terfi etmek',                backstory:'Rutin bakım yapan fabrika operatörü.' },
  { agentId:'s40', name:'Nermin Çelik',            occupation:'Hemşire',               location:'acil',        traits:['empatik','kararlı'],               publicGoalDesc:'Acil müdahale sürelerini kısaltmak',       privateGoalDesc:'Baş hemşire olmak',                       backstory:'Acil vakaya hızla müdahale eden hemşire.' },
  { agentId:'s41', name:'Murat Yıldız',            occupation:'Araştırma Asistanı',    location:'arastirma',   traits:['meraklı','güvenilir'],             publicGoalDesc:'Doktora programına girmek',                privateGoalDesc:'Bağımsız araştırmacı olmak',              backstory:'Deney verilerini işleyen genç asistan.' },
  { agentId:'s42', name:'Suzan Polat',             occupation:'Çevre Uzmanı',          location:'arastirma',   traits:['kararlı','meraklı'],               publicGoalDesc:'Hava kirlilik haritası yayınlamak',        privateGoalDesc:'Çevre koruma yasası geliştirmek',         backstory:'Hava kalitesi ölçümleri yapan çevreci uzman.' },
  { agentId:'s43', name:'Bahadır Koç',             occupation:'Silah Bakımcısı',       location:'karakol_sf',  traits:['disiplinli','titiz'],              publicGoalDesc:'Silah deposu güvenliğini artırmak',        privateGoalDesc:'Teknik destek şefi olmak',                backstory:'Silah bakım prosedürlerini titizlikle uygulayan.', age:81 },
  { agentId:'s44', name:'Dilek Salman',            occupation:'Sosyal Medya Koordinatörü',location:'sosyal',   traits:['meraklı','pragmatik'],             publicGoalDesc:'Kasaba bilgi akışını dijitalleştirmek',    privateGoalDesc:'Şeffaflık modelini hayata geçirmek',      backstory:'Kasaba iletişim stratejisi geliştiren koordinatör.' },
  { agentId:'s45', name:'Meryem Güneş',            occupation:'Arşivci',               location:'veri',        traits:['titiz','güvenilir'],               publicGoalDesc:'Veri kurtarma kapasitesini artırmak',      privateGoalDesc:'Uluslararası standarda dijital arşiv',    backstory:'Tarihi veri yedekleme uzmanı.' },
  { agentId:'s46', name:'Zeki Demir',              occupation:'Limanbaşı Yardımcısı',  location:'liman',       traits:['güvenilir','pragmatik'],           publicGoalDesc:'Gemi kalkış gecikmelerini azaltmak',       privateGoalDesc:'Limanbaşı olmak',                         backstory:'Gemi kalkış işlemlerini koordine eden yardımcı.' },
  { agentId:'s47', name:'Tuba Kara',               occupation:'Robotik Asistanı',      location:'prototip',    traits:['meraklı','güvenilir'],             publicGoalDesc:'Robot kalibrasyonu uzmanı olmak',          privateGoalDesc:'Robotik mühendislik kariyeri yapmak',     backstory:'Robot montaj süreçlerini destekleyen asistan.' },
  { agentId:'s48', name:'Cemalettin Yıldız',       occupation:'Fabrika Güvenlik Şefi', location:'fabrika',     traits:['disiplinli','titiz'],              publicGoalDesc:'Sıfır kaza performansı',                   privateGoalDesc:'İş güvenliği el kitabı yazmak',           backstory:'Fabrikada güvenlik açıklarını kapatan şef.' },
  { agentId:'s49', name:'Nigar Çetin',             occupation:'Enerji Ekonomisti',     location:'arastirma',   traits:['analitik','stratejik'],            publicGoalDesc:'Enerji bütçesi optimizasyonu tamamlamak',  privateGoalDesc:'Enerji bağımsızlığını sağlamak',          backstory:'Enerji maliyet-fayda analizi yapan ekonomist.' },
  { agentId:'s50', name:'Volkan Şen',              occupation:'Güvenlik Görevlisi',    location:'karakol_sf',  traits:['disiplinli','güvenilir'],          publicGoalDesc:'Güvenlik sertifikası almak',               privateGoalDesc:'Konsey içinde uzman olmak',               backstory:'Güvenlik devriyesi yürüten görevli.' },
  { agentId:'s51', name:'Remziye Bulut',           occupation:'Küçük İşletme Sahibi', location:'kucuk_isletme',traits:['yaratıcı','bağımsız'],             publicGoalDesc:'Çevrimiçi satış kanalı açmak',             privateGoalDesc:'Küçük işletmeler bölgesinde lider olmak', backstory:'El yapımı ürün siparişleri hazırlayan sahibi.' },
  { agentId:'s52', name:'Farida Yılmaz',           occupation:'Çevirmen',              location:'kriz',        traits:['güvenilir','analitik'],            publicGoalDesc:'Resmi belgelerin çevirilerini tamamlamak', privateGoalDesc:'Dil engeli olmadan anlaşmaları kolaylaştırmak',backstory:'Kasabalar arası belgeleri çeviren uzman.' },
  { agentId:'s53', name:'Alper Kılıç',             occupation:'Veri Güvenlik Uzmanı',  location:'veri',        traits:['analitik','ihtiyatlı'],            publicGoalDesc:'Veri ihlali risklerini sıfıra indirmek',   privateGoalDesc:'Dijital güvenlik standardı oluşturmak',   backstory:'Veri güvenliği protokolü güncelleyen uzman.' },
  { agentId:'s54', name:'Hediye Arslan',           occupation:'Konut Bakım Görevlisi', location:'konut',       traits:['güvenilir'],                       publicGoalDesc:'Tüm bakım görevlerini bitirmek',           privateGoalDesc:'Aile için daha iyi yaşam koşulları',      backstory:'Konut bakım listesini titizlikle dolduran görevli.' },
  { agentId:'s55', name:'Doğan Özer',              occupation:'Lojistik Plancısı',     location:'nakliye',     traits:['analitik','stratejik'],            publicGoalDesc:'Nakliye maliyetlerini düşürmek',           privateGoalDesc:'Tam dijital lojistik yönetimi',           backstory:'Optimum nakliye güzergahları planlayan uzman.' },
  { agentId:'s56', name:'Gülşen Demir',            occupation:'Sosyal Medya Yöneticisi',location:'sosyal',     traits:['sıcak','meraklı'],                 publicGoalDesc:'Kasaba takipçi kitlesini büyütmek',        privateGoalDesc:'Dijital şeffaflık modelini uygulamak',    backstory:'Kasaba duyurularını paylaşan genç yönetici.' },
  { agentId:'s57', name:'Musa Koç',                occupation:'Sanayi Atölyesi Ustası',location:'atolye_sf',   traits:['güvenilir','geleneksel'],          publicGoalDesc:'Çırak yetiştirmek',                        privateGoalDesc:'Usta-çırak geleneğini yaşatmak',          backstory:'Metal işleme atölyesinin deneyimli ustası.', age:83 },
  { agentId:'s58', name:'Özge Şahin',              occupation:'Halk Sağlığı Uzmanı',   location:'acil',        traits:['empatik','kararlı'],               publicGoalDesc:'Toplum sağlığı tarama kampanyası planlamak',privateGoalDesc:'Halk sağlığı merkezini genişletmek',      backstory:'Toplum odaklı sağlık uzmanı.' },
  { agentId:'s59', name:'Cenk Arslan',             occupation:'Liman Mühendisi',       location:'liman',       traits:['analitik','pragmatik'],            publicGoalDesc:'Liman rıhtımını güçlendirmek',             privateGoalDesc:'En modern liman tesisine dönüştürmek',    backstory:'Liman altyapı iyileştirme projesinde çalışan mühendis.' },
  { agentId:'s60', name:'Şebnem Yıldız',           occupation:'Enerji Mimarı',         location:'enerji',      traits:['yaratıcı','analitik'],             publicGoalDesc:'Güneş-rüzgar hibrit sistemi tasarlamak',   privateGoalDesc:'Yenilenebilir enerji modeli kasaba olmak', backstory:'Sürdürülebilir enerji mimarı.' },
  { agentId:'s61', name:'Cennet Kaya',             occupation:'Arabulucu',             location:'kriz',        traits:['empatik','analitik'],              publicGoalDesc:'Mevcut anlaşmazlıkları çözmek',            privateGoalDesc:'Kalıcı arabuluculuk mekanizması kurmak',  backstory:'Dengeli ve diplomatik arabulucu.' },
  { agentId:'s62', name:'Fuat Güneş',              occupation:'Fabrika Elektrik Ustası',location:'atolye_sf',  traits:['güvenilir','titiz'],               publicGoalDesc:'Enerji tasarruflu sistem kurmak',          privateGoalDesc:'Emeklilik öncesi atölyeyi modernize etmek',backstory:'Sanayi elektrik sistemleri bakım uzmanı.', age:80 },
  { agentId:'s63', name:'Işık Demir',              occupation:'Nakliye Koordinatörü',  location:'nakliye',     traits:['titiz','analitik'],                publicGoalDesc:'Kargo izleme sistemini geliştirmek',       privateGoalDesc:'Akıllı lojistik yönetim platformu',       backstory:'Kargo takip sistemini güncelleyen koordinatör.' },
  { agentId:'s64', name:'Nazan Polat',             occupation:'Konut Asistanı',        location:'konut',       traits:['güvenilir','empatik'],             publicGoalDesc:'Konut başvuru listesini kısaltmak',        privateGoalDesc:'Konut yöneticisi olmak',                   backstory:'Konut başvurularını inceleyen asistan.' },
  { agentId:'s65', name:'Orhan Çelik',             occupation:'Güvenlik Operatörü',    location:'kriz',        traits:['disiplinli','güvenilir'],          publicGoalDesc:'Kriz müdahale süresini iyileştirmek',      privateGoalDesc:'Operasyon merkezi şefi olmak',            backstory:'Kriz izleme sistemini denetleyen operatör.' },
  { agentId:'s66', name:'Berna Yıldız',            occupation:'Prototip Test Mühendisi',location:'prototip',   traits:['analitik','titiz'],                publicGoalDesc:'Test protokolünü standartlaştırmak',       privateGoalDesc:'Robotik test merkezi kurmak',             backstory:'Yeni nesil prototip testleri yapan mühendis.' },
  { agentId:'s67', name:'Mazlum Arslan',           occupation:'Küçük Çiftçi',          location:'kucuk_isletme',traits:['güvenilir','bağımsız'],            publicGoalDesc:'Bu sezon hasadını korumak',                privateGoalDesc:'Tarım arazisini büyütmek',                backstory:'Küçük tarla işlerini bağımsızca yürüten çiftçi.' },
  { agentId:'s68', name:'Piraye Güneş',            occupation:'Sosyal Hizmet Gönüllüsü',location:'sosyal',    traits:['empatik','meraklı'],               publicGoalDesc:'Gönüllü ağını büyütmek',                   privateGoalDesc:'Sosyal hizmet alanında kariyer yapmak',   backstory:'Yaşlı bakım programında gönüllü çalışan genç.' },
  { agentId:'s69', name:'Ercüment Kara',           occupation:'Araştırmacı',           location:'arastirma',   traits:['meraklı','analitik'],              publicGoalDesc:'Karşılaştırmalı analiz raporu bitirmek',   privateGoalDesc:'Kasabalar arası akademik iş birliği kurmak',backstory:'Kasabalar arası karşılaştırmalı araştırma yürüten.' },
  { agentId:'s70', name:'Serpil Çelik',            occupation:'Veri Koordinatörü',     location:'veri',        traits:['titiz','güvenilir'],               publicGoalDesc:'Veri entegrasyon projesini tamamlamak',    privateGoalDesc:'ŞAFAK veri yönetim mimarisini oluşturmak',backstory:'Veri akış raporları derleyen koordinatör.' },
  // ── Specialist Hacker Network (P19B) — 3 ŞAFAK specialists
  { agentId:'s71', name:'Keiran Maddox',           occupation:'Siber Güvenlik Uzmanı', location:'orion_lab',   traits:['analitik','ihtiyatlı','bağımsız'],  publicGoalDesc:'ŞAFAK dijital güvenlik açıklarını kapatmak',privateGoalDesc:'Perde\'nin iletişim ağındaki gizli arka kapıları haritalandırmak',backstory:'Eski askeri müteahhitten bağımsız beyaz şapkaya dönüşen uzman. Orion Vale ile güvenlik denetimleri yürütüyor. "Cipher" takma adıyla tanınıyor. Perde\'nin ağını tehdit ediyor.', age:34 },
  { agentId:'s72', name:'Yuki Tanaka',             occupation:'Endüstriyel Sistemler Analisti',location:'atolye_sf',traits:['analitik','sistematik','meraklı'], publicGoalDesc:'ŞAFAK endüstriyel kontrol sistemlerini optimize etmek',privateGoalDesc:'Enerji şebekesindeki sabotaj izlerini tespit etmek',backstory:'Ortaklık programıyla gelen mübadele mühendisi. Selin Kaya ile ortak çalışıyor. Şüpheli "kazalar"ı araştırıyor; robotik fraksiyonuyla veri erişim çatışması yaşıyor.', age:29 },
  { agentId:'s73', name:'Reza Taheri',             occupation:'Adli Bilişim Uzmanı',   location:'kriz',        traits:['stratejik','gizlici','analitik'],   publicGoalDesc:'Güvenlik konseyine dijital adli destek sağlamak',privateGoalDesc:'Her iki kasabayı kapsayan özel istihbarat ağı kurmak',backstory:'Belirsiz geçmişli eski istihbarat analisti. Güvenlik konseyi ile çalışıyor ama tam güven duyulmuyor. Perde kısmi iş birliği sağladı; Fener onu izliyor.', age:41 },
  // P23 (2026-11-30): Eğitim Mahallesi — öğretmen, kütüphaneci, öğrenciler (11–15 yaş: sahnelere çağrılmaz, okula gider)
  { agentId:'s74', name:'Nesrin Aydemir',          occupation:'Türkçe Öğretmeni',      location:'okul_sf',     traits:['empatik','metodolojik','meraklı'],   publicGoalDesc:'Kasabanın çocuklarına okumayı sevdirmek', privateGoalDesc:'Okula yeni bir kütüphane salonu kazandırmak', backstory:'Yıllardır ŞAFAK okulunda Türkçe öğretmeni; derste hikâye okutup özetletir.', age:41 },
  { agentId:'s75', name:'Halil Ergin',             occupation:'Kütüphaneci',           location:'kutuphane_sf',traits:['titiz','sıcak','meraklı'],          publicGoalDesc:'Kütüphaneyi herkesin uğradığı bir yer yapmak', privateGoalDesc:'Eski el yazmalarını korumaya almak', backstory:'Kasaba kütüphanesinin sessiz ama hevesli bekçisi; hafta sonu okuma kulübünü toplar.', age:56 },
  { agentId:'s76', name:'Ece Yalçın',              occupation:'Öğrenci',               location:'okul_sf',     traits:['meraklı','titiz'],                   publicGoalDesc:'Sınıfın en iyi özetini yazmak', privateGoalDesc:'Öğretmeni gibi yazar olmak', backstory:'Kitap kurdu bir öğrenci.', age:13 },
  { agentId:'s77', name:'Mert Kılınç',             occupation:'Öğrenci',               location:'okul_sf',     traits:['cesur','fırsatçı'],                  publicGoalDesc:'Okul takımına girmek', privateGoalDesc:'Ödevleri en az emekle geçiştirmek', backstory:'Futbola düşkün, derslerde aceleci.', age:14 },
  { agentId:'s78', name:'Zehra Polat',             occupation:'Öğrenci',               location:'okul_sf',     traits:['sistematik','sadık'],                publicGoalDesc:'Notlarını yükseltmek', privateGoalDesc:'Burs kazanmak', backstory:'Çalışkan ve düzenli bir öğrenci.', age:12 },
  { agentId:'s79', name:'Can Özdemir',             occupation:'Öğrenci',               location:'okul_sf',     traits:['yaratıcı','bağımsız'],               publicGoalDesc:'Kendi hikâyesini yazmak', privateGoalDesc:'Gizlice bir çizgi roman çizmek', backstory:'Hayal gücü geniş ama dalgın.', age:13 },
  { agentId:'s80', name:'Elif Şahin',              occupation:'Öğrenci',               location:'okul_sf',     traits:['hesaplı','sempatik'],                publicGoalDesc:'Sınıf başkanı olmak', privateGoalDesc:'Öğretmenin gözdesi olmak', backstory:'Sevilen, sözü dinlenen bir öğrenci.', age:14 },
  { agentId:'s81', name:'Yusuf Aksoy',             occupation:'Öğrenci',               location:'okul_sf',     traits:['temkinli','güvenilir'],              publicGoalDesc:'Matematikte birinci olmak', privateGoalDesc:'Babasının dükkânını devralmak', backstory:'Sessiz, sayılarla arası iyi.', age:15 },
  { agentId:'s82', name:'Derya Kurt',              occupation:'Öğrenci',               location:'okul_sf',     traits:['endişeli','empatik'],                publicGoalDesc:'Sınavlarda heyecanını yenmek', privateGoalDesc:'Tiyatro kulübüne katılmak', backstory:'Duygusal, arkadaşlarına düşkün.', age:11 },
  { agentId:'s84', name:'Sema Erdem',              occupation:'Hâkim',                 location:'adliye_sf',   traits:['titiz','güvenilir','temkinli'],      publicGoalDesc:'Kasaba yasalarını herkese eşit uygulamak', privateGoalDesc:'Yasaları sadeleştiren bir kurul kurmak', backstory:'Kasabanın tek hâkimi; kararını yasa metnine ve ifadelere dayandırır.', age:52 },
  { agentId:'s85', name:'Kemal Uslu',              occupation:'Matematik Öğretmeni',   location:'okul_sf',     traits:['analitik','sabırlı','sistematik'],   publicGoalDesc:'Matematiği günlük hayatla öğretmek', privateGoalDesc:'Okulda bir hesap kulübü kurmak', backstory:'Problemlerini pazardaki gerçek alışverişten seçen öğretmen.', age:47 },
  { agentId:'s83', name:'Barış Toprak',            occupation:'Öğrenci',               location:'okul_sf',     traits:['gizlici','pragmatik'],               publicGoalDesc:'Derslerden geçmek', privateGoalDesc:'Başkasının ödevini kopyalamak', backstory:'Az konuşan, kestirme yolları seven bir öğrenci.', age:15 },
];

/** Build all 70 ŞAFAK AgentEntries from raw data. */
export function buildSafakAgents(clock: PhaseClock): readonly AgentEntry[] {
  // P25: 103 yeni kasabalı (belirlenimci üretici; Orion'un ajan alanlarına uygun meslekler)
  return [...SAFAK_RAW, ...extraAgents()].map(r => buildAgentEntry(r, clock));
}
