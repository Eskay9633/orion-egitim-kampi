/**
 * Kasaba postanesi ve sipariş (Kasaba 2.0, 2026-12-03; Orion'un ileride "sipariş hazırla" işine veri). KURGU dükkânlar.
 *
 * Her öğleden sonra bir-iki kasabalı Çarşı dükkânlarından sipariş verir: kalemler (pazar taban fiyatı), ara toplam,
 * kargo (300 TL altı 30 TL, üstü ücretsiz), toplam, tahmini teslim (1–3 gün). Bazı siparişler gecikir (gerekçesiyle),
 * bazılarında yanlış ürün gelir → iade kuralı dükkânındır (2026-12-28; önce her yerde 14 gündü ve cevap ezberleniyordu):
 * teslimden sonra 7–30 gün, iade kargosunu dükkân ya da alıcı öder. Kural kasabada bir kez çekilir, sonra değişmez.
 * Durum zaman çizelgesi baştan bellidir (belirlenimci); "siparişim nerede" sorusu güne bakılarak cevaplanır.
 * Sipariş VERİLMEDEN önce sahibe sorulur (Orion kuralı): kayıtta her siparişin bir "onay" satırı vardır.
 * Belirlenimci: rng çağırandan.
 */
import { AgentId, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { EduAgent } from '../education/education-engine.js';
import { GOODS } from '../market/market-engine.js';
import { SHOPS } from '../tv/tv-engine.js';

export const POSTA_LOCATION: LocationId = makeLocationId('posta');
export const SHIPPING = { fee: 30, freeFrom: 300 } as const;
export const RETURN_DAYS = [7, 10, 14, 15, 20, 21, 30] as const;
const LOG_MAX = 4000;
export interface ReturnRule { readonly days: number; readonly payer: string }

export interface OrderLine { readonly item: string; readonly unit: string; readonly qty: number; readonly price: number }
export interface Step { readonly day: number; readonly status: 'hazirlaniyor' | 'kargoda' | 'teslim' }
export const STATUS_TR: Readonly<Record<Step['status'], string>> = { hazirlaniyor: 'hazırlanıyor', kargoda: 'kargoda', teslim: 'teslim edildi' };
export const DELAYS = ['yol çalışması', 'kargo yoğunluğu', 'kötü hava', 'eksik adres'];

export interface OrderRecord {
  readonly type: 'siparis'; readonly id: number; readonly day: number; readonly buyer: AgentId; readonly shop: string;
  readonly lines: readonly OrderLine[]; readonly subtotal: number; readonly shipping: number; readonly total: number;
  readonly confirmed: string; readonly eta: number; readonly timeline: readonly Step[];
  readonly delay: { readonly days: number; readonly reason: string } | null;
  readonly issue: { readonly kind: 'yanlis-urun'; readonly got: string; readonly returnDays: number; readonly payer: string; readonly resolution: string } | null;
}

export interface SiparisEvent { readonly kind: 'siparis-verildi' | 'siparis-gecikme'; readonly summary: string; readonly agentIds: readonly AgentId[]; readonly locationId: LocationId }
export interface SerializedSiparisState { readonly seq: number; readonly log: readonly OrderRecord[]; readonly rules?: Readonly<Record<string, ReturnRule>> }

const pick = <T>(rng: () => number, xs: readonly T[]): T => xs[Math.floor(rng() * xs.length)]!;

/** Durum: verilen güne göre en son adım (sipariş gününden önce yok) */
export function statusOn(o: Pick<OrderRecord, 'timeline'>, day: number): Step | null {
  return [...o.timeline].filter(s => s.day <= day).pop() ?? null;
}

export class SiparisEngine {
  private seq = 0;
  private log: OrderRecord[] = [];
  private rules: Record<string, ReturnRule> = {};
  private push(r: OrderRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; agents: readonly EduAgent[]; rng: () => number }): SiparisEvent[] {
    const { clock, agents, rng } = params;
    if (clock.phase !== 'Afternoon') return [];
    const adults = agents.filter(a => a.state.isAlive && (a.age === undefined || a.age >= 18));
    if (!adults.length) return [];
    const ev: SiparisEvent[] = [];
    const n = rng() < 0.5 ? 1 : 2;
    for (let k = 0; k < n; k++) {
      const buyer = pick(rng, adults);
      const goods = [...GOODS].sort(() => rng() - 0.5).slice(0, 1 + Math.floor(rng() * 3));
      const lines = goods.map(g => ({ item: g.item, unit: g.unit, qty: 1 + Math.floor(rng() * (g.unit === 'adet' ? 10 : 3)), price: g.base }));
      const subtotal = lines.reduce((s, l) => s + l.qty * l.price, 0);
      const shipping = subtotal >= SHIPPING.freeFrom ? 0 : SHIPPING.fee;
      const eta = clock.day + 1 + Math.floor(rng() * 3);
      const delay = rng() < 0.15 ? { days: 1 + Math.floor(rng() * 2), reason: pick(rng, DELAYS) } : null;
      const done = eta + (delay?.days ?? 0);
      const timeline: Step[] = [{ day: clock.day, status: 'hazirlaniyor' }, { day: Math.min(clock.day + 1, done), status: 'kargoda' }, { day: done, status: 'teslim' }];
      const wrong = rng() < 0.06 && lines.length ? pick(rng, GOODS.filter(g => !lines.some(l => l.item === g.item))).item : null;
      const shop = pick(rng, SHOPS);
      const rule = (this.rules[shop] ??= { days: pick(rng, RETURN_DAYS), payer: rng() < 0.7 ? shop : 'alıcı' });
      const rec: OrderRecord = { type: 'siparis', id: ++this.seq, day: clock.day, buyer: buyer.profile.agentId, shop, lines, subtotal, shipping,
        total: subtotal + shipping, confirmed: `Sipariş verilmeden önce ${buyer.profile.name} sepeti ve ${subtotal + shipping} TL toplamı onayladı.`,
        eta, timeline, delay,
        issue: wrong ? { kind: 'yanlis-urun', got: wrong, returnDays: rule.days, payer: rule.payer, resolution: `${lines[0]!.item} yerine ${wrong} geldi; ${rule.days} gün içinde iade edilir, kargo ücretini ${rule.payer} öder.` } : null };
      this.push(rec);
      ev.push({ kind: delay ? 'siparis-gecikme' : 'siparis-verildi', locationId: POSTA_LOCATION, agentIds: [buyer.profile.agentId],
        summary: `${buyer.profile.name}, ${shop} dükkânından ${rec.total} TL tutarında sipariş verdi` + (delay ? `; ${delay.reason} yüzünden ${delay.days} gün gecikecek.` : '.') });
    }
    return ev;
  }

  getLog(): readonly OrderRecord[] { return this.log; }
  serialize(): SerializedSiparisState { return JSON.parse(JSON.stringify({ seq: this.seq, log: this.log, rules: this.rules })); }
  rehydrate(s: SerializedSiparisState): void { const c = JSON.parse(JSON.stringify(s)) as SerializedSiparisState; this.seq = c.seq; this.log = [...c.log]; this.rules = { ...(c.rules ?? {}) }; }
}
