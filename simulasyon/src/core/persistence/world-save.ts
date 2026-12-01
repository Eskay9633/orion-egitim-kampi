/**
 * Dünya kaydı (P22, 2026-11-29).
 *
 * Eski PersistenceManager yalnız bellekte 5 kopya tutuyordu ve 6 motoru kapsıyordu: sayfa yenilenince
 * her şey gidiyordu; ajanlar, doğanlar, loncalar, mahalleler, olay akışı ve tarih hiç kaydedilmiyordu.
 *
 * Bu modül:
 * - SimulationRunner.serialize() çıktısını zarfa koyar (biçim adı, şema, dünya kimliği, sağlama),
 * - döner yuvalara yazar (varsayılan 3): son kayıt bozuksa bir öncekine düşülür ve bu söylenir,
 * - depolama soyut: tarayıcıda localStorage, testte bellek; erişim hatası (gizli pencere, kota) yakalanır,
 * - dışa/içe aktarma: aynı zarf metni dosyaya yazılıp geri okunabilir.
 * Kayıt asla sessizce yutulmaz: her işlem bir sonuç nesnesi döner (Türkçe gerekçeyle).
 */
import { computeChecksum } from './simulation-snapshot.js';
import type { SerializedRunnerState } from '../simulation/simulation-runner.js';

export const SAVE_FORMAT = 'agenttown-save';
export const SAVE_SCHEMA = 2;
export const DEFAULT_SLOT_COUNT = 3;

export interface SaveEnvelope {
  readonly format: typeof SAVE_FORMAT;
  readonly schema: number;
  /** Dünyayı tanımlar (kasaba + tohum); başka dünyanın kaydı yüklenmez */
  readonly worldId: string;
  /** Kaydın sırası (her kayıtta artar; en yeni geçerli kayıt seçilir) */
  readonly sequence: number;
  readonly day: number;
  readonly phaseIndex: number;
  readonly checksum: string;
  readonly payload: SerializedRunnerState;
}

/**
 * Depo eşzamansızdır (P25): 188 kişilik kasabanın kaydı 1.200 fazda ~9 MB, 8.000 fazda ~26 MB. localStorage
 * (~5 MB) yetmiyor; IndexedDB yüzlerce MB tutar ve yazma arayüzü dondurmaz. Sıkıştırma denendi: 13 kat
 * küçültüyor ama telefonda saniyelerce dondururdu (8.000 fazda 14 s) — alınmadı.
 */
export interface SaveStore {
  get(key: string): Promise<string | null>;
  set(key: string, value: string): Promise<void>;
  remove(key: string): Promise<void>;
}

export class MemorySaveStore implements SaveStore {
  private readonly data = new Map<string, string>();
  async get(key: string): Promise<string | null> { return this.data.get(key) ?? null; }
  async set(key: string, value: string): Promise<void> { this.data.set(key, value); }
  async remove(key: string): Promise<void> { this.data.delete(key); }
  /** Test için: bir yuvayı bozmak */
  corrupt(key: string): void { const v = this.data.get(key); if (v) this.data.set(key, v.slice(0, v.length >> 1)); }
}

/** Tarayıcının büyük veri deposu (IndexedDB); yoksa ya da açılamazsa null (çağıran bellek deposuna düşer). */
export async function createIndexedDbSaveStore(dbName = 'agenttown'): Promise<SaveStore | null> {
  const idb = (globalThis as { indexedDB?: IDBFactory }).indexedDB;
  if (!idb) return null;
  try {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
      const req = idb.open(dbName, 1);
      req.onupgradeneeded = () => { if (!req.result.objectStoreNames.contains('kayit')) req.result.createObjectStore('kayit'); };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    const run = <T>(mode: IDBTransactionMode, fn: (st: IDBObjectStore) => IDBRequest<T>): Promise<T> =>
      new Promise<T>((resolve, reject) => {
        const tx = db.transaction('kayit', mode);
        const r = fn(tx.objectStore('kayit'));
        tx.oncomplete = () => resolve(r.result);
        tx.onerror = () => reject(tx.error);
        tx.onabort = () => reject(tx.error);
      });
    return {
      get: async (k) => ((await run('readonly', st => st.get(k))) as string | undefined) ?? null,
      set: async (k, v) => { await run('readwrite', st => st.put(v, k)); },
      remove: async (k) => { await run('readwrite', st => st.delete(k)); },
    };
  } catch {
    return null;
  }
}

export function encodeSave(payload: SerializedRunnerState, worldId: string, sequence: number): string {
  const body = JSON.stringify(payload);
  const clock = payload.engines.scene.clock;
  const env = {
    format: SAVE_FORMAT, schema: SAVE_SCHEMA, worldId, sequence,
    day: clock.day, phaseIndex: clock.phaseIndex, checksum: computeChecksum(body),
  };
  // payload sona: sağlama tam olarak bu metnin üstünden hesaplanır
  return JSON.stringify(env).slice(0, -1) + `,"payload":${body}}`;
}

export type DecodeResult =
  | { readonly ok: true; readonly save: SaveEnvelope }
  | { readonly ok: false; readonly reason: string };

export function decodeSave(text: string, expectedWorldId?: string): DecodeResult {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { ok: false, reason: 'kayıt okunamadı (bozuk ya da yarım yazılmış)' };
  }
  const env = parsed as Partial<SaveEnvelope>;
  if (env.format !== SAVE_FORMAT) return { ok: false, reason: 'bu bir AgentTown kaydı değil' };
  if (env.schema !== SAVE_SCHEMA) return { ok: false, reason: `kayıt şeması uyumsuz (${String(env.schema)}, beklenen ${SAVE_SCHEMA})` };
  if (!env.payload || typeof env.checksum !== 'string') return { ok: false, reason: 'kayıt eksik' };
  if (computeChecksum(JSON.stringify(env.payload)) !== env.checksum) {
    return { ok: false, reason: 'sağlama tutmuyor (kayıt değişmiş ya da bozulmuş)' };
  }
  if (expectedWorldId !== undefined && env.worldId !== expectedWorldId) {
    return { ok: false, reason: `kayıt başka bir dünyaya ait (${String(env.worldId)})` };
  }
  return { ok: true, save: env as SaveEnvelope };
}

export type LoadOutcome =
  | { readonly kind: 'empty' }
  | { readonly kind: 'loaded'; readonly save: SaveEnvelope; readonly slot: number }
  /** En yeni kayıt bozuktu; daha eski geçerli bir kayda düşüldü */
  | { readonly kind: 'recovered'; readonly save: SaveEnvelope; readonly slot: number; readonly skipped: readonly string[] }
  | { readonly kind: 'unusable'; readonly reasons: readonly string[] };

export type SaveOutcome =
  | { readonly ok: true; readonly slot: number; readonly sequence: number; readonly bytes: number }
  | { readonly ok: false; readonly reason: string };

/** Döner yuvalı kayıt defteri. */
export class SaveSlots {
  constructor(
    private readonly store: SaveStore,
    private readonly worldId: string,
    private readonly slotCount = DEFAULT_SLOT_COUNT,
    private readonly prefix = 'agenttown.save',
  ) {}

  private key(slot: number): string { return `${this.prefix}.${this.worldId}.${slot}`; }

  /** Yuvaları en yeniden eskiye sıralı okur; geçersizlerin gerekçesini de döner */
  private async scan(): Promise<{ valid: { save: SaveEnvelope; slot: number }[]; invalid: { slot: number; reason: string; sequence: number }[] }> {
    const valid: { save: SaveEnvelope; slot: number }[] = [];
    const invalid: { slot: number; reason: string; sequence: number }[] = [];
    for (let slot = 0; slot < this.slotCount; slot++) {
      let text: string | null = null;
      try { text = await this.store.get(this.key(slot)); } catch { invalid.push({ slot, reason: 'depoya erişilemedi', sequence: -1 }); continue; }
      if (text === null) continue;
      const res = decodeSave(text, this.worldId);
      if (res.ok) valid.push({ save: res.save, slot });
      else invalid.push({ slot, reason: res.reason, sequence: peekSequence(text) });
    }
    valid.sort((a, b) => b.save.sequence - a.save.sequence);
    return { valid, invalid };
  }

  async save(payload: SerializedRunnerState): Promise<SaveOutcome> {
    const { valid, invalid } = await this.scan();
    const lastSeq = Math.max(-1, ...valid.map((v) => v.save.sequence), ...invalid.map((i) => i.sequence));
    const sequence = lastSeq + 1;
    const slot = sequence % this.slotCount;
    const text = encodeSave(payload, this.worldId, sequence);
    try {
      await this.store.set(this.key(slot), text);
    } catch (e) {
      return { ok: false, reason: `kayıt yazılamadı: ${(e as Error)?.name === 'QuotaExceededError' ? 'depolama dolu' : 'depoya erişilemedi'}` };
    }
    return { ok: true, slot, sequence, bytes: text.length };
  }

  async load(): Promise<LoadOutcome> {
    const { valid, invalid } = await this.scan();
    if (valid.length === 0) {
      return invalid.length === 0 ? { kind: 'empty' } : { kind: 'unusable', reasons: invalid.map((i) => `yuva ${i.slot}: ${i.reason}`) };
    }
    const best = valid[0]!;
    const newerBroken = invalid.filter((i) => i.sequence > best.save.sequence || i.sequence < 0);
    if (newerBroken.length > 0) {
      return { kind: 'recovered', save: best.save, slot: best.slot, skipped: newerBroken.map((i) => `yuva ${i.slot}: ${i.reason}`) };
    }
    return { kind: 'loaded', save: best.save, slot: best.slot };
  }

  /** En yeni geçerli kaydın metni (dışa aktarma için) */
  async exportLatest(): Promise<string | null> {
    const best = (await this.scan()).valid[0];
    return best ? encodeSave(best.save.payload, this.worldId, best.save.sequence) : null;
  }

  /** Dışarıdan gelen kaydı doğrular ve yeni kayıt olarak yazar */
  async importText(text: string): Promise<SaveOutcome> {
    const res = decodeSave(text, this.worldId);
    if (!res.ok) return { ok: false, reason: res.reason };
    return await this.save(res.save.payload);
  }

  async clear(): Promise<void> {
    for (let slot = 0; slot < this.slotCount; slot++) {
      try { await this.store.remove(this.key(slot)); } catch { /* erişilemeyen depo: silinecek bir şey de yok */ }
    }
  }
}

/** Bozuk kayıtta bile sıra numarasını okumayı dener (yeni kayıt eskisinin üstüne yazılmasın) */
function peekSequence(text: string): number {
  const m = text.match(/"sequence":(\d+)/);
  return m ? Number(m[1]) : -1;
}
