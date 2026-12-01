import { ActionType, AgentId, makeDecisionId } from '../../domain/types.js';
import { AgentDecision, createAgentDecision } from '../../domain/scene.js';
import { AgentContext } from './agent-context.js';
import { createSeededRng } from '../../rng/seeded-rng.js';
import { ROLE_ACTION_BIAS } from '../../domain/organization.js';
import { composeLine } from './dialogue-tr.js';

interface ActionWeight {
  readonly actionType: ActionType;
  readonly weight: number;
}

function computeActionWeights(context: AgentContext): ActionWeight[] {
  const { mood, activeGoals } = context.state;
  const { personalityTraits } = context.profile;

  const valence = mood.valence as number;
  const arousal = mood.arousal as number;
  const dominance = mood.dominance as number;

  // Derived mood composites
  const aggression = Math.max(0, (-valence + arousal) / 2);
  const fear = Math.max(0, (-valence - dominance) / 2);
  const cooperation = Math.max(0, (valence + personalityTraits.agreeableness) / 2);
  const withdrawal = Math.max(0, (-valence - arousal) / 2);
  const excitement = Math.max(0, (valence + arousal) / 2);

  // Relationship boosts: own edges toward participants only
  let coopBoost = 0;
  let aggroBoost = 0;
  for (const rel of context.participantRelationships) {
    const avg = ((rel.trust as number) + (rel.affinity as number)) / 2;
    if (avg > 0) coopBoost += avg * RELATION_BIAS;
    else aggroBoost += (-avg) * RELATION_BIAS;
  }

  // Siyasi/toplumsal hedef varsa sivil eylemlere hafif eğilim.
  // Dünya verisindeki hedefler Türkçe; yalnız İngilizce sözcüklere bakmak bu eğilimi hiç tetiklemiyordu.
  const hasPoliticalGoal = activeGoals.some((g) => {
    const d = g.description.toLocaleLowerCase('tr');
    return POLITICAL_WORDS.some((w) => d.includes(w));
  });

  const base = 0.05;

  return [
    { actionType: 'Speak',    weight: base + cooperation * 0.5 + excitement * 0.3 + coopBoost },
    { actionType: 'Whisper',  weight: base + fear * 0.3 + personalityTraits.machiavellianism * 0.3 },
    { actionType: 'Accuse',   weight: base + aggression * 0.4 + personalityTraits.psychopathy * 0.2 + aggroBoost },
    { actionType: 'Defend',   weight: base + Math.max(0, dominance) * 0.3 + personalityTraits.conscientiousness * 0.2 },
    { actionType: 'Propose',  weight: base + personalityTraits.openness * 0.3 + cooperation * 0.2 + (hasPoliticalGoal ? 0.2 : 0) },
    { actionType: 'Agree',    weight: base + cooperation * 0.4 + personalityTraits.agreeableness * 0.3 + coopBoost },
    { actionType: 'Disagree', weight: base + aggression * 0.2 + personalityTraits.neuroticism * 0.2 },
    { actionType: 'Threaten', weight: base + aggression * 0.3 + personalityTraits.machiavellianism * 0.3 },
    { actionType: 'Bribe',    weight: base + personalityTraits.machiavellianism * 0.4 + personalityTraits.psychopathy * 0.2 },
    { actionType: 'Reveal',   weight: base + personalityTraits.openness * 0.3 + cooperation * 0.2 },
    { actionType: 'Deceive',  weight: base + personalityTraits.machiavellianism * 0.4 + personalityTraits.psychopathy * 0.3 },
    { actionType: 'Observe',  weight: base + withdrawal * 0.4 + fear * 0.3 },
    { actionType: 'Leave',    weight: base + withdrawal * 0.5 + fear * 0.3 },
    { actionType: 'Join',     weight: base + cooperation * 0.3 + excitement * 0.2 },
  ];
}

/** İlişkinin eylem seçimine etkisi (0,1 iken dostluk/düşmanlık eylemi neredeyse hiç değiştirmiyordu) */
const RELATION_BIAS = 0.4;

const POLITICAL_WORDS = [
  'mayor', 'council', 'election',
  'başkan', 'belediye', 'konsey', 'meclis', 'seçim', 'aday', 'oy ', 'yönetim',
];

type TargetKind = 'coop' | 'hostile' | 'any' | null;

/** Hangi eylem bir muhatap ister; muhatap ilişkiye göre seçilir. */
export const ACTION_TARGET_KIND: Readonly<Record<ActionType, TargetKind>> = {
  Speak: 'any', Whisper: 'coop', Accuse: 'hostile', Defend: 'coop', Propose: 'any',
  Agree: 'coop', Disagree: 'hostile', Threaten: 'hostile', Bribe: 'any', Reveal: 'any',
  Deceive: 'hostile', Observe: null, Leave: null, Join: null,
};

/** Eylemlerin Türkçe adı (içerik metni ve anlatım için). */
export const ACTION_LABEL_TR: Readonly<Record<ActionType, string>> = {
  Speak: 'konuşuyor', Whisper: 'fısıldıyor', Accuse: 'suçluyor', Defend: 'savunuyor',
  Propose: 'öneri sunuyor', Agree: 'onaylıyor', Disagree: 'karşı çıkıyor',
  Threaten: 'tehdit ediyor', Bribe: 'rüşvet teklif ediyor', Reveal: 'bir bilgiyi açıklıyor',
  Deceive: 'yanıltıyor', Observe: 'izliyor', Leave: 'ayrılıyor', Join: 'sahneye katılıyor',
};

/**
 * Muhatap seçimi: işbirlikçi eylem en çok güvenilen/sevilen katılımcıya, düşmanca eylem en az
 * güvenilene yönelir; "any" rastgeledir. Yalnız sahnedeki diğer katılımcılar seçilebilir.
 */
/** Cevap eylemleri: sahnede az önce konuşan biri varsa çoğunlukla ona cevap verilir */
const REPLY_ACTIONS: ReadonlySet<ActionType> = new Set<ActionType>(['Agree', 'Disagree']);

function pickTarget(context: AgentContext, kind: TargetKind, rng: () => number, actionType?: ActionType): AgentId[] {
  if (kind === null) return [];
  const others = context.frame.participantIds.filter((id) => id !== context.agentId);
  if (others.length === 0) return [];
  if (actionType && REPLY_ACTIONS.has(actionType)) {
    const last = [...context.priorTurns].reverse().find((t) => t.agentId !== context.agentId
      && !['Observe', 'Leave', 'Join'].includes(t.actionType));
    if (last && others.includes(last.agentId) && rng() < 0.85) return [last.agentId];
  }
  if (kind === 'any') return [others[Math.floor(rng() * others.length)]!];
  const score = new Map<AgentId, number>();
  for (const rel of context.participantRelationships) {
    score.set(rel.toAgentId, ((rel.trust as number) + (rel.affinity as number)) / 2);
  }
  let best = others[0]!;
  let bestVal = -Infinity;
  for (const id of others) {
    const base = score.get(id) ?? 0;
    const val = (kind === 'coop' ? base : -base) + rng() * 0.05; // küçük gürültü: eşitlikte kilitlenmesin
    if (val > bestVal) { bestVal = val; best = id; }
  }
  return [best];
}

function weightedSelect(weights: ActionWeight[], rng: () => number): ActionType {
  const total = weights.reduce((sum, w) => sum + w.weight, 0);
  let cursor = rng() * total;
  for (const { actionType, weight } of weights) {
    cursor -= weight;
    if (cursor <= 0) return actionType;
  }
  return weights[weights.length - 1]!.actionType;
}

function deriveIntent(actionType: ActionType): 'truthful' | 'deceptive' | 'neutral' {
  if (actionType === 'Deceive' || actionType === 'Bribe') return 'deceptive';
  if (actionType === 'Accuse' || actionType === 'Threaten') return 'neutral';
  return 'truthful';
}

export class DeterministicFallbackEngine {
  generate(context: AgentContext, seed: number): AgentDecision {
    const rng = createSeededRng(seed);

    let weights = computeActionWeights(context);

    // Apply secret-role bias: boost preferred action types by +0.3 each
    if (context.secretRole !== null) {
      const biasedActions = new Set<string>(ROLE_ACTION_BIAS[context.secretRole]);
      weights = weights.map(w =>
        biasedActions.has(w.actionType)
          ? { actionType: w.actionType, weight: w.weight + 0.3 }
          : w,
      );
    }

    const actionType = weightedSelect(weights, rng);
    const intent = deriveIntent(actionType);
    const targets = pickTarget(context, ACTION_TARGET_KIND[actionType], rng, actionType);
    const targetName = targets.length > 0
      ? (context.participantNames?.get(targets[0]!) ?? (targets[0] as string))
      : null;
    let regard = 0;
    for (const rel of context.participantRelationships) {
      if (targets.length > 0 && rel.toAgentId === targets[0]) regard = ((rel.trust as number) + (rel.affinity as number)) / 2;
    }
    const goal = context.profile.publicGoals.find((g) => g.status === 'active')?.description ?? null;
    const line = composeLine({
      actionType, speechStyle: context.profile.speechStyle, publicGoal: goal, targetName,
      occupation: context.profile.occupation, sceneType: context.frame.sceneType, regard, rng,
      isReply: targets.length > 0 && context.priorTurns.some((t) => t.agentId === targets[0]
        && !['Observe', 'Leave', 'Join'].includes(t.actionType)),
    });
    // Biçim: "Konuşan → Muhatap (eylem): «söz»" — kim kime ne yaptı ve ne dedi tek satırda okunur
    const content = `${context.profile.name}${targetName ? ` → ${targetName}` : ''} (${ACTION_LABEL_TR[actionType]}): ${line}`;

    return createAgentDecision({
      decisionId: makeDecisionId(`fallback-${context.agentId}-${seed}`),
      sceneId: context.frame.sceneId,
      agentId: context.agentId,
      turnIndex: context.priorTurns.length,
      actionType,
      content,
      targets,
      intent,
      internalNote: `fallback seed=${seed}`,
      createdAt: context.clock,
    });
  }
}
