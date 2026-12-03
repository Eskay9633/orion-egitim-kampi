import { AgentId } from '../domain/types.js';
import { AgentProfile } from '../domain/agent.js';
import { ObserverEvent, ObserverEventKind } from '../simulation/observer-event.js';
import { locationNameTr, sceneLabelTr, townNameTr } from '../world/location-names.js';
import {
  HistoricalRecord,
  AgentLegacy,
  FameEntry,
  OrgHistoryEntry,
  LocationHistoryEntry,
  YearChronicle,
  HistoricalReport,
} from './historical-event.js';

// ============================================================
// Significance thresholds and fame multipliers
// ============================================================

const SIGNIFICANCE_THRESHOLD = 0.1;

const EVENT_SIGNIFICANCE: Partial<Record<ObserverEventKind, number>> = {
  'election-triggered':    0.90,
  'election-concluded':    0.85,
  'death-occurred':        0.85,
  'succession-triggered':  0.85,
  'veil-operation':        0.80,
  'beacon-investigation':  0.75,
  'birth-occurred':        0.20,
  // Okul: tarih kaydına yalnız seyrek olanlar girer (ders her gün olur, eşiğin altında kalır)
  'lesson-held':           0.05,
  'summary-given':         0.12,
  'book-borrowed':         0.05,
  'reading-club':          0.15,
  'market-day':            0.02,
  'math-lesson':           0.05,
  'complaint-filed':       0.30,
  'court-verdict':         0.55,
  'project-planned':       0.12,
  'project-blocker':       0.08,
  'project-delivered':     0.35,
  'borsa-lesson':          0.1,
  'borsa-order':           0.05,
  'oyun-tur':              0.05,
  'oyun-hakem':            0.05,
  'oyun-sampiyon':         0.5,
  'kriz-basladi':          0.6,
  'kriz-karar':            0.3,
  'kriz-degerlendirme':    0.2,
  'lab-deney':             0.05,
  'lab-rapor':             0.4,
  'okul-hazirlik':         0.05,
  'bilgi-yarismasi':       0.3,
  'tv-yayin':              0.02,
  'tv-duzeltme':           0.2,
  'turist-grubu':          0.1,
  'av-izni':               0.05,
  'siparis-verildi':       0.01,
  'siparis-gecikme':       0.03,
};

const FAME_MULTIPLIERS: Partial<Record<ObserverEventKind, number>> = {
  'election-triggered':    5.0,
  'election-concluded':    5.0,
  'death-occurred':        3.0,
  'succession-triggered':  3.0,
  'veil-operation':        2.0,
  'beacon-investigation':  2.0,
  'scene-resolved':        1.0,
  'birth-occurred':        0.5,
};

const SCENE_SIGNIFICANCE: Readonly<Record<string, number>> = {
  Conflict: 0.45, Investigation: 0.35, ElectionDebate: 0.40, Negotiation: 0.25, PrivateMeeting: 0.18,
};

/** Eski (İngilizce) özetlerden sahne türü: "Conflict at town-hall (3 participants)" */
function legacySceneType(summary: string): string | undefined {
  return summary.match(/^(\w+) at /)?.[1];
}

function sceneTypeOf(event: ObserverEvent): string | undefined {
  return event.sceneType ?? legacySceneType(event.summary);
}

function sceneSignificance(event: ObserverEvent): number {
  return SCENE_SIGNIFICANCE[sceneTypeOf(event) ?? ''] ?? 0.05;
}

// ============================================================
// HistoricalEventEngine
// ============================================================

export interface SerializedHistoricalState {
  readonly records: readonly HistoricalRecord[];
  readonly fameScores: readonly (readonly [AgentId, number])[];
  readonly agentNames: readonly (readonly [AgentId, string])[];
  readonly agentOccupations: readonly (readonly [AgentId, string])[];
  readonly agentBackstories: readonly (readonly [AgentId, string])[];
  readonly agentAlive: readonly (readonly [AgentId, boolean])[];
  readonly legacies: readonly (readonly [AgentId, AgentLegacy])[];
  readonly orgHistories: readonly (readonly [string, OrgHistoryEntry])[];
  readonly locationHistories: readonly (readonly [string, LocationHistoryEntry])[];
  readonly seenEventIds: readonly string[];
  readonly recordCounter: number;
}

export class HistoricalEventEngine {
  private readonly records: HistoricalRecord[] = [];
  private readonly fameScores = new Map<AgentId, number>();

  // Agent name cache — populated as profiles are encountered
  private readonly agentNames = new Map<AgentId, string>();
  private readonly agentOccupations = new Map<AgentId, string>();
  private readonly agentBackstories = new Map<AgentId, string>();
  private readonly agentAlive = new Map<AgentId, boolean>();

  private readonly legacies = new Map<AgentId, AgentLegacy>();
  private readonly orgHistories = new Map<string, OrgHistoryEntry>();
  private readonly locationHistories = new Map<string, LocationHistoryEntry>();

  private readonly seenEventIds = new Set<string>();
  private recordCounter = 0;

  /** Kayıt için tam durum (Map/Set → dizi) */
  serialize(): SerializedHistoricalState {
    return {
      records: [...this.records],
      fameScores: [...this.fameScores],
      agentNames: [...this.agentNames],
      agentOccupations: [...this.agentOccupations],
      agentBackstories: [...this.agentBackstories],
      agentAlive: [...this.agentAlive],
      legacies: [...this.legacies],
      orgHistories: [...this.orgHistories],
      locationHistories: [...this.locationHistories],
      seenEventIds: [...this.seenEventIds],
      recordCounter: this.recordCounter,
    };
  }

  rehydrate(state: SerializedHistoricalState): void {
    const fill = <K, V>(m: Map<K, V>, xs: readonly (readonly [K, V])[]) => { m.clear(); for (const [k, v] of xs) m.set(k, v); };
    this.records.length = 0;
    this.records.push(...state.records.map((r) => Object.freeze({ ...r })));
    fill(this.fameScores, state.fameScores);
    fill(this.agentNames, state.agentNames);
    fill(this.agentOccupations, state.agentOccupations);
    fill(this.agentBackstories, state.agentBackstories);
    fill(this.agentAlive, state.agentAlive);
    fill(this.legacies, state.legacies);
    fill(this.orgHistories, state.orgHistories);
    fill(this.locationHistories, state.locationHistories);
    this.seenEventIds.clear();
    for (const id of state.seenEventIds) this.seenEventIds.add(id);
    this.recordCounter = state.recordCounter;
  }

  // --------------------------------------------------------
  // Ingest a single event (call after each events.emit)
  // --------------------------------------------------------

  ingestEvent(
    event: ObserverEvent,
    profileLookup: (id: AgentId) => AgentProfile | undefined,
    phasesPerYear: number,
  ): void {
    if (this.seenEventIds.has(event.eventId)) return;
    this.seenEventIds.add(event.eventId);

    // Cache any new agent names
    for (const agentId of event.agentIds ?? []) {
      if (!this.agentNames.has(agentId)) {
        const p = profileLookup(agentId);
        if (p) {
          this.agentNames.set(agentId, p.name);
          this.agentOccupations.set(agentId, p.occupation);
          this.agentBackstories.set(agentId, p.backstory);
          this.agentAlive.set(agentId, true);
        }
      }
    }

    const significance = this.computeSignificance(event);
    if (significance < SIGNIFICANCE_THRESHOLD) return;

    const year = Math.floor(event.phaseIndex / phasesPerYear) + 1;
    const dayWithinYear = event.phaseIndex % phasesPerYear;
    const day = Math.floor(dayWithinYear / 4) + 1;

    const record: HistoricalRecord = Object.freeze({
      recordId: `hist-${++this.recordCounter}`,
      phaseIndex: event.phaseIndex,
      day,
      year,
      title: this.generateTitle(event),
      description: event.summary,
      involvedAgentIds: Object.freeze([...(event.agentIds ?? [])]),
      involvedOrgId: event.orgId,
      significanceScore: significance,
      eventKind: event.kind,
      locationId: event.locationId,
    });

    this.records.push(record);

    // Update fame
    const multiplier = FAME_MULTIPLIERS[event.kind] ?? 1.0;
    for (const agentId of record.involvedAgentIds) {
      const current = this.fameScores.get(agentId) ?? 0;
      this.fameScores.set(agentId, Math.min(100, current + significance * multiplier));
    }

    // Handle death → create/update legacy
    if (event.kind === 'death-occurred') {
      for (const agentId of event.agentIds ?? []) {
        this.agentAlive.set(agentId, false);
        this.createLegacy(agentId, event.phaseIndex);
      }
    }

    // Update org history
    if (event.orgId) {
      const key = String(event.orgId);
      const existing = this.orgHistories.get(key);
      this.orgHistories.set(key, {
        orgId: key,
        recordIds: existing
          ? [...existing.recordIds, record.recordId]
          : [record.recordId],
      });
    }

    // Update location history
    if (event.locationId) {
      const key = String(event.locationId);
      const existing = this.locationHistories.get(key);
      this.locationHistories.set(key, {
        locationId: key,
        recordIds: existing
          ? [...existing.recordIds, record.recordId]
          : [record.recordId],
      });
    }
  }

  // --------------------------------------------------------
  // Bulk ingest from event bus (for post-hoc analysis)
  // Processes only events not already seen.
  // --------------------------------------------------------

  ingestAll(
    events: readonly ObserverEvent[],
    profileLookup: (id: AgentId) => AgentProfile | undefined,
    phasesPerYear: number,
  ): void {
    // Events from getAll() arrive newest-first; process oldest-first for chronology
    const ordered = [...events].sort((a, b) => a.phaseIndex - b.phaseIndex);
    for (const ev of ordered) {
      this.ingestEvent(ev, profileLookup, phasesPerYear);
    }
  }

  // --------------------------------------------------------
  // Timeline queries
  // --------------------------------------------------------

  getTimeline(): readonly HistoricalRecord[] {
    return [...this.records].sort((a, b) => a.phaseIndex - b.phaseIndex);
  }

  getSignificantEvents(minSignificance = 0.5): readonly HistoricalRecord[] {
    return this.records
      .filter(r => r.significanceScore >= minSignificance)
      .sort((a, b) => b.significanceScore - a.significanceScore);
  }

  getTimelineForYear(year: number, phasesPerYear: number): readonly HistoricalRecord[] {
    const start = (year - 1) * phasesPerYear;
    const end = year * phasesPerYear;
    return this.records
      .filter(r => r.phaseIndex >= start && r.phaseIndex < end)
      .sort((a, b) => a.phaseIndex - b.phaseIndex);
  }

  getTimelineSince(phaseIndex: number): readonly HistoricalRecord[] {
    return this.records
      .filter(r => r.phaseIndex >= phaseIndex)
      .sort((a, b) => a.phaseIndex - b.phaseIndex);
  }

  // --------------------------------------------------------
  // Fame leaderboard
  // --------------------------------------------------------

  getFameLeaderboard(limit = 20): readonly FameEntry[] {
    const entries: FameEntry[] = [];
    for (const [agentId, score] of this.fameScores) {
      if (score <= 0) continue;
      entries.push({
        agentId,
        name: this.agentNames.get(agentId) ?? String(agentId),
        occupation: this.agentOccupations.get(agentId) ?? 'Unknown',
        fameScore: Math.round(score * 100) / 100,
        isAlive: this.agentAlive.get(agentId) ?? true,
      });
    }
    return entries.sort((a, b) => b.fameScore - a.fameScore).slice(0, limit);
  }

  // --------------------------------------------------------
  // Legacies
  // --------------------------------------------------------

  getLegacy(agentId: AgentId): AgentLegacy | undefined {
    return this.legacies.get(agentId);
  }

  getAllLegacies(): readonly AgentLegacy[] {
    return [...this.legacies.values()].sort((a, b) => b.fameScore - a.fameScore);
  }

  // --------------------------------------------------------
  // Chronicles
  // --------------------------------------------------------

  generateChronicle(year: number, phasesPerYear: number): YearChronicle {
    const yearRecords = this.getTimelineForYear(year, phasesPerYear)
      .slice()
      .sort((a, b) => b.significanceScore - a.significanceScore);

    if (yearRecords.length === 0) {
      return {
        year,
        text: `${year}. yıl: Kayda değer bir olay olmadan sakin geçen bir yıl.`,
        significantEventCount: 0,
      };
    }

    const lines = [`${year}. yıl:`];
    for (const rec of yearRecords.slice(0, 5)) {
      lines.push(`  ${rec.title}. ${rec.description}`);
    }
    if (yearRecords.length > 5) {
      lines.push(`  ...ve ${yearRecords.length - 5} olay daha.`);
    }

    return {
      year,
      text: lines.join('\n'),
      significantEventCount: yearRecords.length,
    };
  }

  generateAllChronicles(phasesPerYear: number): readonly YearChronicle[] {
    const maxPhase = this.records.reduce((m, r) => Math.max(m, r.phaseIndex), 0);
    const maxYear = Math.floor(maxPhase / phasesPerYear) + 1;
    const chronicles: YearChronicle[] = [];
    for (let y = 1; y <= maxYear; y++) {
      chronicles.push(this.generateChronicle(y, phasesPerYear));
    }
    return chronicles;
  }

  // --------------------------------------------------------
  // Org and location history
  // --------------------------------------------------------

  getOrgHistory(orgId: string): OrgHistoryEntry | undefined {
    return this.orgHistories.get(orgId);
  }

  getAllOrgHistories(): readonly OrgHistoryEntry[] {
    return [...this.orgHistories.values()].sort((a, b) => b.recordIds.length - a.recordIds.length);
  }

  getLocationHistory(locationId: string): LocationHistoryEntry | undefined {
    return this.locationHistories.get(locationId);
  }

  getAllLocationHistories(): readonly LocationHistoryEntry[] {
    return [...this.locationHistories.values()].sort((a, b) => b.recordIds.length - a.recordIds.length);
  }

  // --------------------------------------------------------
  // Summary report
  // --------------------------------------------------------

  generateReport(phasesPerYear: number): HistoricalReport {
    const maxPhase = this.records.reduce((m, r) => Math.max(m, r.phaseIndex), 0);
    const totalYears = this.records.length === 0 ? 0 : Math.floor(maxPhase / phasesPerYear) + 1;

    const topFame = this.getFameLeaderboard(1)[0];
    const deceased = this.getAllLegacies();
    const mostFamousDeceased = deceased[0];
    const mostSignificant = this.getSignificantEvents(0.5)[0];
    const biggestConflict = this.records
      .filter(r => r.eventKind === 'scene-resolved' && r.title.includes('Conflict'))
      .sort((a, b) => b.significanceScore - a.significanceScore)[0];

    const electionCount = this.records.filter(r => r.eventKind === 'election-triggered').length;
    const deathCount = this.records.filter(r => r.eventKind === 'death-occurred').length;
    const birthCount = this.records.filter(r => r.eventKind === 'birth-occurred').length;
    const veilCount = this.records.filter(r => r.eventKind === 'veil-operation').length;
    const beaconCount = this.records.filter(r => r.eventKind === 'beacon-investigation').length;

    return Object.freeze({
      totalRecords: this.records.length,
      totalYears,
      topFameEntry: topFame,
      mostFamousDeceased,
      mostSignificantEvent: mostSignificant,
      biggestConflict,
      electionCount,
      deathCount,
      birthCount,
      veilOperationCount: veilCount,
      beaconInvestigationCount: beaconCount,
      legacyCount: this.legacies.size,
    });
  }

  // --------------------------------------------------------
  // Accessors for raw counts (used by tests)
  // --------------------------------------------------------

  get totalRecords(): number { return this.records.length; }
  get totalLegacies(): number { return this.legacies.size; }

  // --------------------------------------------------------
  // Private helpers
  // --------------------------------------------------------

  private computeSignificance(event: ObserverEvent): number {
    if (event.kind === 'scene-resolved') return sceneSignificance(event);
    return EVENT_SIGNIFICANCE[event.kind] ?? 0.25;
  }

  private generateTitle(event: ObserverEvent): string {
    const firstAgent = event.agentIds?.[0];
    const name = firstAgent ? (this.agentNames.get(firstAgent) ?? '') : '';

    switch (event.kind) {
      case 'election-triggered':    return `Seçim: ${townNameTr(String(event.townId ?? 'safak'))}`;
      case 'election-concluded':    return `Seçim sonuçlandı: ${townNameTr(String(event.townId ?? 'safak'))}`;
      case 'death-occurred':        return name ? `${name} hayatını kaybetti` : 'Bir vatandaş hayatını kaybetti';
      case 'birth-occurred':        return 'Yeni bir vatandaş doğdu';
      case 'veil-operation':        return 'Perde ağı operasyonu';
      case 'beacon-investigation':  return 'Fener soruşturması';
      case 'succession-triggered':  return 'Halef krizi';
      case 'lesson-held':           return 'Türkçe dersi';
      case 'summary-given':         return 'Özet dersi';
      case 'book-borrowed':         return 'Kütüphane';
      case 'reading-club':          return 'Okuma kulübü';
      case 'market-day':            return 'Pazar';
      case 'math-lesson':           return 'Matematik dersi';
      case 'complaint-filed':       return 'Şikâyet';
      case 'court-verdict':         return 'Mahkeme kararı';
      case 'project-planned':       return 'Yeni proje';
      case 'project-blocker':       return 'Projede engel';
      case 'project-delivered':     return 'Proje teslimi';
      case 'borsa-lesson':          return 'Borsa dersi';
      case 'borsa-order':           return 'Borsa emri';
      case 'oyun-tur':              return 'Oyun Kulübü turu';
      case 'oyun-hakem':            return 'Hakem kararı';
      case 'oyun-sampiyon':         return 'Dama şampiyonu';
      case 'kriz-basladi':          return 'Kriz';
      case 'kriz-karar':            return 'Kriz kararı';
      case 'kriz-degerlendirme':    return 'Kriz değerlendirmesi';
      case 'lab-deney':             return 'Deney';
      case 'lab-rapor':             return 'Enstitü raporu';
      case 'okul-hazirlik':         return 'Yarışma hazırlık dersi';
      case 'bilgi-yarismasi':       return 'Bilgi yarışması';
      case 'tv-yayin':              return 'Kasaba TV';
      case 'tv-duzeltme':           return 'TV düzeltmesi';
      case 'turist-grubu':          return 'Turist grubu';
      case 'av-izni':               return 'Av izni';
      case 'siparis-verildi':       return 'Sipariş';
      case 'siparis-gecikme':       return 'Sipariş gecikmesi';
      case 'scene-resolved': {
        const st = sceneTypeOf(event);
        const legacyLoc = event.summary.match(/^\w+ at (.+?) \(/)?.[1];
        const loc = event.locationId ? String(event.locationId) : (legacyLoc ?? 'bilinmeyen yer');
        return `${st ? sceneLabelTr(st) : 'Sahne'} — ${locationNameTr(loc)}`;
      }
      default:
        return event.summary.slice(0, 60);
    }
  }

  private createLegacy(agentId: AgentId, deathPhase: number): void {
    const name = this.agentNames.get(agentId) ?? String(agentId);
    const occupation = this.agentOccupations.get(agentId) ?? 'Unknown';
    const backstory = this.agentBackstories.get(agentId) ?? '';
    const fameScore = this.fameScores.get(agentId) ?? 0;
    const significantEventCount = this.records.filter(
      r => r.involvedAgentIds.includes(agentId) && r.significanceScore >= 0.4,
    ).length;

    this.legacies.set(agentId, {
      agentId,
      name,
      occupation,
      deathPhase,
      fameScore: Math.round(fameScore * 100) / 100,
      significantEventCount,
      backstory,
    });
  }
}
