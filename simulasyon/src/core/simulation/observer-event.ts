import { AgentId, LocationId, TownId, OrgId, SceneType } from '../domain/types.js';

// ============================================================
// ObserverEvent — engine-level events for the live feed
// ============================================================

export type ObserverEventKind =
  | 'phase-advanced'
  | 'scene-resolved'
  | 'election-triggered'
  | 'election-concluded'
  | 'guild-influence-changed'
  | 'faction-influence-changed'
  | 'relationship-changed'
  | 'veil-operation'
  | 'beacon-investigation'
  | 'succession-triggered'
  | 'death-occurred'
  | 'birth-occurred'
  // P23: okul ve kütüphane (engines/education)
  | 'lesson-held'
  | 'summary-given'
  | 'book-borrowed'
  | 'reading-club'
  // P24: pazar, matematik dersi, adliye
  | 'market-day'
  | 'math-lesson'
  | 'complaint-filed'
  | 'court-verdict'
  // P26: proje ekipleri
  | 'project-planned'
  | 'project-blocker'
  | 'project-delivered'
  // P28: kasaba borsası
  | 'borsa-lesson'
  | 'borsa-order'
  | 'oyun-tur'
  | 'oyun-hakem'
  | 'oyun-sampiyon'
  | 'kriz-basladi'
  | 'kriz-karar'
  | 'kriz-degerlendirme'
  | 'lab-deney'
  | 'lab-rapor'
  // Kasaba 2.0
  | 'okul-hazirlik'
  | 'bilgi-yarismasi'
  | 'tv-yayin'
  | 'tv-duzeltme'
  | 'turist-grubu'
  | 'av-izni'
  | 'siparis-verildi'
  | 'siparis-gecikme';

export interface ObserverEvent {
  readonly eventId: string;
  readonly kind: ObserverEventKind;
  readonly phaseIndex: number;
  /** Short human-readable summary for the live feed */
  readonly summary: string;
  /** Optional extended detail */
  readonly detail?: string;
  readonly agentIds?: readonly AgentId[];
  readonly locationId?: LocationId;
  /** Sahne olaylarında sahne türü (özet metni Türkçe; tür buradan okunur, metinden ayrıştırılmaz) */
  readonly sceneType?: SceneType;
  readonly townId?: TownId;
  readonly orgId?: OrgId;
}

// ============================================================
// ObserverEventBus — append-only event collector
// ============================================================

// P25: kasaba büyüdü (fazda birden çok sahne + okul/pazar/adliye); 1000 olay ~200 faz ediyordu.
// Kayıt tarayıcı deposuna 3 yuva yazıldığı için 2000'de tutulur.
const MAX_EVENTS = 2000;

export interface SerializedObserverEvents {
  readonly events: readonly ObserverEvent[];
  readonly counter: number;
}

export class ObserverEventBus {
  private readonly events: ObserverEvent[] = [];
  private counter = 0;

  serialize(): SerializedObserverEvents {
    return { events: [...this.events], counter: this.counter };
  }

  rehydrate(state: SerializedObserverEvents): void {
    this.events.length = 0;
    this.events.push(...state.events.map((e) => Object.freeze({ ...e })));
    this.counter = state.counter;
  }

  emit(
    kind: ObserverEventKind,
    phaseIndex: number,
    summary: string,
    extra?: Omit<ObserverEvent, 'eventId' | 'kind' | 'phaseIndex' | 'summary'>,
  ): ObserverEvent {
    const event: ObserverEvent = Object.freeze({
      eventId: `obs-${++this.counter}`,
      kind,
      phaseIndex,
      summary,
      ...extra,
    });
    this.events.push(event);
    if (this.events.length > MAX_EVENTS) {
      this.events.splice(0, this.events.length - MAX_EVENTS);
    }
    return event;
  }

  /** All events, newest first. */
  getAll(): readonly ObserverEvent[] {
    return [...this.events].reverse();
  }

  /** Events since a given phaseIndex (inclusive), newest first. */
  getSince(phaseIndex: number): readonly ObserverEvent[] {
    return this.events
      .filter(e => e.phaseIndex >= phaseIndex)
      .reverse();
  }

  /** Total events emitted (before eviction). */
  get totalEmitted(): number {
    return this.counter;
  }

  clear(): void {
    this.events.length = 0;
  }
}
