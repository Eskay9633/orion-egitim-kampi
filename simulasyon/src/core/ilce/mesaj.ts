/**
 * Kasaba WhatsApp'ı (2026-12-04; sahibin isteği: "Zoe'yi simülasyonda eğitmek istiyorum").
 *
 * Her gün her kasabadan birkaç kasabalının telefonuna mesaj düşer. Mesaj o günün ilçe olayından doğar: yol kapandı,
 * lig maçı, iş ilanı, hava, pazar; bir de gündelik olanlar: selam, teşekkür, davet, rica, borç, hastalık, fotoğraf,
 * uzun anlatım (arka arkaya birkaç mesaj). Kasabalının asistanı (Zoe) ne yapmalı? Kararı Python verir
 * (core-model/orion_core/kurgu_zoe.py); burada yalnız DURUM kaydedilir:
 *  - kişi sahibin listesinde mi (sahibin kararı 2026-12-04: Zoe yalnız seçilen kişilere bakar), grup mu
 *  - sahip bu konuşmada son 2 saatte yazmış mı (yazışıyorsa "müsait değilim" yalandır)
 *  - sahibin o günkü takvimi (davete takvimden cevap)
 *  - WhatsApp'ın özet satırı ("2 yeni mesaj") mesajların arasına karışmış mı (mesaj değildir)
 * Ayrı rng akışı: eski kayıtların sırası değişmez. Kişiler ve olaylar KURGU.
 */
import { weekday } from './telefon.js';

export type Rel = 'aile' | 'arkadas' | 'is' | 'komsu';
export type MsgKind = 'selam' | 'tesekkur' | 'davet' | 'haber-iyi' | 'haber-kotu' | 'bilgi-soru' | 'rica' | 'para' | 'saglik'
  | 'medya' | 'anlatim' | 'teyit' | 'gecikme' | 'ozet';
export type Val = string | number | null;
export interface MsgItem { readonly from: 'kisi' | 'sahip'; readonly k: MsgKind | 'sahip'; readonly v: Readonly<Record<string, Val>>; readonly min: number }
export interface Slot { readonly hm: string; readonly what: string }
export interface MesajRecord {
  readonly type: 'mesaj'; readonly day: number; readonly wd: number; readonly town: string;
  readonly owner: { readonly first: string; readonly age: number; readonly job: string };
  readonly contact: { readonly first: string; readonly rel: Rel; readonly listed: boolean; readonly group: boolean };
  /** Sahibin bugünkü ve yarınki takvimi (gün farkı → dolu saatler) */
  readonly busy: Readonly<Record<string, readonly Slot[]>>;
  readonly items: readonly MsgItem[];
}

export interface MesajContext {
  readonly town: string; readonly towns: readonly string[];
  readonly people: readonly { readonly name: string; readonly age: number; readonly job: string }[];
  readonly weather: { readonly min: number; readonly max: number; readonly sky: string } | null;
  readonly closed: string | null; readonly leagueWin: string | null; readonly jobAd: string | null;
  readonly departures: readonly string[];
}

const pick = <T>(r: () => number, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const CLOCKS = ['09:00', '10:30', '12:00', '13:30', '15:00', '17:30', '19:00', '20:00', '21:00'];
const AGENDA = ['doktor randevusu', 'iş toplantısı', 'veli toplantısı', 'pazar alışverişi', 'banka işi', 'kuaför', 'akşam yemeği'];
const PLACES = ['çay bahçesi', 'meydan', 'sahil', 'kahve', 'pide salonu', 'halı saha'];
const ACTIVITY = ['çay içmeye', 'maça', 'yürüyüşe', 'yemeğe', 'pazara'];
const ERRANDS = ['ekmek', 'süt', 'ilaç', 'gazete', 'pil'];
const MEDIA = ['fotoğraf', 'sesli mesaj', 'video'];
const PROJECTS = ['bahçeye sera kurdum', 'eski bisikleti boyadım', 'kelime kartı uygulaması yaptım', 'balkona raf yaptım', 'arıcılığa başladım'];
const ILLS = ['annem hastaneye kaldırıldı', 'babamın tansiyonu çıktı', 'ateşim var'];

/** Sahibin günlük takvimi: 0–2 dolu saat (bugün ve yarın) */
function agenda(r: () => number): Record<string, Slot[]> {
  const out: Record<string, Slot[]> = {};
  for (const off of [0, 1]) {
    const n = Math.floor(r() * 3);
    const s: Slot[] = [];
    for (let i = 0; i < n; i++) { const hm = pick(r, CLOCKS); if (!s.some(x => x.hm === hm)) s.push({ hm, what: pick(r, AGENDA) }); }
    out[String(off)] = s.sort((a, b) => a.hm.localeCompare(b.hm));
  }
  return out;
}

/** Bir kasabalının bir konuşması: 1–4 gelen mesaj; bazen önce sahibin kendi mesajı; bazen özet satırı karışır */
export function messageDay(r: () => number, day: number, ctx: MesajContext): MesajRecord | null {
  if (ctx.people.length < 2) return null;
  const owner = pick(r, ctx.people);
  const others = ctx.people.filter(p => p.name !== owner.name);
  const c = pick(r, others);
  const rel: Rel = pick(r, ['aile', 'arkadas', 'arkadas', 'is', 'komsu'] as const);
  const group = r() < 0.08;
  const listed = r() < 0.7;
  const items: MsgItem[] = [];
  // Sahip konuşmanın içinde mi: önceki mesajı kaç dakika önce (null: bugün yazmadı)
  const ownerAgo = r() < 0.35 ? 5 + Math.floor(r() * 100) : (r() < 0.3 ? 200 + Math.floor(r() * 600) : null);
  if (ownerAgo !== null) items.push({ from: 'sahip', k: 'sahip', v: { ago: ownerAgo }, min: -ownerAgo });
  // Günün olayından doğan mesajlar önce gelir
  const pool: MsgKind[] = ['selam', 'selam', 'tesekkur', 'davet', 'davet', 'rica', 'medya', 'anlatim', 'teyit', 'gecikme', 'para', 'saglik', 'bilgi-soru'];
  if (ctx.closed) pool.push('haber-kotu', 'haber-kotu');
  if (ctx.leagueWin) pool.push('haber-iyi', 'haber-iyi');
  if (ctx.jobAd) pool.push('haber-iyi');
  if (ctx.weather && (ctx.weather.sky === 'sağanak' || ctx.weather.sky === 'karlı')) pool.push('haber-kotu');
  const k = pick(r, pool);
  const off = r() < 0.5 ? 0 : 1;
  const v: Record<string, Val> = {};
  switch (k) {
    case 'davet': Object.assign(v, { act: pick(r, ACTIVITY), place: pick(r, PLACES), off, hm: pick(r, CLOCKS) }); break;
    case 'haber-iyi': Object.assign(v, ctx.leagueWin ? { what: 'lig', team: ctx.leagueWin } : { what: 'ilan', job: ctx.jobAd }); break;
    case 'haber-kotu': Object.assign(v, ctx.closed ? { what: 'yol', why: ctx.closed } : { what: 'hava', sky: ctx.weather?.sky ?? null }); break;
    case 'bilgi-soru': Object.assign(v, { what: r() < 0.5 ? 'otobus' : 'eczane', to: pick(r, ctx.towns.filter(t => t !== ctx.town)) }); break;
    case 'rica': Object.assign(v, { item: pick(r, ERRANDS) }); break;
    case 'para': Object.assign(v, { tl: (2 + Math.floor(r() * 18)) * 50 }); break;
    case 'saglik': Object.assign(v, { what: pick(r, ILLS) }); break;
    case 'medya': Object.assign(v, { media: pick(r, MEDIA) }); break;
    case 'anlatim': Object.assign(v, { what: pick(r, PROJECTS), parts: 2 + Math.floor(r() * 3) }); break;
    case 'teyit': Object.assign(v, { act: pick(r, ACTIVITY), hm: pick(r, CLOCKS) }); break;
    case 'gecikme': Object.assign(v, { mins: pick(r, [10, 15, 20, 30]) }); break;
    default: break;
  }
  const n = k === 'anlatim' ? Number(v.parts) : (r() < 0.25 ? 2 : 1);
  for (let i = 0; i < n; i++) items.push({ from: 'kisi', k, v: { ...v, part: i }, min: i });
  // WhatsApp özet satırı ("2 yeni mesaj") bazen araya karışır: mesaj değildir
  if (n > 1 && r() < 0.35) items.push({ from: 'kisi', k: 'ozet', v: { n }, min: n });
  return { type: 'mesaj', day, wd: weekday(day), town: ctx.town, owner: { first: owner.name.split(' ')[0]!, age: owner.age, job: owner.job },
    contact: { first: c.name.split(' ')[0]!, rel, listed, group }, busy: agenda(r), items };
}
