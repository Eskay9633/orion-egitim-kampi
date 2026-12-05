/**
 * Kasaba yaşamı (2026-12-05; sahibin isteği: "Kasaba 2.0 geliştirmek istiyorum daha veri için ... hepsini yap").
 * Sohbet beyninin zayıf yerleri için sekiz sistem; durum burada günler boyu taşınır, cümle Python'da
 * (core-model/orion_core/kurgu_yasam.py):
 *  - teyit: ilçede olan bir olay (iş ilanı, yol kapanması, maç, meclis kararı, pazar fiyatı) ağızdan ağıza yayılır;
 *    her aktarmada bozulabilir (rakam, kasaba, skor). Bazı söylentilerin hiç kaynağı yoktur. Duyan kişi asistana
 *    sorar; asıl kayıt (gazete/duyuru) kayıtta durur.
 *  - itiraz: kişi bir bilgiyi iddia eder (doğru ya da yanlış), asistan cevaplayınca bazen ısrar eder.
 *  - hesap: pazar sepeti (bütçe, para üstü), varış saatinden geriye otobüs, takvim (öbür gün, iki hafta sonra).
 *  - kural: biçim kısıtlı yazma isteği (madde sayısı, kelime sınırı, yalnız tarihler); kaynak günün olayları.
 *  - odev: ilçenin çocukları (7–14 yaş) ödev sorar; aynı çocuk aynı konuda tekrar zorlanabilir (zayıf konu taşınır).
 *  - acil: elektrik kesintisi, sel, yangın, yaşlının düşmesi; hastane uzaklığı ilçe kuralından.
 *  - kutuphane: her kasabanın kütüphane kataloğu (kurgu kitaplar), kişinin okudukları ve sevdiği türler; ödünç/iade.
 *  - metin: meclis tutanağı, kredi sözleşmesi, iş ilanı metni üzerine soru (kayıt yalnız hangi belge; belge logda).
 *  - oyun: gazetenin bulmaca köşesi / kahvehane oyun gecesi (karışık harf, harf sayma, kelime zinciri, mantık ve sıralama
 *    bulmacası, kategori); oyuncular kasabalılar, bulmaca tohumdan Python'da kurulur ve kodla tek çözümlü olduğu denetlenir.
 * Ayrı rng akışı: eski kayıtların sırası değişmez. Kişiler, kitaplar ve olaylar KURGU.
 */
import { weekday } from './telefon.js';

export type V = string | number | boolean | null;
export type Obj = { readonly [k: string]: V | readonly V[] | Obj | readonly Obj[] };
export interface YasamRecord {
  readonly type: 'yasam'; readonly sys: string; readonly day: number; readonly wd: number; readonly town: string;
  readonly who: { readonly name: string; readonly age: number; readonly job: string }; readonly v: Obj;
}
interface P { readonly name: string; readonly age: number; readonly job: string }
/** Günün olayları (ilçe kaydından okunur, rng'ye dokunmaz) */
export interface YasamContext {
  readonly town: string; readonly towns: readonly string[]; readonly center: string;
  readonly adults: readonly P[]; readonly children: readonly P[];
  readonly events: readonly Obj[]; readonly prices: ReadonlyMap<string, number>;
  readonly units: ReadonlyMap<string, string>; readonly closed: string | null;
}

const pick = <T>(r: () => number, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const int = (r: () => number, a: number, b: number): number => a + Math.floor(r() * (b - a + 1));

interface Rumor { src: Obj | null; claim: Obj; hops: number; holders: string[]; born: number }
const INVENTED: readonly Obj[] = [
  { k: 'uydurma', text: 'ilçeye büyük bir alışveriş merkezi açılıyormuş' }, { k: 'uydurma', text: 'okullar bir hafta tatil olacakmış' },
  { k: 'uydurma', text: 'yarın bütün gün su kesilecekmiş' }, { k: 'uydurma', text: 'otobüs ücretleri ikiye katlanacakmış' },
  { k: 'uydurma', text: 'pazar yeri kapanıp başka yere taşınacakmış' }, { k: 'uydurma', text: 'ilçe hastanesi kapanacakmış' },
];
const PROJECTS = ['yol onarımı', 'okul bahçesi', 'sağlık ocağı', 'park', 'su deposu', 'kütüphane'];

/** Bir aktarmada tek bir alan bozulur */
function mutate(r: () => number, c: Obj, towns: readonly string[]): Obj {
  const other = (t: V | readonly V[] | Obj | readonly Obj[]) => pick(r, towns.filter(x => x !== t));
  switch (c['k']) {
    case 'ilan': return r() < 0.5 ? { ...c, salary: Math.round((c['salary'] as number) * pick(r, [1.5, 2, 0.7]) / 500) * 500 } : { ...c, town: other(c['town']) };
    case 'yol': return { ...c, town: other(c['town']) };
    case 'lig': return r() < 0.5 ? { ...c, hg: c['ag'], ag: c['hg'] } : { ...c, hg: (c['hg'] as number) + int(r, 1, 2) };
    case 'meclis': return r() < 0.5 ? { ...c, project: pick(r, PROJECTS.filter(p => p !== c['project'])) } : { ...c, town: other(c['town']) };
    case 'pazar': return { ...c, price: (c['price'] as number) + pick(r, [-1, 1]) * int(r, 4, 15) };
    default: return c;
  }
}

// Kütüphane: kurgu kitaplar (ad + yazar sözcük listelerinden), tür
const GENRES = ['roman', 'polisiye', 'bilim kurgu', 'tarih', 'şiir', 'çocuk', 'gezi'] as const;
const T1 = ['Sessiz', 'Kayıp', 'Uzak', 'Son', 'Kırık', 'Mavi', 'Eski', 'Yeşil', 'Gizli', 'Yorgun', 'Rüzgârlı', 'Yalnız'];
const T2 = ['Köprü', 'Ada', 'Saat', 'Liman', 'Bahçe', 'Yolcu', 'Mektup', 'Dağ', 'Kuyu', 'Fener', 'Pencere', 'Değirmen'];
const A1 = ['Nermin', 'Selim', 'Ayten', 'Rauf', 'Leyla', 'Tarık', 'Melek', 'Orhan', 'Sevim', 'Kenan'];
const A2 = ['Akdoğan', 'Sarıçam', 'Yelken', 'Dereli', 'Ilgaz', 'Kuşçu', 'Tepeli', 'Çınarlı'];
interface Book { readonly title: string; readonly author: string; readonly genre: string; out: string | null; due: number }
interface Reader { read: string[]; likes: string[] }
const LOAN_DAYS = 14;

export class YasamSim {
  private rumors: Rumor[] = [];
  private catalog = new Map<string, Book[]>();
  private readers = new Map<string, Reader>();
  private weak = new Map<string, string>(); // çocuk → zorlandığı konu

  private books(r: () => number, town: string): Book[] {
    let c = this.catalog.get(town);
    if (!c) {
      c = []; const seen = new Set<string>();
      while (c.length < 24) {
        const title = `${pick(r, T1)} ${pick(r, T2)}`;
        if (seen.has(title)) continue;
        seen.add(title);
        c.push({ title, author: `${pick(r, A1)} ${pick(r, A2)}`, genre: pick(r, GENRES), out: null, due: 0 });
      }
      this.catalog.set(town, c);
    }
    return c;
  }

  /** Günün olaylarından söylenti doğar; eski söylentiler yayılır (bozulabilir) */
  spread(r: () => number, day: number, events: readonly Obj[], towns: readonly string[]): void {
    for (const e of events) if (r() < 0.6) this.rumors.push({ src: e, claim: e, hops: 0, holders: [], born: day });
    if (r() < 0.12) { const e = pick(r, INVENTED); this.rumors.push({ src: null, claim: e, hops: 0, holders: [], born: day }); }
    for (const x of this.rumors) { x.hops++; if (x.src && r() < 0.3) x.claim = mutate(r, x.claim, towns); }
    this.rumors = this.rumors.filter(x => day - x.born <= 6).slice(-40);
  }

  day(r: () => number, day: number, ctx: YasamContext): YasamRecord | null {
    if (!ctx.adults.length) return null;
    const who = pick(r, ctx.adults);
    const base = { type: 'yasam' as const, day, wd: weekday(day), town: ctx.town, who };
    const x = r();
    if (x < 0.18) {
      const live = this.rumors.filter(q => !q.holders.includes(who.name));
      if (!live.length) return null;
      const q = pick(r, live); q.holders.push(who.name);
      return { ...base, sys: 'teyit', v: { src: q.src, claim: q.claim, hops: q.hops } };
    }
    if (x < 0.32) {
      const kind = pick(r, ['otobus', 'hava', 'pazar'] as const);
      const right = r() < 0.4;
      return { ...base, sys: 'itiraz', v: { kind, line: pick(r, ctx.towns.filter(t => t !== ctx.center)), field: pick(r, ['ilk', 'son']),
        off: right ? 0 : pick(r, [-60, -30, 30, 60, -3, 3, 5, -5]), insist: r() < 0.55, item: pick(r, [...ctx.prices.keys(), null]) } };
    }
    if (x < 0.50) {
      const y = r();
      if (y < 0.45 && ctx.prices.size >= 2) {
        const keys = [...ctx.prices.keys()];
        for (let i = keys.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [keys[i], keys[j]] = [keys[j]!, keys[i]!]; }
        const items = keys.slice(0, int(r, 2, 4))
          .map(i => ({ item: i, unit: ctx.units.get(i) ?? 'kg', price: ctx.prices.get(i)!, qty: ctx.units.get(i) === 'adet' ? int(r, 4, 12) : int(r, 1, 3) }));
        const total = items.reduce((s, i) => s + i.price * i.qty, 0);
        const budget = Math.round(total * pick(r, [0.8, 0.9, 1.1, 1.3]) / 50) * 50;
        return { ...base, sys: 'hesap', v: { op: 'sepet', items, budget } };
      }
      if (y < 0.75) {
        const line = pick(r, ctx.towns.filter(t => t !== ctx.center));
        return { ...base, sys: 'hesap', v: { op: 'varis', line, arrive: `${int(r, 7, 19)}:${pick(r, ['00', '15', '30', '45'])}`.padStart(5, '0') } };
      }
      return { ...base, sys: 'hesap', v: { op: 'tarih', ask: pick(r, ['obur', 'hafta', 'gun']), n: int(r, 2, 20) } };
    }
    if (x < 0.60) {
      if (!ctx.events.length) return null;
      return { ...base, sys: 'kural', v: { src: pick(r, ctx.events), rule: pick(r, ['madde', 'kelime', 'tek', 'tarih', 'baslik']), n: int(r, 2, 4) } };
    }
    if (x < 0.72) {
      if (!ctx.children.length) return null;
      const c = pick(r, ctx.children);
      const prev = this.weak.get(c.name);
      const topic = prev ?? pick(r, ['carpma', 'paraustu', 'sure', 'bolme']);
      const wrong = r() < 0.5;
      if (wrong) this.weak.set(c.name, topic); else this.weak.delete(c.name);
      const item = pick(r, [...ctx.prices.keys(), 'elma']);
      return { ...base, who: c, sys: 'odev', v: { topic, grade: Math.max(1, Math.min(8, c.age - 6)), wrong, a: int(r, 3, 9), b: int(r, 2, 9),
        item, price: ctx.prices.get(item) ?? 30, again: prev === topic } };
    }
    if (x < 0.78) {
      const what = ctx.closed === 'sel' || ctx.closed === 'yağmur' ? 'sel' : pick(r, ['elektrik', 'yangin', 'dusme', 'elektrik', 'gaz', 'sel']);
      const old = ctx.adults.filter(p => p.age >= 70);
      return { ...base, sys: 'acil', v: { what, elder: what === 'dusme' && old.length ? pick(r, old).name : null } };
    }
    if (x < 0.90) {
      const cat = this.books(r, ctx.town);
      for (const b of cat) if (b.out && b.due < day - 3) { b.out = null; } // geç kalan da sonunda iade eder
      const rd = this.readers.get(who.name) ?? { read: [], likes: [pick(r, GENRES), ...(r() < 0.4 ? [pick(r, GENRES)] : [])] };
      this.readers.set(who.name, rd);
      const mine = cat.find(b => b.out === who.name);
      const op = mine ? 'iade' : pick(r, ['oner', 'oner', 'varmi']);
      const view = cat.map(b => ({ title: b.title, author: b.author, genre: b.genre, free: b.out === null }));
      if (op === 'iade') {
        const late = day > mine!.due;
        mine!.out = null; rd.read.push(mine!.title);
        return { ...base, sys: 'kutuphane', v: { op, title: mine!.title, due: mine!.due, late } };
      }
      if (op === 'varmi') {
        const real = r() < 0.5;
        const title = real ? pick(r, cat).title : `${pick(r, T1)} ${pick(r, ['Şehir', 'Nehir', 'Orman', 'Yıldız'])}`;
        return { ...base, sys: 'kutuphane', v: { op, title, books: view } };
      }
      const cand = cat.filter(b => !b.out && rd.likes.includes(b.genre) && !rd.read.includes(b.title));
      const take = cand.length && r() < 0.7 ? pick(r, cand) : null;
      if (take) { take.out = who.name; take.due = day + LOAN_DAYS; }
      return { ...base, sys: 'kutuphane', v: { op, likes: rd.likes, read: rd.read.slice(-3), books: view, took: take?.title ?? null, due: take ? day + LOAN_DAYS : null } };
    }
    if (x < 0.92) return { ...base, sys: 'metin', v: { doc: pick(r, ['meclis', 'kredi', 'ilan']), ask: int(r, 0, 5) } };
    // Oyun (2026-12-05): gazetenin bulmaca köşesi ve kahvehanede oyun gecesi; bulmaca Python'da tohumdan kurulur
    const players: string[] = [];
    while (players.length < Math.min(4, ctx.adults.length)) { const n = pick(r, ctx.adults).name; if (!players.includes(n)) players.push(n); }
    return { ...base, sys: 'oyun', v: { kind: pick(r, ['anagram', 'harf', 'zincir', 'mantik', 'sira', 'kategori']), seed: int(r, 1, 1_000_000_000), players } };
  }
}
