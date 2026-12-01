/**
 * Türkçe diyalog üreticisi (2026-11-29) — model kapalıyken ajanların söylediği cümleler.
 *
 * Önceden yedek motorun "konuşması" tek satırdı: "[Faruk Koç] whispers." Model (WebLLM) yokken
 * kasabada hiç cümle kurulmuyordu. Bu modül yapay zeka kullanmadan, belirlenimci olarak kurar:
 * - eylem türü (suçlama, savunma, öneri...) cümlenin işini belirler,
 * - konuşma üslubu (assertive, precise, empathetic, guarded, inquisitive, measured) girişini,
 * - ajanın AÇIK hedefi konuyu (gizli hedef asla söylenmez — gizlilik süzgeciyle aynı kural),
 * - muhatapla ilişki tonu (sıcak / mesafeli),
 * - aldatma ve rüşvette söz masumdur; niyet yalnız kaydın intent alanındadır.
 * Ad ekleri (Faruk'u / Faruk'a) ünlü uyumu ister; yanlış ek yazmamak için ad yalnız hitapta
 * ("Meryem, ...") ve ekten bağımsız kalıplarda kullanılır.
 */
import { ActionType } from '../../domain/types.js';

export interface DialogueInput {
  readonly actionType: ActionType;
  readonly speechStyle: string;
  /** Konuşanın açık hedefi (yoksa null) */
  readonly publicGoal: string | null;
  /** Muhatabın adı (muhatap yoksa null) */
  readonly targetName: string | null;
  /** Konuşanın meslek adı */
  readonly occupation: string;
  readonly sceneType: string;
  /** Muhatap hakkındaki görüş [-1, 1] (güven+yakınlık ortalaması) */
  readonly regard: number;
  /** Muhatap bu sahnede az önce konuştu mu (cevap mı, yoksa konuyu ilk açan mı) */
  readonly isReply?: boolean;
  readonly rng: () => number;
}

/** Sahnede kimse konuşmadan verilen onay/ret: "Haklısın" denecek bir söz yok */
const NON_REPLY: Readonly<Partial<Record<ActionType, readonly string[]>>> = {
  Agree: ['Bu konuda senin yanındayım.', 'Geçen gün söylediklerini düşündüm; haklıydın.'],
  Disagree: ['Geçen gün söylediklerine hâlâ katılmıyorum.', 'Senin yaklaşımın bana doğru gelmiyor.'],
};

const pick = <T>(xs: readonly T[], rng: () => number): T => xs[Math.floor(rng() * xs.length)]!;

/** Üsluba göre giriş sözü (bazen hiç giriş yok: her cümle kalıpla başlamasın) */
const STYLE_OPENERS: Readonly<Record<string, readonly string[]>> = {
  assertive:   ['Açık konuşacağım:', 'Lafı dolandırmayalım:', 'Net olayım:'],
  precise:     ['Verilere bakarsak,', 'Somut konuşalım:', 'Tam olarak şunu söylüyorum:'],
  empathetic:  ['Seni anlıyorum,', 'Hepimiz yorgunuz, biliyorum;', 'Kırmak istemem ama'],
  guarded:     ['Bunu aramızda tutalım:', 'Fazla söylemeyeceğim, yalnız şu:', 'Kulak çok, dikkatli olalım:'],
  inquisitive: ['Merak ediyorum:', 'Bir soru soracağım:', 'Şunu bir düşünelim:'],
  measured:    ['Sakin olalım:', 'Adım adım gidelim:', 'Dengeli bakalım:'],
};

const OPENER_ACTIONS: ReadonlySet<ActionType> = new Set<ActionType>(['Speak', 'Propose', 'Disagree', 'Reveal']);

/** Hedef cümlesi: hedef metni olduğu gibi tırnak içinde (ek gerektirmez) */
const goalPhrase = (g: string | null): string => (g ? `«${g}»` : 'kasabanın geleceği');

type Tpl = (v: { to: string; goal: string; job: string; warm: boolean }) => string;

const LINES: Readonly<Record<ActionType, readonly Tpl[]>> = {
  Speak: [
    ({ goal }) => `Bence önceliğimiz ${goal} olmalı.`,
    ({ job }) => `${job} olarak her gün görüyorum: işler göründüğü kadar kolay değil.`,
    ({ goal }) => `${goal} konusunda konuşmadan bu kasaba ilerlemez.`,
    () => `Son günlerde herkes aynı şeyi soruyor: bundan sonra ne olacak?`,
  ],
  Whisper: [
    () => `Sana bir şey söyleyeceğim ama kimse duymasın.`,
    () => `Bu akşam olanları gördün mü? Herkes bir şey saklıyor.`,
    ({ goal }) => `${goal} için desteğine ihtiyacım var; şimdilik aramızda kalsın.`,
  ],
  Accuse: [
    () => `Bu işin arkasında senin olduğunu biliyorum.`,
    () => `Söylediklerinle yaptıkların birbirini tutmuyor.`,
    () => `Herkesin önünde soruyorum: neden gerçeği saklıyorsun?`,
    () => `Kasabaya verdiğin zararın hesabını vereceksin.`,
  ],
  Defend: [
    () => `Haksızlık ediyorsunuz; bu kişinin sözüne ben kefilim.`,
    () => `Dinlemeden hüküm vermeyelim, önce kanıt görelim.`,
    ({ warm }) => warm ? `Yıllardır tanırım, böyle bir şey yapmaz.` : `Sevmem ama adil olalım: emeğini görmezden gelemeyiz.`,
  ],
  Propose: [
    ({ goal }) => `Önerim şu: ${goal} için küçük bir çalışma grubu kuralım.`,
    () => `Gelin bir deneme yapalım; bir hafta sonra sonuca birlikte bakarız.`,
    ({ goal }) => `${goal} için kaynak ayırırsak herkes kazanır.`,
  ],
  Agree: [
    () => `Haklısın, ben de aynı fikirdeyim.`,
    ({ warm }) => warm ? `Bu konuda arkandayım.` : `Bu sefer seninle aynı yerdeyim.`,
    () => `Mantıklı; bunu destekliyorum.`,
  ],
  Disagree: [
    () => `Katılmıyorum; bu plan bedelini ödeyecek olanları hesaba katmıyor.`,
    () => `Bence yanılıyorsun, sonuçları düşündün mü?`,
    ({ goal }) => `Böyle giderse ${goal} hiç gerçekleşmez.`,
  ],
  Threaten: [
    () => `Bu yoldan dönmezsen olacaklardan ben sorumlu değilim.`,
    () => `Sabrımı zorlama; elimde senin hakkında epey şey var.`,
    () => `Bir daha karşıma çıkarsan bunu herkes duyar.`,
  ],
  Bribe: [
    () => `Bu iyiliği unutmam; karşılığını fazlasıyla görürsün.`,
    () => `Biraz esneklik gösterirsen ikimiz de rahat ederiz.`,
    () => `Masada senin için de bir pay var, düşün.`,
  ],
  Reveal: [
    () => `Artık saklamanın anlamı yok: kayıtlarda tutmayan rakamlar var.`,
    () => `Herkesin bilmesi gereken bir şey var; dün gece toplantı yapıldı.`,
    ({ job }) => `${job} olarak gördüklerimi anlatmam gerek.`,
  ],
  Deceive: [
    () => `Merak etme, her şey yolunda; ben ilgileniyorum.`,
    () => `O gece buralarda değildim, yanlış hatırlıyorsun.`,
    () => `Tamamen senin iyiliğin için söylüyorum.`,
  ],
  Observe: [
    () => `(Sessizce dinliyor, kimin ne söylediğini aklında tutuyor.)`,
  ],
  Leave: [
    () => `Benim için bu kadarı yeter, kalkıyorum.`,
    () => `(Bir şey demeden ayrılıyor.)`,
  ],
  Join: [
    () => `Ben de buradayım; neyi konuşuyoruz?`,
    () => `Kusura bakmayın, geç kaldım.`,
  ],
};

/** Ajanın söylediği cümle (sahne içi konuşma metni). */
export function composeLine(input: DialogueInput): string {
  const { actionType, speechStyle, rng } = input;
  const warm = input.regard > 0.1;
  const nonReply = !input.isReply ? NON_REPLY[actionType] : undefined;
  const tpl: Tpl = nonReply ? (() => pick(nonReply, rng)) : pick(LINES[actionType], rng);
  const body = tpl({ to: input.targetName ?? '', goal: goalPhrase(input.publicGoal), job: input.occupation, warm });
  if (body.startsWith('(')) return body; // sessiz eylem: hitap ve giriş yok

  // Giriş sözü yalnız fikir bildiren eylemlerde ve iki nokta içermeyen cümlelerde: "Merak ediyorum:
  // Ben de buradayım" ya da "Şunu düşünelim: Önerim şu:" gibi uyumsuz birleşimler olmasın
  const openers = OPENER_ACTIONS.has(actionType) && !body.includes(':') ? (STYLE_OPENERS[speechStyle] ?? []) : [];
  const useOpener = openers.length > 0 && rng() < 0.45;
  const opener = useOpener ? pick(openers, rng) + ' ' : '';
  const vocative = input.targetName && rng() < 0.7 ? `${firstName(input.targetName)}, ` : '';
  // Girişten sonra cümle küçük harfle sürer ("kırmak istemem ama dinlemeden..."); hitaptan sonra da
  // Meslek adıyla başlayan cümle küçültülmez ("Küçük İşletme Sahibi olarak...")
  const keep = (t: string) => (t.startsWith(input.occupation) ? t : lowerFirstTr(t));
  const rest = opener ? opener + keep(body) : body;
  return capitalizeTr(vocative ? vocative + (opener ? lowerFirstTr(rest) : keep(rest)) : rest);
}

const firstName = (full: string): string => full.split(/\s+/)[0] ?? full;

function lowerFirstTr(s: string): string {
  if (s.startsWith('«')) return s;
  return s.charAt(0).toLocaleLowerCase('tr') + s.slice(1);
}

function capitalizeTr(s: string): string {
  return s.charAt(0).toLocaleUpperCase('tr') + s.slice(1);
}

/** Sahne durum cümleleri (Türkçe) */
export const SITUATION_TR: Readonly<Record<string, string>> = {
  Conversation: 'gündelik bir buluşma sohbete dönüyor.',
  Conflict: 'çatışan çıkarlar yüzünden gerginlik su yüzüne çıkıyor.',
  Negotiation: 'taraflar ortak bir yol bulmak için baş başa görüşüyor.',
  CouncilMeeting: 'meclis kasabanın işlerini görüşmek üzere toplanıyor.',
  ElectionDebate: 'adaylar halkın önünde karşı karşıya geliyor.',
  SocialGathering: 'kasaba halkı ortak bir yerde bir araya geliyor.',
  Investigation: 'cevap bekleyen sorular var ve biri onları soracak.',
  Announcement: 'halkın bilmesi gereken bir şey var.',
  PrivateMeeting: 'meraklı gözlerden uzak, sessiz bir an.',
  PublicEvent: 'vatandaşlar ortak bir mesele etrafında toplanıyor.',
};
