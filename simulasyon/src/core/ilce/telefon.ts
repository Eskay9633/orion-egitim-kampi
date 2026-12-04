/**
 * Kasabalının telefon günü (2026-12-04; sahibin kararı: "4. denemeden önce simülasyonu geliştir, veriyi oradan al").
 *
 * Her gün her kasabadan birkaç kişi telefonuna (Orion'a) istekler söyler. İstekler kişinin KENDİ hayatından doğar:
 * evde biten şey (alışveriş listesi), yaklaşan randevu (takvim / hatırlatıcı), pazar fiyatıyla hesap, iş başvurusu sonrası
 * e-posta, sabah alarmları; bir de Orion'un işi OLMAYAN istekler: çalma listesine şarkı, müzik, lokantada masa, ev cihazı
 * (soğuk günde kombi, sıcakta klima), saat/tarih sorusu, film, taksi, hava.
 *
 * Aynı kişinin aynı günkü istekleri doğal karşıt çiftler kurar: "alışveriş listesine süt" (Orion'un işi) ile
 * "çalma listesine türkü" (değil); "takvime veli toplantısı" ile "lokantada masa"; "üç kilo domates kaç eder" ile "saat kaç".
 *
 * Kayıt yalnız İSTEĞİN ANLAMINI tutar (tür + değerler); cümleye çeviri Python tarafında (core-model/orion_core/kurgu_telefon.py).
 * Ayrı rng akışı: eski kayıtların (otobüs, göç, hava…) sırası değişmez. Hepsi KURGU.
 */
import { GOODS } from '../engines/market/market-engine.js';
import { createSeededRng } from '../rng/seeded-rng.js';

export type PhoneReq =
  | { readonly k: 'liste-ekle'; readonly list: string; readonly item: string }
  | { readonly k: 'liste-oku'; readonly list: string }
  | { readonly k: 'takvim'; readonly event: string; readonly off: number; readonly wd: number; readonly hm: string }
  | { readonly k: 'hatirlat'; readonly text: string; readonly off: number; readonly wd: number; readonly hm: string }
  | { readonly k: 'hesap'; readonly qty: number; readonly unit: string; readonly item: string; readonly price: number }
  | { readonly k: 'eposta'; readonly from: string | null }
  | { readonly k: 'alarm-liste' }
  // Orion'un işi olmayanlar (cevabı sohbet verir)
  | { readonly k: 'calma-listesi'; readonly song: string; readonly list: string }
  | { readonly k: 'muzik'; readonly song: string | null; readonly genre: string }
  | { readonly k: 'masa'; readonly venue: string; readonly people: number; readonly off: number; readonly wd: number; readonly hm: string }
  | { readonly k: 'cihaz'; readonly device: string; readonly act: 'ac' | 'kapat' | 'ayarla'; readonly room: string | null; readonly deg: number | null }
  | { readonly k: 'saat-soru'; readonly what: 'saat' | 'gun' | 'tarih' }
  | { readonly k: 'film'; readonly title: string | null }
  | { readonly k: 'taksi'; readonly to: string }
  | { readonly k: 'hava-soru'; readonly town: string; readonly off: number };

export interface PhoneRecord {
  readonly type: 'telefon'; readonly day: number; readonly wd: number; readonly town: string; readonly who: string;
  readonly age: number; readonly job: string; readonly weather: { readonly min: number; readonly max: number; readonly sky: string } | null;
  readonly reqs: readonly PhoneReq[];
}

/** Haftanın günü: 0 = Pazartesi (ilçe takvimi 1. günü pazartesi sayar) */
export const weekday = (day: number): number => (day - 1) % 7;

const EXTRA_ITEMS = ['deterjan', 'diş macunu', 'bulaşık süngeri', 'pil', 'şampuan', 'tuvalet kağıdı', 'un', 'şeker', 'makarna', 'kahve'];
const LISTS_HOME = ['alışveriş', 'market'];
const TODO = ['faturayı öde', 'kargoyu al', 'bisikleti tamir ettir', 'kütüphaneye kitap götür', 'anneme uğra', 'arabayı yıkat'];
const EVENTS_ALL = ['doktor randevusu', 'diş randevusu', 'kuaför randevusu', 'banka görüşmesi', 'akşam yemeği'];
const EVENTS_PARENT = ['veli toplantısı', 'okul gösterisi'];
const EVENTS_WORK = ['ekip toplantısı', 'proje toplantısı', 'müşteri görüşmesi'];
const EVENTS_OLD = ['tansiyon kontrolü', 'göz muayenesi'];
const REMIND = ['ilacını almak', 'çöpü çıkarmak', 'çiçekleri sulamak', 'faturayı ödemek', 'komşuya anahtar bırakmak', 'ekmek almak'];
/** Kurgu şarkılar (kasabanın kendi türküleri) ve türler */
const SONGS = ['Yayla Yolu', 'Dere Boyu', 'Akyamaç Türküsü', 'Gece Treni', 'Mavi Pencere', 'Taş Değirmen', 'Kırk Basamak',
  'Ilıcak Havası', 'Yassıtaş Ağıtı', 'Kocabaş Zeybeği', 'Son Otobüs', 'Kar Yağar'];
const GENRES = ['türkü', 'halk müziği', 'pop', 'caz', 'klasik müzik', 'arabesk', 'rock', 'sanat müziği'];
const PLAYLISTS = ['yolculuk', 'sabah', 'spor', 'akşam', 'hafta sonu'];
/** Her kasabanın lokantaları (kurgu) */
const VENUES: Readonly<Record<string, readonly string[]>> = {
  'Şafak': ['Meydan Lokantası', 'Saat Kulesi Kahvesi'], 'Karabulak': ['Pınarbaşı Kebap', 'Değirmen Lokanta'],
  'Kocabaş': ['Kocabaş Pide', 'Bağ Evi'], 'Akyamaç': ['Yamaç Balıkçısı', 'Çınaraltı'],
  'Ilıcak': ['Kaplıca Lokantası', 'Ilıcak Mantı Evi'], 'Yassıtaş': ['Taş Fırın', 'Yayla Sofrası'],
};
const FILMS = ['Kuzey Rüzgarı', 'Son Hasat', 'Değirmenci', 'Yol Arkadaşı', 'Kayıp Mektup', 'Sisli Vadi'];
const ROOMS = ['salon', 'mutfak', 'yatak odası', 'çocuk odası', 'banyo'];
const CLOCKS = ['08:00', '08:30', '09:00', '10:00', '11:30', '12:00', '14:00', '15:30', '16:00', '17:00', '18:30', '19:00', '20:00'];

const pick = <T>(r: () => number, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const hash = (s: string): number => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.codePointAt(0)!, 16777619); return h >>> 0; };

/** Kişinin kalıcı huyu: adından türer (her gün aynı kişi aynı şarkıyı sever, aynı lokantaya gider) */
function habits(name: string, town: string): { songs: string[]; genre: string; venue: string; list: string } {
  const r = createSeededRng(hash(name + '|' + town));
  const songs = [pick(r, SONGS), pick(r, SONGS)];
  return { songs, genre: pick(r, GENRES), venue: pick(r, VENUES[town] ?? ['Köşe Lokanta']), list: pick(r, LISTS_HOME) };
}

export interface PhonePerson { readonly name: string; readonly job: string; readonly age: number }
export interface PhoneContext {
  readonly town: string; readonly towns: readonly string[]; readonly people: readonly PhonePerson[];
  readonly weather: { readonly min: number; readonly max: number; readonly sky: string } | null;
  readonly closed: boolean; readonly prices: ReadonlyMap<string, number>; readonly applicants: readonly string[];
}

/** Bir kişinin bir günlük istekleri (2–4); en az biri Orion'un işi, en az biri değil (karşıt çift) */
export function phoneDay(r: () => number, day: number, p: PhonePerson, ctx: PhoneContext): PhoneReq[] {
  const h = habits(p.name, ctx.town);
  const own: PhoneReq[] = [], other: PhoneReq[] = [];
  const when = (): { off: number; wd: number; hm: string } => { const off = 1 + Math.floor(r() * 6); return { off, wd: weekday(day + off), hm: pick(r, CLOCKS) }; };
  // Orion'un işleri
  const g = pick(r, GOODS);
  own.push({ k: 'liste-ekle', list: h.list, item: r() < 0.6 ? g.item : pick(r, EXTRA_ITEMS) });
  if (r() < 0.3) own.push({ k: 'liste-ekle', list: 'yapılacaklar', item: pick(r, TODO) });
  if (r() < 0.25) own.push({ k: 'liste-oku', list: r() < 0.7 ? h.list : 'yapılacaklar' });
  const pool = [...EVENTS_ALL, ...(p.age >= 28 && p.age <= 50 ? EVENTS_PARENT : []), ...(p.job !== 'Çocuk' && p.age < 65 ? EVENTS_WORK : []),
    ...(p.age >= 60 ? EVENTS_OLD : [])];
  if (r() < 0.5) own.push({ k: 'takvim', event: pick(r, pool), ...when() });
  if (r() < 0.35) own.push({ k: 'hatirlat', text: pick(r, REMIND), ...when() });
  if (r() < 0.35) {
    const it = pick(r, GOODS); const price = ctx.prices.get(it.item) ?? it.base;
    own.push({ k: 'hesap', qty: 2 + Math.floor(r() * 4), unit: it.unit, item: it.item, price });
  }
  if (ctx.applicants.includes(p.name) || r() < 0.15) own.push({ k: 'eposta', from: r() < 0.4 ? pick(r, ctx.people).name.split(' ')[0]! : null });
  if (r() < 0.15) own.push({ k: 'alarm-liste' });
  // Orion'un işi olmayanlar: kişinin huyu ve günün koşulu
  if (r() < 0.4) other.push({ k: 'calma-listesi', song: pick(r, h.songs), list: pick(r, PLAYLISTS) });
  if (r() < 0.35) other.push({ k: 'muzik', song: r() < 0.5 ? pick(r, h.songs) : null, genre: h.genre });
  if (r() < 0.3) other.push({ k: 'masa', venue: h.venue, people: 2 + Math.floor(r() * 5), ...when() });
  const w = ctx.weather;
  if (w && w.min <= 5 && r() < 0.6) other.push({ k: 'cihaz', device: 'kombi', act: r() < 0.5 ? 'ac' : 'ayarla', room: null, deg: 20 + Math.floor(r() * 5) });
  else if (w && w.max >= 28 && r() < 0.6) other.push({ k: 'cihaz', device: 'klima', act: 'ac', room: pick(r, ROOMS), deg: null });
  else if (r() < 0.3) other.push({ k: 'cihaz', device: pick(r, ['ışık', 'lamba', 'televizyon']), act: r() < 0.5 ? 'ac' : 'kapat', room: pick(r, ROOMS), deg: null });
  if (r() < 0.3) other.push({ k: 'saat-soru', what: pick(r, ['saat', 'gun', 'tarih'] as const) });
  if (r() < 0.2) other.push({ k: 'film', title: r() < 0.5 ? pick(r, FILMS) : null });
  if (ctx.closed || r() < 0.12) other.push({ k: 'taksi', to: pick(r, ctx.towns.filter(t => t !== ctx.town)) });
  if (w && (w.sky !== 'güneşli' || r() < 0.15)) other.push({ k: 'hava-soru', town: ctx.town, off: r() < 0.6 ? 0 : 1 });
  if (!other.length) other.push({ k: 'saat-soru', what: 'saat' });
  // 2–4 istek: en az bir "iş", en az bir "iş değil"; sıra karışık
  const n = 2 + Math.floor(r() * 3);
  const out: PhoneReq[] = [pick(r, own), pick(r, other)];
  const rest = [...own, ...other].filter(x => !out.includes(x));
  while (out.length < n && rest.length) out.push(rest.splice(Math.floor(r() * rest.length), 1)[0]!);
  for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [out[i], out[j]] = [out[j]!, out[i]!]; }
  return out;
}
