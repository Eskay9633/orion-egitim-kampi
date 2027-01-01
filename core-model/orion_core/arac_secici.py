"""Araç seçici (2026-12-24, sahibin sözü: "Orion kendi araçlarını kullanamıyor sorun burada").

Ölçüm: gündelik cümlelerde komut beyni %100 emin şekilde "bu sohbet" diyor, araç hiç açılmıyordu. Bu küçük doğrusal model
cümlenin hangi aracın işi olduğunu (ya da iş olmadığını) simülasyonun telefon derslerinden öğrenir; ikinci başlığı cümlede
sahibin ne istediğini anlatan sözcükleri (içerik) istek sözlerinden ayırır. Kaggle gerektirmez, işlemcide bir dakikada eğitilir.

Ders: kurgu_isler (yalnız eğitim biçimleri), komut dilbilgisi, iş olmayan sözler. 2027-01-01 sahibin kararı: dış veri (MASSIVE dahil)
kullanılmaz; --massive yalnız eski kıyas içindir, yayın dosyası onsuz ve sıfırdan eğitilir. Sınav cümleleri eğitimden atılır.
Sınav biçimleri (kurgu_isler "S"), MASSIVE test ve xSID eğitime girmez. İçerik sözcükleri rastgele değiştirilir: model
"ekmek → hatırlatıcı" gibi bir ezber değil, isteğin biçimini öğrensin.

Kotlin karşılığı `orion-core/.../translator/AracSecici.kt`; özellik çıkarımı birebir aynıdır (`arac-secici-ornek.json` ile sınanır).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import struct
from pathlib import Path

from . import SHARED, datagen, kapsam_disi, kurgu_isler as ki

BITS, SPAN_BITS = 15, 14
YOK = "ask"
_FOLD = str.maketrans("çğıöşüâîûİIÇĞÖŞÜ", "cgiosuaiuiicgosu")
_TOK = re.compile(r"https?://\S+|#[0-9A-Fa-f]{6}\b|[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+|[^\W_]+(?:['’][^\W_]+)?", re.U)


def fold(s: str) -> str:
    return s.translate(_FOLD).lower().replace("\u0307", "")


def tokens(s: str) -> list[tuple[int, int, str]]:
    """(başlangıç, bitiş, biçim): adres, depo, renk ve sayı tek biçime iner; ek kesmeden sonra düşer"""
    out = []
    for m in _TOK.finditer(s):
        w = m.group(0)
        if w.startswith("http"):
            f = "<url>"
        elif w.startswith("#"):
            f = "<renk>"
        elif "/" in w and not w[0].isdigit():
            f = "<depo>"
        else:
            f = fold(re.split(r"['’]", w)[0])
            if f[:1].isdigit():
                f = "<sayi>"
        out.append((m.start(), m.end(), f))
    return out


# Türkçede olmayan yazılış: sözcük yabancı dilden ("good", "where", "ich") — çeviri isteğinin ipucu
_YAB = re.compile(r"[wqx]|th|sh|ck|gh|ph|oo|ee|ou|ie|ei|^(?:i|my|you|is|are|the|of|to|in|der|die|das|je|la|le|el|no|and|for)$|[bcdfgjklmnpqrstvwxyz]{4}|^[bcdfgjklmnpqrstvwxyz]{3}")


def h32(s: str) -> int:
    h = 0x811C9DC5
    for b in s.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h ^ (h >> 15)


# Rica ve kip ekleri fiilin kökünü örter ("çiziver", "çizsene", "çizebilir misin" → "çiz"): istek köküyle tanınır
_KIP = re.compile(r"(?:y?[iu]ver)?(?:sene|sana|elim|alim|ebilir|abilir|yebilir|yabilir|eyim|ayim|ir|er|ar|ur)?$")


def kok(w: str) -> str:
    m = _KIP.search(w)
    return w[:m.start()] if m and m.start() >= 2 else w


def feats(toks: list[str]) -> list[int]:
    f = set()
    for i, w in enumerate(toks):
        f.add("w" + w)
        if w[0] != "<":
            f.add("k" + kok(w))
            for k in (4, 6):
                if len(w) > k:
                    f.add("p" + w[:k])
            if len(w) > 5:
                f.add("s" + w[-4:])
            if _YAB.search(w):
                f.add("yabanci")
                f.add("yabson" + toks[-1][:5])
        n = toks[i + 1] if i + 1 < len(toks) else "$"
        f.add(f"b{w[:5]}_{n[:5]}")
        if i + 2 < len(toks):
            f.add(f"a{w[:5]}_{toks[i + 2][:5]}")
    f.add("son" + (toks[-1] if toks else ""))
    f.add("ksn" + (kok(toks[-1]) if toks else ""))
    return sorted({h32(x) & ((1 << BITS) - 1) for x in f})


def aralar(s: str, tok: list[tuple[int, int, str]]) -> list[str]:
    """Sözcüklerin arasındaki noktalama (baş ve son dâhil, n+1 tane): içeriğin sınırını çoğu zaman o gösterir"""
    out, son = [], 0
    for a, b in [(t[0], t[1]) for t in tok] + [(len(s), len(s))]:
        out.append(next((c for c in s[son:a] if c in ",:;.?!\""), ""))
        son = b
    return out


def span_feats(toks: list[str], i: int, cmd: str, ara: list[str]) -> list[int]:
    def at(j: int) -> str:
        return toks[j] if 0 <= j < len(toks) else "$"
    w = toks[i]
    f = ["w" + w, "p" + w[:5], "s" + w[-3:], "c" + cmd, f"cw{cmd}{w[:5]}", "o" + at(i - 1), "n" + at(i + 1), "oo" + at(i - 2)[:5], "nn" + at(i + 2)[:5],
         f"on{at(i - 1)[:5]}_{at(i + 1)[:5]}", f"wo{w[:5]}_{at(i - 1)[:5]}", f"wn{w[:5]}_{at(i + 1)[:5]}", f"bas{min(i, 3)}", f"uc{min(len(toks) - 1 - i, 3)}",
         f"cu{cmd}{min(len(toks) - 1 - i, 3)}", "ao" + ara[i], "as" + ara[i + 1], f"cao{cmd}{ara[i]}"]
    return sorted({h32(x) & ((1 << SPAN_BITS) - 1) for x in f})


# ------------------------------------------------------------------ ders
ICERIK = {"reminder.set": "text", "reminder.change": "query", "calendar.add": "title", "timer.start": "label", "note.write": "text", "note.search": "query", "research.start": "topic", "image.generate": "prompt",
          "memory.save": "text", "text.translate": "text", "web.search": "query", "research.watch": "topic", "msg.reply": "say", "msg.inbox": "contact", "skill.learn": "goal", "skill.run": "name",
          "agent.hire": "role", "work.check": "text", "ad.check": "text", "order.prepare": "items", "shop.find": "need", "news.digest": "topic", "provider.discover": "need", "market.crypto": "coin",
          "market.alert": "coin", "app.open": "name", "seo.audit": "keyword", "code.repo": "task", "card.propose": "title", "market.journal": "coin", "mail.check": "query"}
EKSIK = ["reminder.set", "reminder.set", "calendar.add", "timer.start", "msg.reply", "image.generate", "text.translate", "research.start", "market.alert", "note.write",
         "mail.send", "ad.budget", "seo.audit", "app.open", "reminder.change", "reminder.set", "reminder.set", "reminder.set"]


def etiket(q: str, cmd: str, args: dict) -> list[int] | None:
    """Her sözcük içerik mi (1) istek sözü mü (0); içerik cümlede aynen geçmiyorsa None. İçeriği hiç söylenmemişse hepsi 0."""
    v = args.get(ICERIK.get(cmd, ""))
    if v is None and cmd in ICERIK:
        return [0] * len(tokens(q))
    if not isinstance(v, str) or not v:
        return None
    fq, fv = fold(q), fold(v)
    at = fq.find(fv)
    if at < 0 or len(fq) != len(q):
        return None
    return [int(a < at + len(fv) and b > at) for a, b, _ in tokens(q)]


def ornekler(seed: int, n: int, massive: Path | None) -> list[tuple[str, str, list[int] | None]]:
    g = random.Random(f"arac-{seed}")
    laflar = [x[0] for v in ki.DEGIL_E.values() for x in v]
    out: list[tuple[str, str, list[int] | None]] = []
    for cmd in sorted(ki.IS):
        for _ in range(n):
            ajan, kalip, egitim, _, _ = g.choice(ki.IS[cmd])
            s = ki._Slot(g, False)
            q = ki._cumle(g.choice(egitim), s, g, False)
            lab = etiket(q, cmd, ki._args(kalip, s))
            if g.random() < 0.3:  # önce laf, sonra iş: baştaki söz işi örtmesin
                on = ki._cumle(g.choice(laflar), ki._Slot(g, False), g, False, ki.USLUP_SOHBET).rstrip("?.! ") + g.choice([", ", ". ", " "])
                lab = [0] * len(tokens(on)) + lab if lab else None
                q = on + q
            out.append((q, cmd, lab))
        for _ in range(n // 2 if cmd in datagen.GRAMMAR else 0):
            q, args = datagen.grammar_example(g, cmd, "train")
            q = q.replace("{", "").replace("}", "")
            if g.random() < 0.3:
                q = g.choice(ki.ACILIS_E) + g.choice([", ", " "]) + q
            out.append((q, cmd, etiket(q, cmd, args)))
    for _ in range(n * 14):
        q, _, _ = g.choice(ki.DEGIL_E[g.choice(sorted(ki.DEGIL_E))])
        out.append((ki._cumle(q, ki._Slot(g, False), g, False, ki.USLUP_SOHBET), YOK, None))
    for _ in range(n * 6):
        out.append((datagen.grammar_example(g, YOK, "train")[0], YOK, None))
    for _ in range(n * 3):
        i = g.randrange(len(ki.EKSIK_E))
        out.append((ki._cumle(ki.EKSIK_E[i][0], ki._Slot(g, False), g, False), EKSIK[i], None))
    for _ in range(n * 6):
        cmd, q, args = kapsam_disi.kapsam_example(g)
        out.append((q, cmd, etiket(q, cmd, args)))
    # 2027-01-01 sahibin kararı: sınav cümleleri (işlem sınavı dahil) eğitime girmez; aynısı ve çok benzeri atılır
    sinav = ki.sinav_cumleleri()
    sinav_t = [set(x.split()) for x in sinav]

    def _temiz(q: str) -> bool:
        n = ki._norm(q)
        if n in sinav:
            return False
        t = set(n.split())
        return not any(len(t & u) / len(t | u) >= 0.8 for u in sinav_t if t & u)
    out = [r for r in out if _temiz(r[0])]
    if massive:
        rows = [json.loads(x) for x in massive.open(encoding="utf-8")]
        out += [(r["src"], r["cmd"], etiket(r["src"], r["cmd"], json.loads(r["tgt"])["args"])) for r in rows for _ in range(2 if r["cmd"] == YOK else 6)]
    g.shuffle(out)
    return out


def karistir(g: random.Random, toks: list[str], lab: list[int] | None, sozluk: list[str]) -> list[str]:
    """İçerik sözcüklerini rastgele sözcükle değiştirir; istek sözlerini ara sıra düşürür (ezber kırıcı)"""
    icerik = lab or [0] * len(toks)
    out = []
    for w, c in zip(toks, icerik):
        if c and w[0] != "<" and g.random() < 0.35:
            w = g.choice(sozluk)
        elif not c and g.random() < 0.06 and len(toks) > 3:
            continue
        out.append(w)
    return out or toks


def parca_degistir(g: random.Random, toks: list[str], lab: list[int], ara: list[str], havuz: list[list[str]], sozluk: list[str], cevre: list[str]) -> tuple[list[str], list[int], list[str]]:
    """Sınır dersi: içerik bütünüyle başka bir içerikle değişir (görülmemiş söz, başka uzunluk); istek sözleri aynı kalır.
    Sınırı içeriğin kendisi değil çevresi öğretmeli (2026-12-24: "vana anahtarı"nın ilk sözcüğü düşüyordu)."""
    if g.random() < 0.3:  # sesle yazınca noktalama yoktur
        ara = [""] * len(ara)
    if 1 not in lab:
        return toks, lab, ara
    a, b = lab.index(1), len(lab) - lab[::-1].index(1)
    toks = [g.choice(cevre) if not y and w[0] != "<" and g.random() < 0.08 else w for w, y in zip(toks, lab)]  # tanınmayan istek sözü içerik sanılmasın
    if any(w[0] == "<" for w in toks[a:b]) or g.random() < 0.3:
        return toks, lab, ara
    yeni = list(g.choice(havuz)) if g.random() < 0.7 else [g.choice(sozluk) for _ in range(g.choice([1, 2, 2, 3, 3, 4]))]
    if g.random() < 0.5 and len(toks[b - 1]) > 4 and len(yeni[-1]) > 3:  # son sözcüğün eki istek sözüne bağlıdır ("anahtarını"): bazen korunur
        yeni[-1] = yeni[-1] + toks[b - 1][-2:]
    return toks[:a] + yeni + toks[b:], [0] * a + [1] * len(yeni) + [0] * (len(toks) - b), ara[:a + 1] + [""] * (len(yeni) - 1) + ara[b:]


def egit(rows, epochs: int = 6, seed: int = 0):
    import os
    import torch
    LR, L2, LS, TH = 0.05, 1e-6, 0.0, int(os.environ.get("OMP_NUM_THREADS") or os.cpu_count() or 4)
    torch.manual_seed(seed)
    torch.set_num_threads(TH)
    g = random.Random(seed)
    cmds = [YOK] + sorted({c for _, c, _ in rows} - {YOK})
    ix = {c: i for i, c in enumerate(cmds)}
    tk = [([t for _, _, t in tokens(q)], c, lab, aralar(q, tokens(q))) for q, c, lab in rows]
    tk = [x for x in tk if x[0]]
    sozluk = sorted({w for t, _, _, _ in tk for w in t if w[0] != "<" and len(w) > 2})
    say = {c: 0 for c in cmds}
    for _, c, _, _ in tk:
        say[c] += 1
    ort = sum(say.values()) / len(cmds)
    agir = torch.tensor([1.0 if c == YOK else min(2.0, (ort / say[c]) ** 0.5) for c in cmds])
    W = torch.nn.EmbeddingBag(1 << BITS, len(cmds), mode="sum")
    V = torch.nn.EmbeddingBag(1 << SPAN_BITS, 3, mode="sum")  # içerik, ilk sözcük, son sözcük
    havuz = [[w for w, y in zip(t, lab) if y] for t, _, lab, _ in tk if lab and 1 in lab and "<" not in "".join(w[0] for w, y in zip(t, lab) if y)]
    torch.nn.init.zeros_(W.weight)
    torch.nn.init.zeros_(V.weight)
    cevre = sorted({w for t, c, lab, _ in tk for w, y in zip(t, lab or [1] * len(t)) if not y and w[0] != "<"})
    b = torch.nn.Parameter(torch.zeros(len(cmds)))
    vb = torch.nn.Parameter(torch.zeros(3))
    opt = torch.optim.Adam([W.weight, V.weight, b, vb], lr=0.02)
    adim, top = 0, epochs * (len(tk) // 512 + 1)
    for _ in range(epochs):
        g.shuffle(tk)
        for i in range(0, len(tk), 512):
            for p in opt.param_groups:
                p["lr"] = LR * (1 - adim / top) + 0.0005
            adim += 1
            part = tk[i:i + 512]
            fs = [feats(karistir(g, t, lab, sozluk)) for t, _, lab, _ in part]
            off = torch.tensor([0] + [len(f) for f in fs][:-1]).cumsum(0)
            sc = torch.tensor([len(f) ** -0.5 for f in fs])[:, None]
            loss = torch.nn.functional.cross_entropy(W(torch.tensor([x for f in fs for x in f]), off) * sc + b, torch.tensor([ix[c] for _, c, _, _ in part]),
                                                     weight=agir, label_smoothing=LS)
            sp = [(c, *parca_degistir(g, t, lab, ara, havuz, sozluk, cevre)) for t, c, lab, ara in part if lab and g.random() < 0.6]
            sp = [x for x in sp if len(x[1]) <= 48]
            if sp:
                fl = [span_feats(t, k, c, ar) for c, t, _, ar in sp for k in range(len(t))]
                so = torch.tensor([0] + [len(f) for f in fl][:-1]).cumsum(0)
                z = V(torch.tensor([x for f in fl for x in f]), so) + vb
                # Bütün aralıklar yarışır (içerik yok = 0 puan): aralık puanı = sözcüklerin toplamı + baş + son
                M = max(len(t) for _, t, _, _ in sp)
                at = torch.tensor([i * M + k for i, (_, t, _, _) in enumerate(sp) for k in range(len(t))])
                Z = torch.zeros(len(sp) * M, 3).index_put((at,), z).view(len(sp), M, 3)
                dolu = torch.zeros(len(sp) * M, dtype=torch.bool).index_fill(0, at, True).view(len(sp), M)
                P = torch.cat([torch.zeros(len(sp), 1), Z[:, :, 0].cumsum(1)], 1)
                S = P[:, None, 1:] - P[:, :-1, None] + Z[:, :, None, 1] + Z[:, None, :, 2]
                gec = dolu[:, :, None] & dolu[:, None, :] & torch.ones(M, M, dtype=torch.bool).triu()
                S = torch.cat([torch.zeros(len(sp), 1), S.masked_fill(~gec, -1e9).view(len(sp), -1)], 1)
                hedef = torch.tensor([1 + y.index(1) * M + len(y) - 1 - y[::-1].index(1) if 1 in y else 0 for _, _, y, _ in sp])
                loss = loss + torch.nn.functional.cross_entropy(S, hedef)
            loss = loss + L2 * (W.weight ** 2).sum()
            opt.zero_grad()
            loss.backward()
            opt.step()
    return cmds, W.weight.detach(), b.detach(), V.weight.detach(), vb.detach()


class Secici:
    """Dosyadaki (8 bit) modelin Python okuyucusu: eğitim ölçümü telefondaki sayılarla yapılır"""

    def __init__(self, data: bytes):
        import numpy as np
        assert data[:4] == b"ARS2"
        n = struct.unpack("<I", data[4:8])[0]
        self.meta = json.loads(data[8:8 + n])
        self.cmds, C, at = self.meta["cmds"], len(self.meta["cmds"]), 8 + n
        self.W = np.frombuffer(data, np.int8, (1 << BITS) * C, at).reshape(-1, C).astype(np.float32) * self.meta["w"]
        self.V = np.frombuffer(data, np.int8, 3 << SPAN_BITS, at + (1 << BITS) * C).reshape(-1, 3).astype(np.float32) * self.meta["v"]

    def olasilik(self, q: str):
        import numpy as np
        f = feats([t for _, _, t in tokens(q)])
        z = self.W[f].sum(0) / max(1, len(f)) ** 0.5 + np.array(self.meta["b"], np.float32)
        z = np.exp(z - z.max())
        return z / z.sum()

    def sec(self, q: str) -> tuple[str, float]:
        p = self.olasilik(q)
        i = int(p.argmax())
        return self.cmds[i], float(p[i])

    def icerik(self, q: str, cmd: str) -> list[int]:
        import numpy as np
        tok = tokens(q)
        w, ara = [x for _, _, x in tok], aralar(q, tok)
        z = np.array([self.V[span_feats(w, i, cmd, ara)].sum(0) for i in range(len(w))]) + np.array(self.meta["vb"], np.float32)
        best, ab = 0.0, None
        for i in range(len(w)):
            t = 0.0
            for j in range(i, len(w)):
                t += float(z[j, 0])
                p = t + float(z[i, 1]) + float(z[j, 2])
                if p > best:
                    best, ab = p, (i, j)
        return [int(ab is not None and ab[0] <= i <= ab[1]) for i in range(len(w))]


def paketle(cmds, W, b, V, vb, kaynak: list[dict]) -> bytes:
    wq, vq = float(W.abs().max()) / 127, float(V.abs().max()) / 127
    meta = {"cmds": cmds, "b": [round(float(x), 5) for x in b], "w": wq, "v": vq, "vb": [round(float(x), 5) for x in vb], "bits": BITS, "span_bits": SPAN_BITS, "kaynak": kaynak}
    m = json.dumps(meta, ensure_ascii=False).encode()
    return b"ARS2" + struct.pack("<I", len(m)) + m + (W / wq).round().char().numpy().tobytes() + (V / vq).round().char().numpy().tobytes()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=SHARED / "core-model" / "arac-secici.bin")
    p.add_argument("--massive", type=Path)
    p.add_argument("--n", type=int, default=400)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--epochs", type=int, default=8)
    a = p.parse_args()
    if a.massive and a.out.resolve() == (SHARED / "core-model" / "arac-secici.bin").resolve():
        raise SystemExit("dış veriyle eğitilen araç seçici telefona giden dosyaya yazılmaz (sahibin kararı 2027-01-01)")
    rows = ornekler(a.seed, a.n, a.massive)
    assert {c for _, c, _ in rows} <= set(ki.IS) | {YOK}
    from .massive import DATA_SOURCES
    kaynak = [{"id": "kurgu-isler + dilbilgisi", "license": "orion-kendi"}] + ([DATA_SOURCES[0]] if a.massive else [])
    a.out.write_bytes(paketle(*egit(rows, a.epochs, a.seed), kaynak))
    esitlik(a.out)
    print(len(rows), a.out.stat().st_size)


ORNEK_CUMLE = ["Bütçem 8.000 lira, tık başına 5 lira düşerse kaç kişi gelir?", "good night ne demek", "Kerem'e geç kalacağımı ilet", "Şu depoya bir bak: kotlin/ktor",
               "https://ornek.com sayfasında ne yazıyor", "#1E88E5 ile ne gider", "akşam 9'da ilaç içeceğim, beni uyandır", "bugün canım çok sıkkın", "İĞNE İPLİK AL diye yaz bir yere", "vana anahtarını yenilemeyi hatırlatma, sil onu", "salı günkü toplantıyı perşembeye al"]


def esitlik(model: Path) -> None:
    """Telefondaki okuyucu (AracSeciciTest) aynı dosyadan aynı sonucu vermeli: örnek cümleler ve paylar."""
    m = Secici(model.read_bytes())
    out = []
    for q in ORNEK_CUMLE:
        p = m.olasilik(q)
        o = p.argsort()[::-1]
        out.append({"q": q, "tok": [t[2] for t in tokens(q)], "icerik": m.icerik(q, m.cmds[o[0]]), "cmd": m.cmds[o[0]], "prob": round(float(p[o[0]]), 4), "share": round(float(p[o[0]] / (p[o[0]] + p[o[1]])), 4)})
    model.with_name("arac-secici-ornek.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
