/**
 * Adliye (P24, 2026-11-30): kasaba yasaları, şikâyet, tanık ifadesi, hâkim kararı.
 *
 * Sahnelerde tehdit, rüşvet teklifi ya da suçlama olunca mağdur (kişiliğine göre) şikâyet edebilir. Dava ertesi
 * hafta içi sabahı Adliye'de görülür. Tanıklar o sahnede bulunanlardır; ifade verirler. Sanığa yakın ve hesapçı bir
 * tanık yalan söyleyebilir ("öyle bir şey olmadı") — ifadeler çelişir. Hâkim kararı YASA METNİNE göre verir:
 * mağdurun ifadesi + doğrulayan tanıklar yalanlayanlardan çoksa yasa uygulanır.
 * Yasa metinleri sabittir; her dava hangi yasaya, hangi olaya, hangi ifadelere dayandığını taşır (veri üretimi için).
 */
import { AgentId, ActionType, LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import { SceneOutcome } from '../../domain/scene.js';
import { Relationship } from '../../domain/relationship.js';
import { EduAgent } from '../education/education-engine.js';

export const COURT_LOCATION: LocationId = makeLocationId('adliye_sf');
export const JUDGE_JOB = 'Hâkim';
const LOG_MAX = 3000;

export interface TownLaw { readonly lawId: string; readonly act: ActionType; readonly text: string; readonly penalty: string }

export const TOWN_LAWS: readonly TownLaw[] = Object.freeze([
  { lawId: 'Y1', act: 'Threaten', text: 'Bir kasabalıyı tehdit eden kişi bir hafta kamu hizmeti yapar.', penalty: 'bir hafta kamu hizmeti' },
  { lawId: 'Y2', act: 'Bribe', text: 'Rüşvet teklif eden kişi 500 TL para cezası öder.', penalty: '500 TL para cezası' },
  { lawId: 'Y3', act: 'Accuse', text: 'Bir başkasını herkesin önünde kanıtsız suçlayan kişi ondan açıkça özür diler.', penalty: 'açıkça özür dilemek' },
]);

const ACT_TR: Readonly<Partial<Record<ActionType, string>>> = { Threaten: 'tehdit', Bribe: 'rüşvet', Accuse: 'kanıtsız suçlama' };

export interface Testimony { readonly witness: AgentId; readonly says: 'oldu' | 'olmadi' | 'gormedim' }

export interface CourtCase {
  readonly caseId: number;
  readonly lawId: string;
  readonly accused: AgentId;
  readonly complainant: AgentId;
  readonly sceneDay: number;
  readonly place: LocationId;
  readonly said: string;
  readonly testimonies: readonly Testimony[];
  readonly hearingDay: number;
  readonly verdict?: 'suclu' | 'beraat';
  readonly reason?: string;
}

export interface CourtEvent {
  readonly kind: 'complaint-filed' | 'court-verdict';
  readonly summary: string;
  readonly agentIds: readonly AgentId[];
  readonly locationId: LocationId;
}

export interface SerializedCourtState { readonly cases: readonly CourtCase[]; readonly nextCase: number }

export class CourtEngine {
  private cases: CourtCase[] = [];
  private nextCase = 1;

  /** Sahne sonrası: yasaya giren eylemlerde mağdurun şikâyeti (kişiliğe göre; sonuç önceden yazılmaz) */
  observe(params: {
    clock: PhaseClock; outcome: SceneOutcome; agents: ReadonlyMap<AgentId, EduAgent>;
    relationship: (from: AgentId, to: AgentId) => Relationship | undefined; rng: () => number;
  }): CourtEvent[] {
    const { clock, outcome, agents, relationship, rng } = params;
    if (![...agents.values()].some(a => a.state.isAlive && a.profile.occupation === JUDGE_JOB)) return [];
    const events: CourtEvent[] = [];
    for (const act of outcome.orderedActions) {
      const law = TOWN_LAWS.find(l => l.act === act.actionType);
      const victim = act.targets[0];
      if (!law || !victim) continue;
      const v = agents.get(victim);
      if (!v) continue;
      const p = v.profile.personalityTraits;
      const chance = (law.act === 'Accuse' ? 0.08 : 0.25)
        + Math.max(0, p.conscientiousness - 0.5) * 0.6 + Math.max(0, 0.5 - p.agreeableness) * 0.6;
      if (rng() >= chance) continue;
      // Hâkim kendi göreceği davada tanık olamaz
      const witnesses = outcome.participantIds.filter(id => id !== act.agentId && id !== victim
        && agents.get(id)?.profile.occupation !== JUDGE_JOB);
      const testimonies: Testimony[] = witnesses.map(w => {
        const wa = agents.get(w);
        const rel = relationship(w, act.agentId);
        const close = rel ? ((rel.trust as number) + (rel.affinity as number)) / 2 > 0.1 : false;
        const m = wa?.profile.personalityTraits.machiavellianism ?? 0;
        // Yalan ifade: sanığa yakın ve biraz hesapçı (dünya verisinde hesapçılık en çok ~0,41) ya da yalnız hesapçı
        if ((close && m >= 0.3 && rng() < 0.6) || (m >= 0.38 && rng() < 0.3)) return { witness: w, says: 'olmadi' as const };
        return { witness: w, says: rng() < 0.15 ? 'gormedim' as const : 'oldu' as const };
      });
      let hearing = clock.day + 1;
      while (hearing % 7 >= 5) hearing++;
      const c: CourtCase = { caseId: this.nextCase++, lawId: law.lawId, accused: act.agentId, complainant: victim,
        sceneDay: clock.day, place: outcome.location, said: act.content, testimonies, hearingDay: hearing };
      this.cases.push(c);
      events.push({ kind: 'complaint-filed', locationId: COURT_LOCATION, agentIds: [victim, act.agentId],
        summary: `${v.profile.name} şikâyetçi oldu (${law.lawId}: ${ACT_TR[law.act]}); dava ${hearing}. gün` });
    }
    if (this.cases.length > LOG_MAX) this.cases.splice(0, this.cases.length - LOG_MAX);
    return events;
  }

  /** Sabah duruşmaları: hâkim yasayı uygular */
  step(params: { clock: PhaseClock; agents: ReadonlyMap<AgentId, EduAgent> }): CourtEvent[] {
    const { clock, agents } = params;
    if (clock.phase !== 'Morning') return [];
    const judge = [...agents.values()].find(a => a.state.isAlive && a.profile.occupation === JUDGE_JOB);
    if (!judge) return [];
    const events: CourtEvent[] = [];
    const name = (id: AgentId) => agents.get(id)?.profile.name ?? (id as string);
    this.cases = this.cases.map(c => {
      if (c.verdict || c.hearingDay !== clock.day) return c;
      const law = TOWN_LAWS.find(l => l.lawId === c.lawId)!;
      const yes = c.testimonies.filter(t => t.says === 'oldu').length;
      const no = c.testimonies.filter(t => t.says === 'olmadi').length;
      const guilty = 1 + yes > no;
      const reason = guilty
        ? `${law.text} Şikâyetçi ve ${yes} tanık olayı doğruladı${no ? `, ${no} tanık yalanladı` : ''}; ${name(c.accused)} için karar: ${law.penalty}.`
        : `Olayı doğrulayan yeterli ifade yok (${yes} doğrulayan, ${no} yalanlayan); ${name(c.accused)} beraat etti.`;
      events.push({ kind: 'court-verdict', locationId: COURT_LOCATION, agentIds: [judge.profile.agentId, c.accused, c.complainant],
        summary: `Hâkim ${judge.profile.name}: ${name(c.accused)} ${guilty ? `suçlu bulundu (${law.penalty})` : 'beraat etti'}` });
      return { ...c, verdict: guilty ? 'suclu' as const : 'beraat' as const, reason };
    });
    return events;
  }

  getCases(): readonly CourtCase[] { return this.cases; }
  serialize(): SerializedCourtState { return { cases: [...this.cases], nextCase: this.nextCase }; }
  rehydrate(s: SerializedCourtState): void { this.cases = [...s.cases]; this.nextCase = s.nextCase; }
}
