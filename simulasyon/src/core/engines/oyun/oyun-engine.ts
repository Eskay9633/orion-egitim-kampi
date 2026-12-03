/**
 * Oyun Kulübü (P29, 2026-12-03, sahibin isteği) — Orion'un alt ajanları Türk daması turnuvasında yarışır.
 *
 * Oyuncular Orion'un alt ajanlarıdır (kaynak: Jarvis `shared/self/ajanlar.json`, 2026-12-03; kart adı "Emma › Takvim").
 * Kod ekibi OYNAMAZ, hakemlik yapar (sahibin kuralı: Leo yazar, Nora test eder, Iris inceler):
 *  - Leo › Kural motoru: kuralları yazan (turk-damasi.ts),
 *  - Nora › Hamle denetçisi: oyun sırasında her hamleyi denetler; kurala uymayan hamleyi gerekçesiyle geri çevirir,
 *  - Iris › Başhakem: oyun bitince bütün hamleleri baştan oynatıp sonucu onaylar, itirazlara bakar, tabloları onaylar.
 *  Jack › Kod ekibi de kod ekibine bağlı olduğu için oynamaz.
 *
 * Sezon: (1) Kasaba ligi — 4 kasaba, herkes herkesle bir kez (galibiyet 2, berabere 1); (2) Şehir turnuvası — iki
 * şehirde, kendi iki kasabasının ilk dördü, İsviçre sistemi 3 tur; (3) Ülke finali — şehirlerin ilk ikisi; yarı final ve
 * final iki oyunluk eşleşme (renk değişir), eşitlikte tek oyunluk "armageddon" (beyaz düşük sıralı, kazanmak zorunda;
 * berabere siyahın). Maçlar çarşamba akşamı Oyun Kulübü'nde. Elo puanı sezonlar boyu sürer.
 * Oyuncu motorları kişiliğe göre oynar (turk-damasi.ts STYLES). Belirlenimci: rng çağırandan.
 */
import { LocationId, makeLocationId } from '../../domain/types.js';
import { PhaseClock } from '../../domain/phase-clock.js';
import {
  Position, Move, STYLES, Style, initialPosition, legalMoves, applyMove, chooseMove, outcome, notation, judge, slipMove,
  sameMove, boardText, colorName, sqAbl, sqDat,
} from './turk-damasi.js';

export const OYUN_LOCATION: LocationId = makeLocationId('oyun_sf');
export const REFEREES = Object.freeze({ rules: 'Leo › Kural motoru', moves: 'Nora › Hamle denetçisi', chief: 'Iris › Başhakem' });
const LOG_MAX = 6000;
const PLAY_WEEKDAY = 2; // çarşamba
const ELO_K = 24;

/** Orion alt ajanları (kod ekibi hariç). Sıra ajanlar.json sırasıdır. */
export const ROSTER: readonly string[] = Object.freeze(([
  ['Mike', ['Planlayıcı', 'Ürün', 'Beceriler', 'İşe alım']],
  ['Sophia', ['Araştırmacı', 'Kaynak bulucu']],
  ['Emma', ['Takvim', 'Hatırlatıcı', 'Notlar', 'Sağlık ve pil', 'Çeviri', 'E-posta', 'Uygulamalar', 'Hafıza']],
  ['Zoe', ['WhatsApp okuyucu', 'Cevap taslağı', 'Randevu yakalayıcı', 'Kişiler ve güven', 'Niyet okuyucu', 'Müsaitlik', 'Tepki ölçer', 'Üslup']],
  ['Luna', ['Arayüz taslağı', 'Görsel üretimi', 'Kart tasarımı']],
  ['David', ['Sistem mimarisi', 'Orion gelişimi', 'Beceri tasarımı']],
  ['Jack', ['GitHub', 'Görsel analiz']],
  ['Chloe', ['Hesap', 'Rapor', 'Grafik', 'Harcama']],
  ['Grace', ['Anahtar kelime', 'İçerik planı', 'Site içi SEO']],
  ['Maya', ['Kampanya planı', 'Reklam metni', 'Reklam görseli']],
  ['EkBot', ['Odak analist', 'Tarayıcı', 'Alarmcı']],
] as const).flatMap(([a, subs]) => subs.map(s => `${a} › ${s}`)));

export const KASABALAR = ['Şafak Kasabası', 'Liman Kasabası', 'Kale Kasabası', 'Bağlar Kasabası'] as const;
export const SEHIRLER = [{ name: 'Kuzey Şehri', towns: [0, 1] }, { name: 'Güney Şehri', towns: [2, 3] }] as const;

/** Belirtme hâli eki: "Emma › Takvim'i", "Hafıza'yı", "SEO'yu" (son ünlüye göre) */
export function acc(name: string): string {
  const w = name.toLocaleLowerCase('tr');
  const v = [...w].reverse().find(ch => 'aıoueiöü'.includes(ch)) ?? 'e';
  const suf = 'aı'.includes(v) ? 'ı' : 'ei'.includes(v) ? 'i' : 'ou'.includes(v) ? 'u' : 'ü';
  return `${name}'${'aıoueiöü'.includes(w[w.length - 1]!) ? 'y' : ''}${suf}`;
}

/** Kişilik oyuncunun adından sabit çıkar (her kasabada aynı oyuncu aynı karakterde) */
export function styleOf(player: string): Style {
  let h = 2166136261;
  for (const ch of player) { h ^= ch.codePointAt(0)!; h = Math.imul(h, 16777619) >>> 0; }
  const names = ['saldırgan', 'temkinli', 'hesapçı', 'sezgisel'] as const;
  return STYLES[names[h % 4]!];
}

export type Stage = 'kasaba' | 'sehir' | 'ulke';
export interface Slip { readonly ply: number; readonly player: string; readonly board: string; readonly turn: string; readonly tried: string; readonly code: string; readonly reason: string; readonly by: string }
export interface Quiz { readonly ply: number; readonly board: string; readonly turn: string; readonly legal: readonly string[]; readonly maxCaps: number }
export interface GameRecord {
  readonly type: 'game'; readonly season: number; readonly day: number; readonly stage: Stage; readonly group: string; readonly round: string;
  readonly white: string; readonly black: string; readonly whiteStyle: string; readonly blackStyle: string;
  readonly moves: readonly string[]; readonly result: '1-0' | '0-1' | '½-½'; readonly reason: string; readonly slips: readonly Slip[];
  readonly quiz: readonly Quiz[]; readonly referee: { readonly moves: string; readonly chief: string; readonly verified: boolean };
  readonly elo: { readonly white: readonly [number, number]; readonly black: readonly [number, number] };
}
export interface Row { readonly player: string; readonly played: number; readonly won: number; readonly drawn: number; readonly lost: number; readonly points: number; readonly tiebreak: number }
export type OyunRecord =
  | GameRecord
  | { readonly type: 'itiraz'; readonly season: number; readonly day: number; readonly by: string; readonly against: string; readonly ply: number;
      readonly board: string; readonly turn: string; readonly move: string; readonly verdict: 'red' | 'kabul'; readonly reason: string; readonly judge: string }
  | { readonly type: 'tablo'; readonly season: number; readonly day: number; readonly stage: Stage; readonly group: string; readonly tiebreak: string;
      readonly rows: readonly Row[]; readonly qualified: readonly string[]; readonly certifiedBy: string }
  | { readonly type: 'eslesme'; readonly season: number; readonly day: number; readonly round: string; readonly a: string; readonly b: string;
      readonly score: readonly [number, number]; readonly armageddon: boolean; readonly winner: string; readonly reason: string }
  | { readonly type: 'sampiyon'; readonly season: number; readonly day: number; readonly player: string; readonly runnerUp: string; readonly elo: number };

export interface OyunEvent { readonly kind: 'oyun-tur' | 'oyun-hakem' | 'oyun-sampiyon'; readonly summary: string; readonly agentIds: readonly never[]; readonly locationId: LocationId }

interface Pairing { readonly white: string; readonly black: string }
interface State {
  season: number; stage: Stage | 'ara'; round: number; breakUntil: number;
  groups: string[][];                 // kasaba ligi grupları
  schedule: Pairing[][][];            // [grup][tur] eşleşmeleri
  qualifiers: string[][];             // şehir başına seri başı sırasıyla 8 oyuncu
  swiss: { player: string; points: number; opp: string[]; whites: number }[][];
  finals: string[][];                 // [şehir] ilk iki
  bracket: { round: string; a: string; b: string }[];
  semiWinners: string[];
  elo: Record<string, number>;
}
export interface SerializedOyunState { readonly state: State; readonly log: readonly OyunRecord[] }

/** Dairesel (circle) yöntemle tek devreli fikstür; tek sayıda oyuncuda her tur biri bay geçer. */
export function roundRobin(players: readonly string[]): Pairing[][] {
  const ps: (string | null)[] = [...players];
  if (ps.length % 2) ps.push(null);
  const n = ps.length; const rounds: Pairing[][] = [];
  for (let r = 0; r < n - 1; r++) {
    const pr: Pairing[] = [];
    for (let i = 0; i < n / 2; i++) {
      const a = ps[i]; const b = ps[n - 1 - i];
      if (a && b) pr.push((i + r) % 2 === 0 ? { white: a, black: b } : { white: b, black: a });
    }
    rounds.push(pr);
    ps.splice(1, 0, ps.pop()!); // ilk sabit, diğerleri döner
  }
  return rounds;
}

/** İsviçre eşlemesi: puana (sonra seri başına) göre sıralı, daha önce karşılaşmamış en yakın rakip; geri izlemeli. */
export function swissPairs(table: readonly { player: string; points: number; opp: readonly string[]; whites: number }[], seed: readonly string[]): Pairing[] {
  const order = [...table].sort((x, y) => y.points - x.points || seed.indexOf(x.player) - seed.indexOf(y.player));
  const go = (left: typeof order): [typeof order[number], typeof order[number]][] | null => {
    if (!left.length) return [];
    const [a, ...rest] = left;
    for (let i = 0; i < rest.length; i++) {
      if (a!.opp.includes(rest[i]!.player)) continue;
      const tail = go([...rest.slice(0, i), ...rest.slice(i + 1)]);
      if (tail) return [[a!, rest[i]!], ...tail];
    }
    return null;
  };
  const pairs = go(order) ?? [];
  return pairs.map(([a, b]) => (a.whites < b.whites || (a.whites === b.whites && seed.indexOf(a.player) > seed.indexOf(b.player))
    ? { white: a.player, black: b.player } : { white: b.player, black: a.player }));
}

export class OyunEngine {
  private st: State = { season: 0, stage: 'ara', round: 0, breakUntil: -1, groups: [], schedule: [], qualifiers: [], swiss: [], finals: [], bracket: [], semiWinners: [],
    elo: Object.fromEntries(ROSTER.map(p => [p, 1500])) };
  private log: OyunRecord[] = [];

  private push(r: OyunRecord): void { this.log.push(r); if (this.log.length > LOG_MAX) this.log.splice(0, this.log.length - LOG_MAX); }

  step(params: { clock: PhaseClock; rng: () => number }): OyunEvent[] {
    const { clock, rng } = params;
    if (clock.phase !== 'Evening' || clock.day % 7 !== PLAY_WEEKDAY) return [];
    const ev: OyunEvent[] = [];
    const say = (kind: OyunEvent['kind'], summary: string) => ev.push({ kind, summary, agentIds: [], locationId: OYUN_LOCATION });
    const st = this.st;
    if (st.stage === 'ara') {
      if (clock.day < st.breakUntil) return [];
      this.newSeason(rng);
    }
    const day = clock.day;
    if (st.stage === 'kasaba') {
      const games = st.schedule.flatMap((g, gi) => (g[st.round] ?? []).map(p => this.play(p, 'kasaba', KASABALAR[gi]!, `${st.round + 1}. tur`, day, rng)));
      this.sayRound(say, `Kasaba ligi ${st.round + 1}. tur`, games);
      st.round++;
      if (st.round >= Math.max(...st.schedule.map(s => s.length))) {
        const tops = st.groups.map((g, gi) => this.table('kasaba', KASABALAR[gi]!, g, day, 4, 'galibiyet sayısı, sonra Sonneborn-Berger'));
        st.qualifiers = SEHIRLER.map(c => [0, 1, 2, 3].flatMap(k => c.towns.map(t => tops[t]![k]!)));
        st.swiss = st.qualifiers.map(q => q.map(p => ({ player: p, points: 0, opp: [], whites: 0 })));
        st.stage = 'sehir'; st.round = 0;
        say('oyun-tur', `Kasaba ligleri bitti; ${REFEREES.chief} tabloları onayladı. Şehir turnuvasına çıkanlar: ${st.qualifiers.map((q, i) => `${SEHIRLER[i]!.name}: ${q.join(', ')}`).join('; ')}.`);
      }
    } else if (st.stage === 'sehir') {
      const games: GameRecord[] = [];
      st.swiss.forEach((tab, ci) => {
        for (const p of swissPairs(tab, st.qualifiers[ci]!)) {
          const g = this.play(p, 'sehir', SEHIRLER[ci]!.name, `${st.round + 1}. tur`, day, rng);
          games.push(g);
          const w = tab.find(x => x.player === p.white)!; const b = tab.find(x => x.player === p.black)!;
          w.opp.push(b.player); b.opp.push(w.player); w.whites++;
          w.points += g.result === '1-0' ? 2 : g.result === '½-½' ? 1 : 0;
          b.points += g.result === '0-1' ? 2 : g.result === '½-½' ? 1 : 0;
        }
      });
      this.sayRound(say, `Şehir turnuvası ${st.round + 1}. tur`, games);
      st.round++;
      if (st.round >= 3) {
        st.finals = st.swiss.map((tab, ci) => {
          const pts = new Map(tab.map(x => [x.player, x.points]));
          const rows = [...tab].map(x => ({ ...x, buch: x.opp.reduce((s, o) => s + pts.get(o)!, 0) }))
            .sort((x, y) => y.points - x.points || y.buch - x.buch || st.qualifiers[ci]!.indexOf(x.player) - st.qualifiers[ci]!.indexOf(y.player));
          const games = this.log.filter((r): r is GameRecord => r.type === 'game' && r.season === st.season && r.stage === 'sehir' && r.group === SEHIRLER[ci]!.name);
          const rowsOut: Row[] = rows.map(x => {
            const mine = games.filter(g => g.white === x.player || g.black === x.player);
            const won = mine.filter(g => (g.white === x.player ? g.result === '1-0' : g.result === '0-1')).length;
            const drawn = mine.filter(g => g.result === '½-½').length;
            return { player: x.player, played: mine.length, won, drawn, lost: mine.length - won - drawn, points: x.points, tiebreak: x.buch };
          });
          const verified = rowsOut.every(r => r.points === 2 * r.won + r.drawn);
          this.push({ type: 'tablo', season: st.season, day, stage: 'sehir', group: SEHIRLER[ci]!.name, tiebreak: 'Buchholz (rakiplerin puan toplamı), sonra seri başı',
            rows: rowsOut, qualified: rowsOut.slice(0, 2).map(r => r.player), certifiedBy: verified ? REFEREES.chief : '' });
          return rowsOut.slice(0, 2).map(r => r.player);
        });
        st.bracket = [{ round: 'yarı final', a: st.finals[0]![0]!, b: st.finals[1]![1]! }, { round: 'yarı final', a: st.finals[1]![0]!, b: st.finals[0]![1]! }];
        st.semiWinners = []; st.stage = 'ulke'; st.round = 0;
        say('oyun-tur', `Şehir turnuvaları bitti. Ülke finali yarı finalleri: ${st.bracket.map(m => `${m.a} – ${m.b}`).join(', ')}.`);
      }
    } else if (st.stage === 'ulke') {
      const winners = st.bracket.map(m => this.match(m.a, m.b, m.round, day, rng));
      if (st.round === 0) {
        st.semiWinners = winners;
        st.bracket = [{ round: 'final', a: winners[0]!, b: winners[1]! }];
        st.round = 1;
        say('oyun-tur', `Ülke finali yarı finalleri oynandı: finalde ${winners[0]} ile ${winners[1]} karşılaşacak.`);
      } else {
        const champ = winners[0]!; const m = st.bracket[0]!; const runner = champ === m.a ? m.b : m.a;
        this.push({ type: 'sampiyon', season: st.season, day, player: champ, runnerUp: runner, elo: st.elo[champ]! });
        say('oyun-sampiyon', `${st.season}. sezon Türk daması şampiyonu ${champ} (${styleOf(champ).name} oyuncu, Elo ${st.elo[champ]}); finalde ${acc(runner)} yendi.`);
        st.stage = 'ara'; st.breakUntil = day + 14;
      }
    }
    // Hakem olayı: bu akşam geri çevrilen hamleler ve itirazlar (tek satır)
    const slips = this.log.filter(r => r.type === 'game' && r.day === day && r.season === st.season).flatMap(r => (r as GameRecord).slips);
    const objections = this.log.filter(r => r.type === 'itiraz' && r.day === day);
    if (slips.length || objections.length) {
      const s0 = slips[0];
      say('oyun-hakem', `${REFEREES.moves} bu akşam ${slips.length} hamleyi geri çevirdi` + (s0 ? ` (örn. ${s0.player}: ${s0.reason})` : '') +
        (objections.length ? `; ${REFEREES.chief} ${objections.length} itiraza baktı.` : '.'));
    }
    return ev;
  }

  private newSeason(rng: () => number): void {
    const st = this.st;
    st.season++; st.stage = 'kasaba'; st.round = 0;
    const ps = [...ROSTER];
    for (let i = ps.length - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [ps[i], ps[j]] = [ps[j]!, ps[i]!]; }
    st.groups = KASABALAR.map((_, gi) => ps.filter((_, i) => i % KASABALAR.length === gi));
    st.schedule = st.groups.map(g => roundRobin(g));
  }

  private sayRound(say: (k: OyunEvent['kind'], s: string) => void, title: string, games: readonly GameRecord[]): void {
    if (!games.length) return;
    const wins = games.filter(g => g.result !== '½-½').length;
    const upset = [...games].map(g => ({ g, gap: g.result === '1-0' ? g.elo.black[0] - g.elo.white[0] : g.result === '0-1' ? g.elo.white[0] - g.elo.black[0] : -1e9 }))
      .sort((a, b) => b.gap - a.gap)[0]!;
    const g = upset.g;
    const hl = g.result === '½-½' ? `${g.white} ile ${g.black} berabere kaldı` :
      `${g.result === '1-0' ? g.white : g.black}, ${acc(g.result === '1-0' ? g.black : g.white)} ${Math.ceil(g.moves.length / 2)} hamlede yendi` + (upset.gap > 0 ? ` (Elo farkı ${upset.gap}, sürpriz)` : '');
    say('oyun-tur', `Oyun Kulübü — ${title}: ${games.length} maç (${wins} galibiyetle bitti, ${games.length - wins} berabere). Öne çıkan: ${hl}.`);
  }

  /** Tek oyun: Nora her hamleyi denetler, Iris sonunda baştan oynatıp onaylar, Elo güncellenir. */
  private play(p: Pairing, stage: Stage, group: string, round: string, day: number, rng: () => number, armageddon = false): GameRecord {
    const st = this.st;
    const ws = styleOf(p.white); const bs = styleOf(p.black);
    let pos: Position = initialPosition();
    const moves: Move[] = []; const slips: Slip[] = []; const quizCands: Quiz[] = [];
    let o = outcome(pos);
    while (!o) {
      const who = pos.turn === 1 ? p.white : p.black; const sty = pos.turn === 1 ? ws : bs;
      const legal = legalMoves(pos);
      if (rng() < (legal[0]!.caps.length ? sty.slip : sty.slip / 15)) {
        const s = slipMove(pos, rng);
        if (s) {
          const v = judge(pos, s);
          if (!v.ok) slips.push({ ply: pos.ply, player: who, board: boardText(pos.board), turn: colorName(pos.turn), tried: notation(s), code: v.code, reason: v.reason, by: REFEREES.moves });
        }
      }
      if (legal[0]!.caps.length && rng() < 0.25) quizCands.push({ ply: pos.ply, board: boardText(pos.board), turn: colorName(pos.turn), legal: legal.map(notation), maxCaps: legal[0]!.caps.length });
      const m = chooseMove(pos, sty, rng);
      moves.push(m); pos = applyMove(pos, m); o = outcome(pos);
    }
    // Iris › Başhakem: bütün oyunu baştan oynatır; her hamle yasal mı, sonuç aynı mı?
    let re = initialPosition(); let verified = true;
    for (const m of moves) { if (!legalMoves(re).some(x => sameMove(x, m))) { verified = false; break; } re = applyMove(re, m); }
    verified = verified && outcome(re)?.result === o.result;
    // Elo
    const ew = st.elo[p.white]!; const eb = st.elo[p.black]!;
    const exp = 1 / (1 + 10 ** ((eb - ew) / 400));
    const sw = o.result === '1-0' ? 1 : o.result === '½-½' ? 0.5 : 0;
    const d = Math.round(ELO_K * (sw - exp));
    st.elo[p.white] = ew + d; st.elo[p.black] = eb - d;
    const quiz = quizCands.length > 2 ? [quizCands[0]!, quizCands[quizCands.length - 1]!] : quizCands;
    const rec: GameRecord = { type: 'game', season: st.season, day, stage, group, round: armageddon ? `${round} (armageddon)` : round,
      white: p.white, black: p.black, whiteStyle: ws.name, blackStyle: bs.name, moves: moves.map(notation), result: o.result, reason: o.reason,
      slips, quiz, referee: { moves: REFEREES.moves, chief: REFEREES.chief, verified }, elo: { white: [ew, ew + d], black: [eb, eb - d] } };
    this.push(rec);
    // İtiraz: kaybeden sezgisel/saldırgan oyuncu bazen rakibin bir hamlesine itiraz eder; Iris yeniden hesaplar.
    if (o.result !== '½-½' && !armageddon) {
      const loser = o.result === '1-0' ? p.black : p.white; const ls = styleOf(loser);
      if ((ls.name === 'sezgisel' || ls.name === 'saldırgan') && rng() < 0.12) this.objection(rec, moves, loser, day, rng);
    }
    return rec;
  }

  private objection(g: GameRecord, moves: readonly Move[], by: string, day: number, rng: () => number): void {
    const oppIsWhite = by === g.black;
    const idx = moves.map((_, i) => i).filter(i => (i % 2 === 0) === oppIsWhite);
    const ply = idx[Math.floor(rng() * idx.length)]!;
    let pos = initialPosition();
    for (let i = 0; i < ply; i++) pos = applyMove(pos, moves[i]!);
    const m = moves[ply]!;
    const v = judge(pos, m);
    const reason = !v.ok ? v.reason
      : m.caps.length ? `Hamle kurala uygun: alma zorunluydu ve en çok alan yol ${m.caps.length} taştı; ${notation(m)} tam ${m.caps.length} taş alıyor.`
      : `Hamle kurala uygun: o konumda ${colorName(pos.turn)} için alma yoktu; ${Math.abs(pos.board[m.from]!) === 2 ? `dama ${sqAbl(m.from)} ${sqDat(m.path[0]!)} düz gitti`
        : `taş ${sqAbl(m.from)} ${sqDat(m.path[0]!)} bir kare ${(m.path[0]! >> 3) === (m.from >> 3) ? 'yana' : 'ileri'} gitti`}.`;
    this.push({ type: 'itiraz', season: g.season, day, by, against: oppIsWhite ? g.white : g.black, ply, board: boardText(pos.board), turn: colorName(pos.turn),
      move: notation(m), verdict: v.ok ? 'red' : 'kabul', reason, judge: REFEREES.chief });
  }

  /** İki oyunluk eşleşme (renk değişir); eşitlikte armageddon. Kazananı döndürür. */
  private match(a: string, b: string, round: string, day: number, rng: () => number): string {
    const g1 = this.play({ white: a, black: b }, 'ulke', 'Ülke finali', `${round} 1. oyun`, day, rng);
    const g2 = this.play({ white: b, black: a }, 'ulke', 'Ülke finali', `${round} 2. oyun`, day, rng);
    const pa = (g1.result === '1-0' ? 1 : g1.result === '½-½' ? 0.5 : 0) + (g2.result === '0-1' ? 1 : g2.result === '½-½' ? 0.5 : 0);
    const score: [number, number] = [pa, 2 - pa];
    let winner: string; let reason: string; let arm = false;
    if (pa !== 1) { winner = pa > 1 ? a : b; reason = `iki oyunun toplamı ${pa}–${2 - pa}`; }
    else {
      arm = true; // a seri başı (üst sıra), b beyazla oynar ve kazanmak zorunda
      const g3 = this.play({ white: b, black: a }, 'ulke', 'Ülke finali', round, day, rng, true);
      winner = g3.result === '1-0' ? b : a;
      reason = g3.result === '1-0' ? `eşitlik (1–1); armageddonda beyazla oynayan ${b} kazandı` : `eşitlik (1–1); armageddonda ${g3.result === '½-½' ? 'berabere siyaha (üst sıradakine) yeter' : 'siyah kazandı'}, ${a} geçti`;
    }
    this.push({ type: 'eslesme', season: this.st.season, day, round, a, b, score, armageddon: arm, winner, reason });
    return winner;
  }

  /** Lig tablosu: puan, galibiyet, Sonneborn-Berger; Iris puanları oyun kayıtlarından yeniden sayar. */
  private table(stage: Stage, group: string, players: readonly string[], day: number, qualify: number, tiebreak: string): string[] {
    const games = this.log.filter((r): r is GameRecord => r.type === 'game' && r.season === this.st.season && r.stage === stage && r.group === group);
    const score = (p: string, g: GameRecord) => (g.result === '½-½' ? 1 : (g.white === p) === (g.result === '1-0') ? 2 : 0);
    const pts = new Map(players.map(p => [p, games.filter(g => g.white === p || g.black === p).reduce((s, g) => s + score(p, g), 0)]));
    const rows: Row[] = players.map(p => {
      const mine = games.filter(g => g.white === p || g.black === p);
      const won = mine.filter(g => score(p, g) === 2).length; const drawn = mine.filter(g => g.result === '½-½').length;
      const sb = mine.reduce((s, g) => s + score(p, g) / 2 * pts.get(g.white === p ? g.black : g.white)!, 0);
      return { player: p, played: mine.length, won, drawn, lost: mine.length - won - drawn, points: pts.get(p)!, tiebreak: sb };
    }).sort((x, y) => y.points - x.points || y.won - x.won || y.tiebreak - x.tiebreak || x.player.localeCompare(y.player, 'tr'));
    const n = players.length;
    const verified = rows.every(r => r.played === n - 1 && r.points === 2 * r.won + r.drawn);
    const qualified = rows.slice(0, qualify).map(r => r.player);
    this.push({ type: 'tablo', season: this.st.season, day, stage, group, tiebreak, rows, qualified, certifiedBy: verified ? REFEREES.chief : '' });
    return qualified;
  }

  getLog(): readonly OyunRecord[] { return this.log; }
  getElo(): Readonly<Record<string, number>> { return this.st.elo; }
  serialize(): SerializedOyunState { return JSON.parse(JSON.stringify({ state: this.st, log: this.log })); }
  rehydrate(s: SerializedOyunState): void { this.st = JSON.parse(JSON.stringify(s.state)); this.log = [...s.log]; }
}
