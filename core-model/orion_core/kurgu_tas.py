"""Kasaba Taşları: üç taş eşleştirme oyunu, motoru ve kasabalıların oyunundan eğitim verisi (2026-12-10; sahibin isteği:
"önce oyunlar eklemek istiyorum"). Türün geneli (üst üste taşlar, raf, üçlü); adı, taşları ve bölümleri bizim.

Kurallar (telefondaki `orion-core/.../game/Tiles.kt` ile aynı):
  - Taş 2×2 birimlik; üst katta onunla örtüşen taş varsa KAPALIDIR, alınamaz.
  - Açık taşa dokununca rafa iner (raf 7 yer). Rafta aynı türden 3 taş olunca üçü kaybolur.
  - Raf 7 taşla dolar ve üçlü yoksa bölüm kaybedilir. Bütün taşlar biterse kazanılır.
  - Bölüm GERİYE DOĞRU kurulur: üstten açık üç taşa aynı tür verilir ve kaldırılır; böylece en az bir çözüm vardır.
  - Yardımlar: geri al, kenara al (raftan 3 taşı tahtanın kenarına), karıştır (kalan taşların türlerini karıştırır).

Motor tam çözücüdür (`solvable`): ipucu yalnız bölümü çözülebilir bırakan hamleyse verilir. İpucunun GEREKÇESİ ise Bilgi
satırından okunabilen kuraldır (üçlü tamamlar / eşi açıkta / raf dolmak üzere), çünkü kapalı taşların türü görünmez.

Aileler (kurgu.py FAMILY_SHARE "tas"): tas-ipucu, tas-tehlike, tas-yardim, tas-sayim, tas-kural. Hepsi KURGU; orion-kendi.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from functools import lru_cache

from .kurgu_asistan import _row

KINDS = ["elma", "ekmek", "balık", "çay", "kitap", "fener", "simit", "mektup", "anahtar", "çiçek"]
TRAY = 7
PLAYERS = ["Ayşe", "Mehmet", "Elif", "Mustafa", "Zeynep", "Hasan", "Fatma", "Emre", "Selin", "Burak", "Deniz", "Yusuf"]
PLACES = ["kahvehanede", "otobüste", "parkta", "kütüphanenin bahçesinde", "evinde", "pazar dönüşü"]


@dataclass(frozen=True)
class Tile:
    id: int
    x: int
    y: int
    z: int


@dataclass
class Level:
    tiles: list[Tile]
    kind: dict[int, str] = field(default_factory=dict)

    def covers(self, a: Tile, b: Tile) -> bool:
        """a, b'yi örter mi: a üst katta ve 2×2 kareleri örtüşüyor"""
        return a.z > b.z and abs(a.x - b.x) < 2 and abs(a.y - b.y) < 2

    def free(self, left: frozenset[int]) -> list[int]:
        by = {t.id: t for t in self.tiles}
        return sorted(i for i in left if not any(self.covers(by[j], by[i]) for j in left if j != i))


def layout(g: random.Random, n: int) -> list[Tile]:
    """n taş (3'ün katı); alt kat geniş, üst katlar yarım birim kaydırılmış"""
    out: list[Tile] = []
    z = 0
    while len(out) < n:
        w, h = max(2, 5 - z), max(2, 4 - z)
        cells = [(x * 2 + z, y * 2 + z) for x in range(w) for y in range(h)]
        g.shuffle(cells)
        for x, y in cells[: min(len(cells), n - len(out), g.randint(len(cells) // 2 + 1, len(cells)))]:
            out.append(Tile(len(out), x, y, z))
        z += 1
    return out


def generate(g: random.Random, n: int, kinds: int) -> Level | None:
    """Geriye doğru kurulum: her adımda üstteki açık taşlardan üçüne aynı tür"""
    tiles = layout(g, n)
    lv = Level(tiles)
    left = frozenset(t.id for t in tiles)
    pool = KINDS[:]
    g.shuffle(pool)
    pool = pool[:kinds]
    while left:
        fr = lv.free(left)
        if len(fr) < 3:
            return None
        pick = g.sample(fr, 3)
        k = g.choice(pool)
        for i in pick:
            lv.kind[i] = k
        left = left - set(pick)
    return lv


def step(tray: tuple[str, ...], k: str) -> tuple[str, ...] | None:
    """Taşı rafa koy; üçlü kaybolur. Raf dolarsa None (kayıp)"""
    t = tray + (k,)
    if t.count(k) == 3:
        t = tuple(x for x in t if x != k)
    if len(t) >= TRAY:
        return None
    return tuple(sorted(t))


def solvable(lv: Level, left: frozenset[int], tray: tuple[str, ...]) -> bool:
    @lru_cache(maxsize=None)
    def go(lf: frozenset[int], tr: tuple[str, ...]) -> bool:
        if not lf:
            return not tr
        for i in lv.free(lf):
            nt = step(tr, lv.kind[i])
            if nt is not None and go(lf - {i}, nt):
                return True
        return False
    return go(left, tuple(sorted(tray)))


def play_until(lv: Level, g: random.Random, moves: int) -> tuple[frozenset[int], tuple[str, ...]] | None:
    """Kasabalı gibi oynar (çoğu zaman akıllı, bazen gelişigüzel) ama çözülebilir kalır; moves hamle sonra durur"""
    left, tray = frozenset(lv.kind), ()
    for _ in range(moves):
        fr = lv.free(left)
        g.shuffle(fr)
        ok = [i for i in fr if (nt := step(tray, lv.kind[i])) is not None and solvable(lv, left - {i}, nt)]
        if not ok:
            return None
        i = ok[0]
        tray = step(tray, lv.kind[i])
        left = left - {i}
        if not left:
            return None
    return left, tray


def letters(fr: list[int]) -> dict[int, str]:
    return {i: chr(ord("A") + n) for n, i in enumerate(fr)}


def acc(letter: str) -> str:
    """Harf adının belirtme eki: A'yı, B'yi, I'yı, K'yı"""
    return letter + ("'yı" if letter in "AIK" else "'yi")


def board_text(lv: Level, left: frozenset[int], tray: tuple[str, ...]) -> str:
    fr = lv.free(left)
    lt = letters(fr)
    closed = [lv.kind[i] for i in left if i not in fr]
    cc = ", ".join(f"{closed.count(k)} {k}" for k in sorted(set(closed)))
    raf = ", ".join(tray) if tray else "boş"
    return (f"Raf ({len(tray)}/{TRAY}): {raf}. Açık taşlar: " + ", ".join(f"{lt[i]} {lv.kind[i]}" for i in fr) +
            (f". Kapalı {len(closed)} taş ({cc})." if closed else ". Kapalı taş yok."))


def advise(lv: Level, left: frozenset[int], tray: tuple[str, ...]) -> tuple[int, str] | None:
    """Bilgi'den okunabilen kural + çözücü onayı. (taş, gerekçe) ya da None"""
    fr = lv.free(left)
    lt = letters(fr)
    safe = {i for i in fr if (nt := step(tray, lv.kind[i])) is not None and solvable(lv, left - {i}, nt)}
    if not safe:
        return None
    room = TRAY - len(tray)
    for i in fr:  # 1) üçlüyü tamamlayan
        k = lv.kind[i]
        if tray.count(k) == 2 and i in safe:
            return i, (f"{acc(lt[i])} ({k}) al: rafta iki {k} var, üçüncüsü gelince üçü birden kaybolur ve raf "
                       f"{len(tray)} taştan {len(tray) - 2} taşa iner.")
    for i in fr:  # 2) rafta bir tane, açıkta eşi var
        k = lv.kind[i]
        mates = [j for j in fr if j != i and lv.kind[j] == k]
        if tray.count(k) == 1 and mates and room >= 3 and i in safe:
            return i, (f"{acc(lt[i])} ({k}) al: rafta bir {k} var, açıkta bir tane daha ({lt[mates[0]]}) duruyor. İkisini "
                       f"art arda alınca üçlü tamamlanır, raf şişmez.")
    for i in fr:  # 3) açıkta üç tane
        k = lv.kind[i]
        same = [j for j in fr if lv.kind[j] == k]
        if len(same) >= 3 and tray.count(k) == 0 and room >= 4 and i in safe:
            return i, (f"Açıkta üç {k} var ({', '.join(lt[j] for j in same[:3])}). Üçünü art arda al: raf yalnız bir an "
                       f"dolar, sonra üçü birden kaybolur.")
    return None


def tas_rows(d: dict, rng: random.Random | None = None, n: int = 40) -> list[dict]:
    g = random.Random(f"{d.get('seed', 0)}-tas")
    out: list[dict] = []
    tries = 0
    while len(out) < n and tries < n * 6:
        tries += 1
        lvl_no = g.randint(1, 40)
        size = 12 + 3 * min(4, lvl_no // 8)
        lv = generate(g, size, 3 + min(4, lvl_no // 7))
        if not lv:
            continue
        st = play_until(lv, g, g.randint(1, size - 4))
        if not st:
            continue
        left, tray = st
        who, where = g.choice(PLAYERS), g.choice(PLACES)
        head = f"{who} {where} Kasaba Taşları oynuyor, {lvl_no}. bölüm. "
        ctx = head + board_text(lv, left, tray)
        if len(ctx) > 300:
            ctx = board_text(lv, left, tray)
            if len(ctx) > 300:
                continue
        fam = g.choices(["ipucu", "tehlike", "yardim", "sayim", "kural"], [5, 2, 2, 2, 1])[0]
        turns = _turns(fam, lv, left, tray, g)
        if not turns:
            continue
        r = _row(ctx, turns, f"tas-{fam}")
        if r:
            out.append(r)
    return out


def _turns(fam: str, lv: Level, left: frozenset[int], tray: tuple[str, ...], g: random.Random):
    fr = lv.free(left)
    lt = letters(fr)
    if fam == "ipucu":
        got = advise(lv, left, tray)
        if not got:
            return None
        return [(g.choice(["Hangi taşı alayım?", "Takıldım, ipucu verir misin?", "Orion, şimdi hangisi?"]), got[1])]
    if fam == "tehlike":
        if len(tray) < 4:
            return None
        bad = [i for i in fr if tray.count(lv.kind[i]) == 0 and not any(lv.kind[j] == lv.kind[i] for j in fr if j != i)]
        if not bad:
            return None
        i = bad[0]
        k = lv.kind[i]
        got = advise(lv, left, tray)
        tail = f" Onun yerine: {got[1]}" if got else " Önce rafı boşaltacak bir üçlü ara; yoksa kenara al yardımını kullan."
        return [(f"{acc(lt[i])} ({k}) alsam olur mu?",
                 f"Şimdi almasan iyi olur: rafta {len(tray)} taş var, {k} rafta yok ve açıkta eşi de yok. Alırsan raf "
                 f"{len(tray) + 1}/{TRAY} olur, eşleri kapalı taşların arasında.{tail}")]
    if fam == "yardim":
        if len(tray) >= 5 and not advise(lv, left, tray):
            return [("Hangi yardımı kullanayım?",
                     f"Kenara al: rafta {len(tray)} taş var ve açıkta hiçbir üçlüyü tamamlayan taş yok. Kenara al raftan üç "
                     "taşı tahtanın kenarına koyar, raf nefes alır. Karıştır rafı boşaltmaz, geri al ise yalnız son hamleyi "
                     "geri getirir.")]
        if len(tray) <= 2:
            return [("Karıştırayım mı?",
                     f"Gerek yok: rafta yalnız {len(tray)} taş var, rahatsın. Karıştırmayı açıkta hiç işe yarar taş "
                     "kalmadığında sakla.")]
        return None
    if fam == "sayim":
        ks = sorted({lv.kind[i] for i in left})
        k = g.choice(ks)
        on_board = sum(1 for i in left if lv.kind[i] == k)
        in_tray = tray.count(k)
        tot = on_board + in_tray
        if tot % 3:
            return None
        return [(f"Daha kaç {k} kaldı?",
                 f"Tahtada {on_board} {k} var (açık ve kapalı), rafta {in_tray}. Toplam {on_board} + {in_tray} = {tot}; "
                 f"bu {tot // 3} üçlü eder.")]
    q, a = g.choice([
        ("Raf dolunca ne oluyor?", f"Rafta {TRAY} yer var. {TRAY} taş dolar da içinde üç aynı taş yoksa bölüm kaybedilir."),
        ("Neden bazı taşlara dokunamıyorum?",
         "Üstünde başka bir taş duruyorsa o taş kapalıdır. Önce üstteki taşı almalısın; kapalı taşlar soluk görünür."),
        ("Üçlü nasıl kayboluyor?", "Rafa aynı türden üçüncü taş gelince üçü birden kaybolur ve yer açılır."),
        ("Bu bölümün çözümü var mı?", "Var: her bölüm sondan başa doğru kurulur, bu yüzden en az bir çözümü vardır."),
    ])
    return [(q, a)]
