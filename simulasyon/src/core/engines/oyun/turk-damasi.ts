/**
 * Türk daması kuralları (P29, 2026-12-03) — oyun kulübünün hakemi bu dosyadır: hamlenin geçerli olup olmadığı ve
 * oyunun sonucu kodla KESİN hesaplanır.
 *
 * Tahta 8×8, kareler a1..h8 (a–h sütun, 1–8 sıra). Beyaz 2. ve 3. sıradaki 16 taşla başlar ve yukarı gider, siyah 6. ve
 * 7. sıradan aşağı; ilk hamle beyazın. Kurallar:
 *  - Taş bir kare İLERİ ya da YANA gider; geri ve çapraz gitmez.
 *  - Alma: bitişikteki rakip taşın üstünden atlayıp arkasındaki boş kareye konmak (taş ileri/yana alır, geri almaz).
 *    Alma ZORUNLUDUR; birden çok yol varsa EN ÇOK taş alan yol zorunludur (dama ile taş aynı sayılır). Alınan taş hemen
 *    kalkar; aynı taş iki kez alınamaz.
 *  - Son sıraya varan taş DAMA olur. Dama dört yönde istediği kadar gider; arada boş kareler olsa da tek bir rakip taşı
 *    alıp arkasındaki herhangi boş kareye konar. Çoklu almada dama bir önceki yönün tam tersine (180°) dönemez.
 *  - Kasaba kuralları (resmî kuralın bu ayrıntıları doğrulanmadı, kulübün kendi kuralıdır): terfi hamlenin SONUNDA olur;
 *    50 yarım hamle boyunca alma ya da taş (dama olmayan) hamlesi yoksa, tek dama karşı tek dama kalırsa ya da oyun 300
 *    yarım hamleyi bulursa berabere.
 *  - Hamle sırası gelen oyuncunun taşı ya da yasal hamlesi yoksa kaybeder.
 * Belirlenimci; rastgelelik yalnız çağıranın rng'sinden.
 */

export type Color = 1 | -1; // 1 beyaz, -1 siyah
/** 0 boş, ±1 taş, ±2 dama (işaret rengi verir) */
export type Board = Int8Array;
export interface Move { readonly from: number; readonly path: readonly number[]; readonly caps: readonly number[] }
export interface Position { readonly board: Board; readonly turn: Color; readonly quiet: number; readonly ply: number }

export const NO_PROGRESS_DRAW = 50;
export const MAX_PLIES = 300;

const DIRS: readonly (readonly [number, number])[] = [[1, 0], [-1, 0], [0, 1], [0, -1]];
const rc = (sq: number) => [sq >> 3, sq & 7] as const;
const at = (r: number, c: number) => r * 8 + c;
const inside = (r: number, c: number) => r >= 0 && r < 8 && c >= 0 && c < 8;

export const sqName = (sq: number) => String.fromCharCode(97 + (sq & 7)) + String((sq >> 3) + 1);
export function parseSq(s: string): number { return at(Number(s[1]) - 1, s.charCodeAt(0) - 97); }
export const colorName = (c: Color) => (c === 1 ? 'beyaz' : 'siyah');
/** Kare adına ek (son rakamın okunuşuna göre: bir, iki, üç, dört, beş, altı, yedi, sekiz): "c3'ten", "h6'ya", "d4'te" */
const SUF: Record<string, { abl: string; dat: string; loc: string }> = {
  '1': { abl: "'den", dat: "'e", loc: "'de" }, '2': { abl: "'den", dat: "'ye", loc: "'de" }, '3': { abl: "'ten", dat: "'e", loc: "'te" },
  '4': { abl: "'ten", dat: "'e", loc: "'te" }, '5': { abl: "'ten", dat: "'e", loc: "'te" }, '6': { abl: "'dan", dat: "'ya", loc: "'da" },
  '7': { abl: "'den", dat: "'ye", loc: "'de" }, '8': { abl: "'den", dat: "'e", loc: "'de" },
};
export const sqAbl = (sq: number) => sqName(sq) + SUF[sqName(sq)[1]!]!.abl;
export const sqDat = (sq: number) => sqName(sq) + SUF[sqName(sq)[1]!]!.dat;
export const sqLoc = (sq: number) => sqName(sq) + SUF[sqName(sq)[1]!]!.loc;

export function initialPosition(): Position {
  const b = new Int8Array(64);
  for (let c = 0; c < 8; c++) { b[at(1, c)] = 1; b[at(2, c)] = 1; b[at(5, c)] = -1; b[at(6, c)] = -1; }
  return { board: b, turn: 1, quiet: 0, ply: 0 };
}

/** Hamle yazımı: sessiz "a3-a4", alma "c3xc5xe5" (konulan kareler) */
export function notation(m: Move): string {
  return sqName(m.from) + (m.caps.length ? 'x' : '-') + m.path.map(sqName).join('x');
}

const MAN_DIRS: Readonly<Record<number, readonly (readonly [number, number])[]>> = { 1: DIRS.filter(([dr]) => dr !== -1), [-1]: DIRS.filter(([dr]) => dr !== 1) };

/** Hızlı ön bakış: bu taşın ilk alması var mı? (yoksa DFS kurulmaz) */
function canCapture(b: Board, from: number, piece: number): boolean {
  const me = Math.sign(piece); const king = Math.abs(piece) === 2;
  const r = from >> 3; const c = from & 7;
  for (const d of king ? DIRS : MAN_DIRS[me]!) {
    let rr = r + d[0]; let cc = c + d[1];
    if (king) while (inside(rr, cc) && b[at(rr, cc)] === 0) { rr += d[0]; cc += d[1]; }
    if (!inside(rr, cc) || Math.sign(b[at(rr, cc)]!) !== -me) continue;
    const lr = rr + d[0]; const lc = cc + d[1];
    if (inside(lr, lc) && b[at(lr, lc)] === 0) return true;
  }
  return false;
}

/** Alma zincirleri (DFS). Alınan taş hemen kalkar; dama 180° dönemez. */
function captures(b: Board, from: number, piece: number): Move[] {
  if (!canCapture(b, from, piece)) return [];
  const out: Move[] = [];
  const me = Math.sign(piece);
  const king = Math.abs(piece) === 2;
  const dirs = king ? DIRS : MAN_DIRS[me]!; // taş geri almaz
  const walk = (sq: number, path: number[], caps: number[], last: readonly [number, number] | null) => {
    let extended = false;
    const [r, c] = rc(sq);
    for (const d of dirs) {
      if (last && d[0] === -last[0] && d[1] === -last[1]) continue; // 180° yasak (taşta zaten oluşmaz)
      let rr = r + d[0]; let cc = c + d[1];
      if (king) while (inside(rr, cc) && b[at(rr, cc)] === 0) { rr += d[0]; cc += d[1]; }
      if (!inside(rr, cc)) continue;
      const victim = at(rr, cc);
      if (Math.sign(b[victim]!) !== -me) continue;
      const lands: number[] = [];
      let lr = rr + d[0]; let lc = cc + d[1];
      while (inside(lr, lc) && b[at(lr, lc)] === 0) { lands.push(at(lr, lc)); if (!king) break; lr += d[0]; lc += d[1]; }
      for (const to of lands) {
        extended = true;
        const saved = b[victim]!;
        b[sq] = 0; b[victim] = 0; b[to] = piece;
        walk(to, [...path, to], [...caps, victim], d);
        b[to] = 0; b[victim] = saved; b[sq] = piece;
      }
    }
    if (!extended && caps.length) out.push({ from, path, caps });
  };
  walk(from, [], [], null);
  return out;
}

/** Bütün alma zincirleri (en çok alma kuralı UYGULANMADAN) — hakemin "az alma" açıklaması için */
export function allCaptures(p: Position): Move[] {
  const out: Move[] = [];
  for (let sq = 0; sq < 64; sq++) if (Math.sign(p.board[sq]!) === p.turn) out.push(...captures(p.board, sq, p.board[sq]!));
  return out;
}

export function quietMoves(p: Position): Move[] {
  const out: Move[] = [];
  const b = p.board;
  for (let sq = 0; sq < 64; sq++) {
    const piece = b[sq]!;
    if (Math.sign(piece) !== p.turn) continue;
    const [r, c] = rc(sq);
    const king = Math.abs(piece) === 2;
    for (const d of DIRS) {
      if (!king && d[0] === -p.turn) continue;
      let rr = r + d[0]; let cc = c + d[1];
      while (inside(rr, cc) && b[at(rr, cc)] === 0) {
        out.push({ from: sq, path: [at(rr, cc)], caps: [] });
        if (!king) break;
        rr += d[0]; cc += d[1];
      }
    }
  }
  return out;
}

/** Yasal hamleler: alma varsa yalnız EN ÇOK alanlar, yoksa sessiz hamleler. */
export function legalMoves(p: Position): Move[] {
  const caps = allCaptures(p);
  if (caps.length) {
    const max = Math.max(...caps.map(m => m.caps.length));
    return caps.filter(m => m.caps.length === max);
  }
  return quietMoves(p);
}

export function applyMove(p: Position, m: Move): Position {
  const b = new Int8Array(p.board);
  let piece = b[m.from]!;
  b[m.from] = 0;
  for (const x of m.caps) b[x] = 0;
  const to = m.path[m.path.length - 1]!;
  const promoted = Math.abs(piece) === 1 && (to >> 3) === (p.turn === 1 ? 7 : 0);
  if (promoted) piece = (2 * p.turn) as number;
  b[to] = piece;
  const progress = m.caps.length > 0 || Math.abs(p.board[m.from]!) === 1;
  return { board: b, turn: (-p.turn) as Color, quiet: progress ? 0 : p.quiet + 1, ply: p.ply + 1 };
}

export const sameMove = (a: Move, b: Move) =>
  a.from === b.from && a.path.length === b.path.length && a.path.every((x, i) => x === b.path[i]) && a.caps.every((x, i) => x === b.caps[i]);

export function count(b: Board, color: Color): { men: number; kings: number } {
  let men = 0; let kings = 0;
  for (let i = 0; i < 64; i++) { if (b[i] === color) men++; else if (b[i] === 2 * color) kings++; }
  return { men, kings };
}

export type Outcome = { readonly result: '1-0' | '0-1' | '½-½'; readonly reason: string } | null;

/** Oyun bitti mi? Sırası gelenin hamlesi yoksa kaybeder; berabere kuralları kasaba kuralıdır. */
export function outcome(p: Position, legal: readonly Move[] = legalMoves(p)): Outcome {
  const mine = count(p.board, p.turn); const theirs = count(p.board, (-p.turn) as Color);
  const lose = p.turn === 1 ? '0-1' : '1-0';
  if (mine.men + mine.kings === 0) return { result: lose, reason: `${colorName(p.turn)} taşın hepsini kaybetti` };
  if (legal.length === 0) return { result: lose, reason: `${colorName(p.turn)} kıstırıldı: yasal hamlesi yok` };
  if (mine.men === 0 && theirs.men === 0 && mine.kings === 1 && theirs.kings === 1) return { result: '½-½', reason: 'tek damaya karşı tek dama kaldı' };
  if (p.quiet >= NO_PROGRESS_DRAW) return { result: '½-½', reason: `${NO_PROGRESS_DRAW} yarım hamledir alma ya da taş hamlesi yok` };
  if (p.ply >= MAX_PLIES) return { result: '½-½', reason: `oyun ${MAX_PLIES} yarım hamleyi buldu` };
  return null;
}

/** Tahtayı metin olarak (8. sıra üstte): w/b taş, W/B dama, . boş */
export function boardText(b: Board): string {
  const rows: string[] = [];
  for (let r = 7; r >= 0; r--) {
    let s = '';
    for (let c = 0; c < 8; c++) { const v = b[at(r, c)]!; s += v === 0 ? '.' : v === 1 ? 'w' : v === 2 ? 'W' : v === -1 ? 'b' : 'B'; }
    rows.push(s);
  }
  return rows.join('/');
}
export function boardFromText(t: string): Board {
  const b = new Int8Array(64);
  t.split('/').forEach((row, i) => {
    const r = 7 - i;
    [...row].forEach((ch, c) => { b[at(r, c)] = ch === 'w' ? 1 : ch === 'W' ? 2 : ch === 'b' ? -1 : ch === 'B' ? -2 : 0; });
  });
  return b;
}

// ---------------------------------------------------------------- oyuncu (motor)

export interface Style {
  readonly name: 'saldırgan' | 'temkinli' | 'hesapçı' | 'sezgisel';
  readonly depth: number;      // kaç yarım hamle ileri bakar
  readonly advance: number;    // taşı ilerletmeye verdiği değer
  readonly guard: number;      // arka sırayı korumaya verdiği değer
  readonly noise: number;      // kök hamlelerde kişisel tercih payı
  readonly slip: number;       // alma varken hatalı hamle deneme olasılığı (sessiz konumda bunun 1/15'i)
}
export const STYLES: Readonly<Record<Style['name'], Style>> = Object.freeze({
  saldırgan: { name: 'saldırgan', depth: 2, advance: 9, guard: 0, noise: 12, slip: 0.03 },
  temkinli: { name: 'temkinli', depth: 2, advance: 3, guard: 10, noise: 6, slip: 0.01 },
  hesapçı: { name: 'hesapçı', depth: 3, advance: 5, guard: 5, noise: 3, slip: 0.004 },
  sezgisel: { name: 'sezgisel', depth: 1, advance: 6, guard: 3, noise: 25, slip: 0.07 },
});
const MAN = 100; const KING = 280;

function evaluate(b: Board, side: Color, st: Style): number {
  let s = 0;
  for (let i = 0; i < 64; i++) {
    const v = b[i]!; if (v === 0) continue;
    const col = Math.sign(v); const r = i >> 3;
    let x: number;
    if (Math.abs(v) === 2) x = KING;
    else {
      const adv = col === 1 ? r - 1 : 6 - r; // başlangıç sırasından ilerleme
      const home = col === 1 ? r === 1 : r === 6;
      x = MAN + adv * st.advance + (home ? st.guard : 0);
    }
    s += col === side ? x : -x;
  }
  return s;
}

function search(p: Position, depth: number, alpha: number, beta: number, st: Style, ext: number): number {
  if (depth <= 0) {
    // Yaprak: sessiz hamleleri üretmeden bak; alma varsa (zorunlu) ext kadar uzat.
    const caps = ext > 0 ? allCaptures(p) : [];
    if (!caps.length) {
      if (p.quiet >= NO_PROGRESS_DRAW || p.ply >= MAX_PLIES) return 0;
      return evaluate(p.board, p.turn, st);
    }
  }
  const legal = legalMoves(p);
  const o = outcome(p, legal);
  if (o) return o.result === '½-½' ? 0 : -100000 + p.ply; // sırası gelen kaybetti (erken kayıp daha kötü)
  let best = -Infinity;
  for (const m of legal) {
    const v = -search(applyMove(p, m), depth - 1, -beta, -alpha, st, depth <= 0 ? ext - 1 : ext);
    if (v > best) best = v;
    if (v > alpha) alpha = v;
    if (alpha >= beta) break;
  }
  return best;
}

/** Oyuncunun hamlesi: tek yasal hamle varsa onu; yoksa derinliğe göre arama + kişisel tercih payı. */
export function chooseMove(p: Position, st: Style, rng: () => number): Move {
  const legal = legalMoves(p);
  if (legal.length === 1) return legal[0]!;
  let best = legal[0]!; let bestV = -Infinity;
  for (const m of legal) {
    // Kök penceresi: en iyiden tercih payı kadar kötü olan hamle seçilemez, onun kesin değeri gerekmez.
    const lower = bestV - st.noise;
    const v = -search(applyMove(p, m), st.depth - 1, -Infinity, -lower, st, 2) + rng() * st.noise;
    if (v > bestV) { bestV = v; best = m; }
  }
  return best;
}

// ---------------------------------------------------------------- hakem

export type Verdict = { readonly ok: true } | { readonly ok: false; readonly code: 'zorunlu-alma' | 'az-alma' | 'geri' | 'capraz' | 'dolu' | 'gecersiz'; readonly reason: string };

/**
 * Hamle denetimi (Nora › Hamle denetçisi). Yasal listeye bakmadan önce hamlenin geometrisini KENDİSİ okur
 * (yön, mesafe, hedef kare), sonra alma kurallarını uygular; böylece gerekçe "neden" sorusunu cevaplar.
 */
export function judge(p: Position, m: Move): Verdict {
  const b = p.board; const piece = b[m.from]!;
  if (Math.sign(piece) !== p.turn) return { ok: false, code: 'gecersiz', reason: `${sqName(m.from)} karesinde ${colorName(p.turn)} taş yok.` };
  const legal = legalMoves(p);
  if (legal.some(x => sameMove(x, m))) return { ok: true };
  const all = allCaptures(p);
  const max = all.length ? Math.max(...all.map(x => x.caps.length)) : 0;
  const ex = legal[0];
  if (m.caps.length === 0 && max > 0)
    return { ok: false, code: 'zorunlu-alma', reason: `Alma zorunlu: ${notation(ex!)} ile ${max} taş alınabiliyor; sessiz hamle yapılamaz.` };
  if (m.caps.length > 0 && m.caps.length < max)
    return { ok: false, code: 'az-alma', reason: `En çok alan yol zorunlu: ${notation(ex!)} ${max} taş alıyor, bu hamle ${m.caps.length} taş alıyor.` };
  const [r0, c0] = rc(m.from); const [r1, c1] = rc(m.path[0]!);
  const dr = r1 - r0; const dc = c1 - c0;
  if (dr !== 0 && dc !== 0) return { ok: false, code: 'capraz', reason: `Türk damasında çapraz gidilmez: ${sqAbl(m.from)} ${sqDat(m.path[0]!)} çapraz bir hamle.` };
  if (Math.abs(piece) === 1 && Math.sign(dr) === -p.turn)
    return { ok: false, code: 'geri', reason: `Taş geri gidemez, yalnız dama geri gider: ${sqLoc(m.from)}ki ${colorName(p.turn)} taş ${sqDat(m.path[0]!)} geri gidiyor.` };
  if (m.caps.length === 0 && b[m.path[0]!] !== 0) return { ok: false, code: 'dolu', reason: `${sqName(m.path[0]!)} dolu.` };
  return { ok: false, code: 'gecersiz', reason: `Bu hamle kurala uymuyor; yasal hamlelerden biri: ${ex ? notation(ex) : 'yok'}.` };
}

/**
 * Oyuncunun tipik hatası (kural bilgisi zayıfsa): alma varken sessiz hamle, az alma ya da taşı geri/çapraz sürmek.
 * Hata denenemiyorsa null. Hakem her birini yakalamalıdır (test).
 */
export function slipMove(p: Position, rng: () => number): Move | null {
  const all = allCaptures(p);
  if (all.length) {
    const max = Math.max(...all.map(x => x.caps.length));
    const fewer = all.filter(x => x.caps.length < max);
    const quiet = quietMoves(p);
    const pool = [...fewer, ...quiet];
    return pool.length ? pool[Math.floor(rng() * pool.length)]! : null;
  }
  const b = p.board; const cands: Move[] = [];
  for (let sq = 0; sq < 64; sq++) {
    if (b[sq] !== p.turn) continue; // yalnız taş (dama değil)
    const [r, c] = rc(sq);
    const back = r - p.turn;
    if (inside(back, c) && b[at(back, c)] === 0) cands.push({ from: sq, path: [at(back, c)], caps: [] });
    for (const dc of [-1, 1]) { const rr = r + p.turn; const cc = c + dc; if (inside(rr, cc) && b[at(rr, cc)] === 0) cands.push({ from: sq, path: [at(rr, cc)], caps: [] }); }
  }
  return cands.length ? cands[Math.floor(rng() * cands.length)]! : null;
}
