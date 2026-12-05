/**
 * Kasaba 2.5 — Oyun Atölyesi (2026-12-05; sahibin isteği: "oyun gelişme bölümü").
 * Kasabalı bir masa oyunu tasarlar ve günler boyu geliştirir; asistan tasarım ortağıdır. Her iş hesapla
 * doğrulanabilir (cümle Python'da: core-model/orion_core/kurgu_atolye.py):
 *  - zar: olasılık (iki zarla toplam, en az bir altı ...), kesirle tam hesap
 *  - denge: birimlerin saldırı/can/maliyeti; düello kaç turda biter, hangisi maliyetine göre baskın → sürüm düzeltmesi
 *  - labirent: küçük ızgarada en kısa yol (genişlik öncelikli arama)
 *  - deneme: deneme oyunlarının sonucu; az örnekle "dengesiz" denemez (Wilson aralığı)
 *  - puan: puan çizelgesine göre oyun sonu puanı
 *  - surum: oyunun geçmişi (hangi sürümde ne değişti) — hafıza
 * Proje durumu (birimler, sürüm, değişiklik günlüğü) burada taşınır. Ayrı rng akışı: eski kayıtlar değişmez.
 */
type R = () => number;
const pick = <T>(r: R, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const int = (r: R, a: number, b: number): number => a + Math.floor(r() * (b - a + 1));

const G1 = ['Kale', 'Liman', 'Orman', 'Değirmen', 'Kervan', 'Fener', 'Yıldız', 'Pazar'];
const G2 = ['Savaşı', 'Yarışı', 'Ustaları', 'Muhafızları', 'Bekçileri', 'Kâşifleri'];
const UNITS = ['okçu', 'şövalye', 'mızrakçı', 'büyücü', 'izci', 'muhafız', 'atlı', 'kalkancı'];

export interface Unit { name: string; atk: number; hp: number; cost: number }
interface Project { game: string; version: number; units: Unit[]; log: string[] }
type Val = string | number | boolean | null | readonly (string | number)[] | readonly Unit[];
export interface AtolyeRecord {
  readonly type: 'atolye'; readonly day: number; readonly town: string;
  readonly who: { readonly name: string; readonly age: number; readonly job: string };
  readonly game: string; readonly version: number; readonly kind: string;
  readonly v: { readonly [k: string]: Val };
}
interface Who { readonly name: string; readonly age: number; readonly job: string }

/** Düelloda a'nın b'yi yenmesi için gereken vuruş */
const hits = (atk: number, hp: number): number => Math.ceil(hp / atk);
/** Maliyet başına güç: (saldırı × can) / maliyet² — oyunlarda yaygın kaba ölçü */
export const worth = (u: Unit): number => (u.atk * u.hp) / (u.cost * u.cost);

export class AtolyeSim {
  private projects = new Map<string, Project>();

  day(r: R, day: number, town: string, adults: readonly Who[]): AtolyeRecord | null {
    if (!adults.length) return null;
    const mine = adults.filter(p => this.projects.has(p.name));
    const who = mine.length && r() < 0.6 ? pick(r, mine) : pick(r, adults);
    let p = this.projects.get(who.name);
    if (!p) {
      const names = [...UNITS].sort(() => r() - 0.5).slice(0, 3);
      p = { game: `${pick(r, G1)} ${pick(r, G2)}`, version: 1,
        units: names.map(n => ({ name: n, atk: int(r, 2, 6), hp: int(r, 6, 16), cost: int(r, 2, 5) })), log: [] };
      this.projects.set(who.name, p);
    }
    const base = { type: 'atolye' as const, day, town, who, game: p.game, version: p.version };
    const units = p.units.map(u => ({ ...u }));
    const x = r();
    if (x < 0.18) return { ...base, kind: 'zar', v: { seed: int(r, 1, 1e9) } };
    if (x < 0.40) {
      // Denge: en baskın birim (maliyet başına güç en yüksek) bir sonraki sürümde 1 maliyet pahalanır
      const best = [...p.units].sort((a, b) => worth(b) - worth(a))[0]!;
      const rec = { ...base, kind: 'denge', v: { units, a: pick(r, units).name, b: pick(r, units).name } };
      best.cost += 1; p.version += 1; p.log.push(`${best.name} maliyeti ${best.cost - 1}→${best.cost}`);
      return rec;
    }
    if (x < 0.56) return { ...base, kind: 'labirent', v: { seed: int(r, 1, 1e9) } };
    if (x < 0.72) {
      const n = pick(r, [6, 10, 20, 40, 80]), share = pick(r, [0.5, 0.55, 0.65, 0.75]);
      let w = 0; for (let i = 0; i < n; i++) if (r() < share) w++;
      return { ...base, kind: 'deneme', v: { n, w, side: pick(r, ['kırmızı', 'mavi']) } };
    }
    if (x < 0.86) return { ...base, kind: 'puan', v: { seed: int(r, 1, 1e9) } };
    return { ...base, kind: 'surum', v: { log: [...p.log] } };
  }
}
