import { District } from '../domain/district.js';
import { LocationId } from '../domain/types.js';

/**
 * Mekânların Türkçe görünen adları — tek kaynak (2026-11-29).
 * Önceden arayüzün dört ayrı yerinde İngilizce kopyalar vardı ("Town Hall") ve ŞAFAK/ASER'in kendi
 * mekânları (karakol_sf, liman, okul...) hiç adlandırılmamıştı.
 */
export const LOCATION_NAMES_TR: Readonly<Record<string, string>> = Object.freeze({
  // ŞAFAK
  karakol_sf: 'Karakol',
  kriz: 'Kriz Merkezi',
  acil: 'Acil Durum Merkezi',
  atolye_sf: 'Atölye',
  fabrika: 'Fabrika',
  enerji: 'Enerji Santrali',
  prototip: 'Prototip Atölyesi',
  liman: 'Liman',
  ticaret: 'Ticaret Merkezi',
  nakliye: 'Nakliye Deposu',
  orion_lab: 'Orion Laboratuvarı',
  arastirma: 'Araştırma Enstitüsü',
  veri: 'Veri Merkezi',
  konut: 'Konut Bölgesi',
  sosyal: 'Sosyal Merkez',
  kucuk_isletme: 'Küçük İşletmeler',
  okul_sf: 'Okul',
  kutuphane_sf: 'Kütüphane',
  pazar_sf: 'Pazar',
  adliye_sf: 'Adliye',
  yazilim_evi: 'Yazılım Evi',
  kod_kulubu: 'Kod Kulübü',
  tasarim_studyo: 'Tasarım Stüdyosu',
  reklam_ajansi: 'Reklam Ajansı',
  yayinevi: 'Yayınevi',
  ceviri_burosu: 'Çeviri Bürosu',
  saglik_ocagi: 'Sağlık Ocağı',
  eczane: 'Eczane',
  finans_burosu: 'Finans Bürosu',
  borsa_sf: 'Kasaba Borsası',
  // Kasaba 2.0 (2026-12-03): yeni bölgeler, TV, postane
  turizm: 'Turizm Ofisi',
  savana_kapi: 'Savana Koruma Alanı',
  orman_evi: 'Yaşlı Orman',
  doga_kamp: 'Doğa Yolu Kampı',
  kale_muze: 'Kale ve Müze',
  tv: 'Kasaba TV',
  posta: 'Postane',
  oyun_sf: 'Oyun Kulübü',
  hukuk_burosu: 'Hukuk Bürosu',
  // ASER
  belediye: 'Belediye',
  adliye: 'Adliye',
  karakol: 'Karakol',
  park: 'Park',
  kafe: 'Kafe',
  pazar: 'Pazar',
  lonca: 'Lonca Binası',
  atolye: 'Atölye',
  gazete: 'Gazete',
  ciftlik: 'Çiftlik',
  degirmen: 'Değirmen',
  okul: 'Okul',
  kutuphane: 'Kütüphane',
  laboratuvar: 'Laboratuvar',
  hastane: 'Hastane',
  // Eski genel mekânlar (dünya verisi verilmeden kurulan simülasyonlar)
  'town-hall': 'Belediye',
  cafe: 'Kafe',
  market: 'Pazar',
  school: 'Okul',
  hospital: 'Hastane',
  workshop: 'Atölye',
  'newspaper-office': 'Gazete',
  laboratory: 'Laboratuvar',
});

export function locationNameTr(id: LocationId | string): string {
  return LOCATION_NAMES_TR[id as string] ?? (id as string);
}

/** Mahallelerin mekânları, sırayla (simülasyonun sahne yerleri) */
export function districtLocations(districts: readonly District[]): LocationId[] {
  return districts.flatMap((d) => [...d.locationIds]);
}

/** Sahne türü ve vakit adları (anlatım, olay akışı, tarih) */
export const SCENE_LABEL_TR: Readonly<Record<string, string>> = {
  Conversation: 'sohbet', Conflict: 'çatışma', Negotiation: 'pazarlık', CouncilMeeting: 'meclis toplantısı',
  ElectionDebate: 'seçim tartışması', SocialGathering: 'buluşma', Investigation: 'soruşturma',
  Announcement: 'duyuru', PrivateMeeting: 'özel görüşme', PublicEvent: 'halka açık etkinlik',
};

export const PHASE_LABEL_TR: Readonly<Record<string, string>> = {
  Morning: 'sabah', Afternoon: 'öğleden sonra', Evening: 'akşam', Night: 'gece',
};

export function sceneLabelTr(sceneType: string): string {
  return SCENE_LABEL_TR[sceneType] ?? sceneType;
}

export function townNameTr(townId: string): string {
  return townId === 'safak' ? 'ŞAFAK' : townId === 'aser' ? 'ASER' : townId;
}

