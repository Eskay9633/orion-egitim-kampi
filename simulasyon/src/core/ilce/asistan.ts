/**
 * Kasabalının asistanı (2026-12-05; sahibin isteği: "kavanoz sistemi dışında başka sistemler de kurmak lazım,
 * mesela Orion konuşma tarzları oluşabilir ... hepsini bitir").
 *
 * Her kasabalının asistanla (kasabada Arin, eğitimde Orion) süren bir ilişkisi vardır; durum günler boyunca taşınır:
 *  - tarz: kişinin kalıcı konuşma tarzı (kısa/ayrıntılı, resmî/samimi, esprili, sade). Asistan başta bilmez; kişi
 *    "daha kısa yaz" deyince öğrenir ve sonraki konuşmalarda o tarzla cevap verir (known).
 *  - hafiza: kişi haber verir (annesi hasta, sınav, iş görüşmesi...), asistan not alır; günler sonra hâlini sorar.
 *    Kişi "bunu unut" derse not silinir ve bir daha açılmaz.
 *  - netlestir: ilçede aynı ilk adı taşıyan birden çok kişi varsa asistan tahmin etmez, hangisi diye sorar;
 *    kişi sorusunu düzeltirse ("hayır, X demek istedim") yeni soruya cevap verir.
 *  - ton: kişinin o günkü hâli olaydan doğar (yolu kapandı → kızgın, hasta yakını → üzgün, maç kazanıldı → neşeli,
 *    iş görüşmesi → heyecanlı, acele). Asistan bilgiyi değiştirmeden tonunu uydurur.
 *  - kavanoz: kelime kavanozu (Leitner) çalışan kasabalılar; oturum günleri burada, kutular Python'da
 *    (core-model/orion_core/kurgu_asistan.py, sözlük shared/language/sozluk.json).
 * Karar ve cümle Python'da; burada yalnız DURUM kaydedilir. Ayrı rng akışı: eski kayıtların sırası değişmez.
 * Kişiler ve olaylar KURGU.
 */
import { weekday } from './telefon.js';

export type Trait = 'kisa' | 'ayrintili' | 'resmi' | 'esprili' | 'sade';
export type Mood = 'kizgin' | 'uzgun' | 'neseli' | 'heyecanli' | 'aceleci';
export type Val = string | number | boolean | null;
export interface Who { readonly name: string; readonly age: number; readonly job: string }
/** Sorunun dayandığı gerçek: otobüs hattı (Python çizelgeden okur), bugünkü hava, ilçe pazarı fiyatı */
export type Fact = Readonly<Record<string, Val>>;
export interface AsistanRecord {
  readonly type: 'asistan'; readonly sys: 'tarz' | 'hafiza' | 'netlestir' | 'ton' | 'kavanoz';
  readonly day: number; readonly wd: number; readonly town: string; readonly who: Who;
  readonly v: Readonly<Record<string, Val | readonly Val[] | Fact | readonly Fact[]>>;
}
export interface AsistanContext {
  readonly town: string; readonly towns: readonly string[]; readonly center: string;
  readonly people: readonly Who[];
  /** İlçenin bütün yaşayanları (adaş araması için) */
  readonly all: readonly (Who & { readonly town: string })[];
  readonly weather: { readonly min: number; readonly max: number; readonly sky: string } | null;
  readonly closed: string | null; readonly leagueWin: boolean; readonly jobAd: string | null;
  readonly price: { readonly item: string; readonly unit: string; readonly price: number } | null;
}

interface Profile { readonly traits: readonly Trait[]; known: Trait[] }
interface Note { readonly day: number; readonly what: string; asked: boolean; forgotten: boolean }

const pick = <T>(r: () => number, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const NEWS = ['annem hastaneye kaldırıldı', 'yarın ehliyet sınavım var', 'iş görüşmesine çağırdılar', 'kızım okula başladı',
  'evi boyatmaya başladık', 'babamın ameliyatı var', 'kardeşim düğün yapıyor', 'bahçeye fide diktim'] as const;
const REGULARS = 14;
const SAD = new Set(['annem hastaneye kaldırıldı', 'babamın ameliyatı var']);

export class AsistanSim {
  private profiles = new Map<string, Profile>();
  private notes = new Map<string, Note[]>();
  private learners = new Map<string, 'en' | 'tr'>();
  /** Asistanı düzenli kullananlar (kasaba başına REGULARS kişi): tarz öğrenme ve hatırlama ancak tekrar görülen kişide olur */
  private regulars = new Map<string, string[]>();

  private choose(r: () => number, ctx: AsistanContext): Who {
    const alive = new Map(ctx.people.map(p => [p.name, p]));
    const reg = (this.regulars.get(ctx.town) ?? []).filter(n => alive.has(n));
    while (reg.length < Math.min(REGULARS, ctx.people.length)) {
      const n = pick(r, ctx.people).name;
      if (!reg.includes(n)) reg.push(n);
    }
    this.regulars.set(ctx.town, reg);
    return r() < 0.85 ? alive.get(pick(r, reg))! : pick(r, ctx.people);
  }

  private profile(r: () => number, w: Who): Profile {
    let p = this.profiles.get(w.name);
    if (!p) {
      const t: Trait[] = [];
      const len = r();
      if (len < 0.35) t.push('kisa'); else if (len < 0.55) t.push('ayrintili');
      if (r() < 0.25) t.push('resmi'); else if (r() < 0.2) t.push('esprili');
      if ((w.age >= 68 && r() < 0.7) || r() < 0.06) t.push('sade');
      p = { traits: t, known: [] };
      this.profiles.set(w.name, p);
    }
    return p;
  }

  private fact(r: () => number, ctx: AsistanContext): Fact {
    const opts: Fact[] = [{ k: 'otobus', line: ctx.town === ctx.center ? pick(r, ctx.towns.filter(t => t !== ctx.center)) : ctx.town,
      closed: ctx.closed !== null }];
    if (ctx.weather) opts.push({ k: 'hava', min: ctx.weather.min, max: ctx.weather.max, sky: ctx.weather.sky });
    if (ctx.price) opts.push({ k: 'pazar', item: ctx.price.item, unit: ctx.price.unit, price: ctx.price.price });
    return pick(r, opts);
  }

  /** Bir kasabalının asistanla bugünkü bir konuşması */
  day(r: () => number, day: number, ctx: AsistanContext): AsistanRecord | null {
    if (ctx.people.length < 2) return null;
    const who = this.choose(r, ctx);
    const base = { type: 'asistan' as const, day, wd: weekday(day), town: ctx.town, who };
    const notes = this.notes.get(who.name) ?? [];
    const due = notes.filter(n => !n.asked && !n.forgotten && day - n.day >= 2 && day - n.day <= 14);
    const x = r();
    // Kavanoz: öğrenen kişi gün aşırı çalışır (bütün kavanoz kişisi; kutular Python'da)
    if (x < 0.15) {
      let lang = this.learners.get(who.name);
      if (!lang) { lang = r() < 0.75 ? 'en' : 'tr'; this.learners.set(who.name, lang); }
      return { ...base, sys: 'kavanoz', v: { lang, n: 3 + Math.floor(r() * 4) } };
    }
    // Hafıza: vadesi gelen not varsa asistan hâlini sorar
    if (x < 0.32 && due.length) {
      const n = due[0]!; n.asked = true;
      return { ...base, sys: 'hafiza', v: { op: 'sor', what: n.what, ago: day - n.day, good: r() < 0.7 } };
    }
    if (x < 0.42) {
      const what = pick(r, NEWS);
      const list = [...notes, { day, what, asked: false, forgotten: false }].slice(-6);
      this.notes.set(who.name, list);
      const forget = r() < 0.2;
      if (forget) list[list.length - 1]!.forgotten = true;
      return { ...base, sys: 'hafiza', v: { op: forget ? 'unut' : 'anlat', what } };
    }
    if (x < 0.47 && notes.length) {
      // "Geçen sefer sana ne demiştim?": yalnız silinmemiş notlardan cevap
      const n = notes[notes.length - 1]!;
      return { ...base, sys: 'hafiza', v: { op: 'hatirla', what: n.what, ago: day - n.day, forgotten: n.forgotten } };
    }
    // Netleştirme: adaş ya da sorusunu düzelten kişi
    if (x < 0.60) {
      const first = (n: string) => n.split(' ')[0]!;
      const groups = new Map<string, (Who & { town: string })[]>();
      for (const p of ctx.all) { if (p.name === who.name) continue; const g = groups.get(first(p.name)) ?? []; g.push(p); groups.set(first(p.name), g); }
      const twins = [...groups.values()].filter(g => g.length >= 2 && new Set(g.map(p => p.name)).size === g.length);
      if (twins.length && r() < 0.6) {
        const g = pick(r, twins).slice(0, 3);
        const cands: Fact[] = g.map(p => ({ name: p.name, town: p.town, job: p.job, age: p.age }));
        return { ...base, sys: 'netlestir', v: { op: 'adas', first: first(g[0]!.name), cands, ask: pick(r, ['town', 'job', 'age']),
          pick: Math.floor(r() * g.length) } };
      }
      const a = pick(r, ctx.towns.filter(t => t !== ctx.center));
      const b = pick(r, ctx.towns.filter(t => t !== ctx.center && t !== a));
      return { ...base, sys: 'netlestir', v: { op: 'duzelt', a, b } };
    }
    // Ton: kişinin o günkü hâli günün olayından doğar
    if (x < 0.78) {
      // Günün olayı varsa hâl ondan doğar; yoksa acele (en sık gündelik hâl)
      const moods: Mood[] = [];
      if (ctx.closed) moods.push('kizgin');
      if (ctx.leagueWin) moods.push('neseli');
      if (ctx.jobAd) moods.push('heyecanli');
      if (notes.some(n => SAD.has(n.what) && !n.forgotten && day - n.day <= 7)) moods.push('uzgun');
      const mood: Mood = moods.length && r() < 0.8 ? pick(r, moods) : 'aceleci';
      return { ...base, sys: 'ton', v: { mood, why: mood === 'kizgin' ? ctx.closed : mood === 'heyecanli' ? ctx.jobAd : null,
        fact: this.fact(r, ctx) } };
    }
    // Tarz: kişinin kalıcı tarzı; asistan bilmiyorsa kişi bir kez söyler, asistan öğrenir
    const p = this.profile(r, who);
    const unknown = p.traits.filter(t => !p.known.includes(t));
    const learn = unknown.length ? unknown[0]! : null;
    const rec: AsistanRecord = { ...base, sys: 'tarz', v: { traits: [...p.traits], known: [...p.known], learn, fact: this.fact(r, ctx) } };
    if (learn) p.known.push(learn);
    return rec;
  }
}
