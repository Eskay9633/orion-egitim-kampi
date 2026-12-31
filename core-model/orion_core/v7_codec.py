"""Tokenizer V7 laboratuvar kodlayıcısı (2026-12-31, sahip onaylı uyumluluk işi). KAPALI: varsayılan hiçbir yol açmaz.

V7, V6'nın (19.785) üstüne 134 çift ekleyen özel aday (`docs/planlama/orion-simulasyon/v7-lab/candidate.json`).
Kurallar (SIRADAKI "tokenizer V7 uyumluluk işi"):
  * Ayrı kimlik: TypedV6'dan TÜREMEZ; `isinstance(x, TypedV6)` V7 için yanlıştır, V6 kimliğini, V6 tekrar
    kaydını ya da V6 göç planını devralamaz (`dialog_guard.identity` V7'ye kendi özetini verir).
  * Kapalı varsayılan: `TypedV7(..., etkin=True)` açıkça verilmezse kurulmaz. Eğitim yolu V7'yi yalnız tek dosyalık
    paketten (`format: orion-typed-v7`, `paket_yaz`) tanır; paket ancak sahibin kararıyla konur (2026-12-31: "iki uzun
    koşu, sonra Oturum 12 V7 ile"; aynı gün: V7 sözlüğü açık depoya girebilir, Orion Lisansı). Aktif 17.408 dosyası değişmez.
  * Düz metin: eğitim ve sınav yolları metin kodlar. `encode(str)` rol etiketlerini satır başından ayırır ve kaydı
    `record` ile BİREBİR aynı kodlar (test: `str(Dialogue)` == kayıt); etiketsiz metin yalnız gövde olarak kodlanır.
  * Sessiz kesme yok: pencereye (1024) sığmayan konuşma `karantina` ile ayrılır, kesilmez.
Kodlama laboratuvardaki Lab7 + Trial ile birebir aynıdır (test: tests/test_v7_codec.py, özel depoda lab koduna karşı).
"""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from .bpe import BPE
from .v6_codec import CONTROL, RULES as V6_RULES, SHA as V6_SHA, WORDS, TypedV6

CANDIDATE_SHA = "0b72494f3bad465ed7e4e5f15fe6dfe3450fbad7d4f7ffc363c660334abbca21"
RULES = "orion/typed-fields/v7-lab/overlay-pairs"
V6_SIZE = 19785
LABEL_IDS = range(19456, 19463)  # V6 rol etiketleri (Bilgi/Kullanıcı/Orion; düz ve satır başı)
CTX = 1024
PAKET = "orion-typed-v7"
# Satır başındaki rol etiketi (öncesindeki satır sonu etikete dahil); kayıt düzeni TypedV6.record ile aynı
_ETIKET = re.compile(r"((?:^|\n)(?:Kullanıcı:|Orion:|Bilgi:))")


def kimlik() -> str:
    """V7 kimliği: V6 SHA + aday SHA + kural adı. V6 kimliğiyle asla aynı değildir."""
    return hashlib.sha256(f"{RULES}:{V6_SHA}:{CANDIDATE_SHA}".encode()).hexdigest()


class TypedV7(BPE):
    """V6 tabanı + en kısa harf yolu + 134 çift. Roller yalnız yapılandırılmış alanlardan gelir."""

    typed = True

    def __init__(self, v6_raw: bytes, candidate_raw: bytes, *, etkin: bool = False):
        if not etkin:
            raise ValueError("V7 kapalı: yalnız açık laboratuvar çağrısıyla (etkin=True) kurulur")
        if hashlib.sha256(candidate_raw).hexdigest() != CANDIDATE_SHA:
            raise ValueError("V7 aday SHA")
        doc = json.loads(candidate_raw)
        if doc.get("format") != "orion-v7-lab-overlay" or doc.get("parent") != V6_SHA:
            raise ValueError("V7 adayı V6 üstüne kurulmamış")
        self._v6 = TypedV6(v6_raw)  # iç taban; dışarı verilmez
        self._raws = (v6_raw, candidate_raw)
        super().__init__(list(self._v6.merges), self._v6.pattern)
        self.vocab = dict(self._v6.vocab)
        self.rules = {}
        for i, (a, b) in enumerate(doc["pairs"]):
            self.rules[(a, b)] = V6_SIZE + i
            self.vocab[V6_SIZE + i] = self.vocab[a] + self.vocab[b]
            self.merges.append((a, b))
        if self.vocab_size != V6_SIZE + len(doc["pairs"]) or any(min(p) in LABEL_IDS or max(p) in LABEL_IDS for p in self.rules):
            raise ValueError("V7 çiftleri etiketlere dokunamaz")
        self.labels = self._v6.labels
        self._tree = {}
        for i, b in self._v6.vocab.items():
            if i >= LABEL_IDS.start:
                continue
            try:
                s = b.decode()
            except UnicodeDecodeError:
                continue
            if not s.removeprefix(" ").isalpha():
                continue
            node = self._tree
            for ch in s:
                node = node.setdefault(ch, {})
            node.setdefault(None, i)

    @property
    def vocab_size(self) -> int:
        return max(self.vocab) + 1

    def to_json(self):
        v6_raw, cand_raw = self._raws
        return {"format": PAKET, "version": 1, "rules": RULES, "v6": v6_raw.decode("utf-8"),
                "aday": cand_raw.decode("utf-8")}

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_json(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    @classmethod
    def paketten(cls, doc: dict) -> "TypedV7":
        if set(doc) != {"format", "version", "rules", "v6", "aday"} or doc["format"] != PAKET or doc["version"] != 1 \
                or doc["rules"] != RULES:
            raise ValueError("V7 paketi bozuk")
        return cls(doc["v6"].encode("utf-8"), doc["aday"].encode("utf-8"), etkin=True)

    def extend(self, *args, **kwargs):
        raise ValueError("V7 sabit")

    @lru_cache(maxsize=400_000)
    def _shortest(self, s: str) -> tuple:
        orig = tuple(self._v6.word(s))
        if len(orig) < 2 or not s.removeprefix(" ").isalpha() or len(s) > 96:
            return orig
        best = {len(s): ()}
        for start in reversed(range(len(s))):
            node = self._tree
            for end in range(start + 1, len(s) + 1):
                node = node.get(s[end - 1])
                if not node:
                    break
                if None in node and end in best:
                    seq = (node[None],) + best[end]
                    if start not in best or len(seq) < len(best[start]):
                        best[start] = seq
        alt = best.get(0, orig)
        return alt if len(alt) < len(orig) else orig

    def _base_body(self, s: str) -> list[int]:
        if CONTROL.search(s) or '"cmd"' in s:  # araç/rol satırı: V6 gövdesi aynen (söz kalıbı yok)
            return self._v6.body(s)
        chunks = WORDS.findall(s)
        out, i = [], 0
        while i < len(chunks):
            a = chunks[i]
            i += 1
            if i < len(chunks) and a + chunks[i] in self._v6.phrases:
                out.append(self._v6.phrases[a + chunks[i]])
                i += 1
            elif a in self._v6.extra:
                out.append(self._v6.extra[a])
            else:
                out.extend(self._shortest(a))
        return out

    def body(self, s: str) -> list[int]:
        src = self._base_body(s)
        out, i = [], 0
        while i < len(src):
            hit = self.rules.get(tuple(src[i:i + 2]))
            if hit is not None:
                out.append(hit)
                i += 2
            else:
                out.append(src[i])
                i += 1
        return out

    record = TypedV6.record  # aynı kayıt düzeni (etiket, maske); self.body V7'ninkidir

    def encode(self, text):
        from .cevap_kaybi import Dialogue
        if isinstance(text, Dialogue):
            return self.record(text.turns, text.head)[0]
        return self.metin(text)[0]

    def metin(self, text: str) -> tuple[list[int], list[int]]:
        """Düz metin → (belirteçler, kayıp maskesi). Satır başındaki "Kullanıcı:", "Orion:", "Bilgi:" etiket olur (öncesindeki
        satır sonu etikete dahil, kayıttaki gibi); aradaki metin `body` ile. Maske: "Orion:" etiketinden sonraki gövde 1,
        geri kalanı 0; metinde hiç "Orion:" yoksa (düz metin) hepsi 1."""
        ids, mask = [], []
        parts = _ETIKET.split(text)
        cevapli = any(p in ("Orion:", "\nOrion:") for p in parts[1::2])
        cevap = False
        for j, p in enumerate(parts):
            if j % 2:
                plain, nl = self.labels[p.lstrip("\n")]
                ids.append(nl if p.startswith("\n") else plain)
                mask.append(0)
                cevap = p.endswith("Orion:")
            elif p:
                b = self.body(p)
                ids.extend(b)
                mask.extend([1 if (cevap or not cevapli) else 0] * len(b))
        return ids, mask


def paket_yaz(v6_path, candidate_path, out_path) -> str:
    """Eğitim için tek dosya: V6 tabanı + V7 adayı (ham baytlar aynen). Dönüş: dosyanın sha256'sı."""
    codec = TypedV7(Path(v6_path).read_bytes(), Path(candidate_path).read_bytes(), etkin=True)
    codec.save(out_path)
    if TypedV7.paketten(json.loads(Path(out_path).read_text(encoding="utf-8"))).vocab_size != codec.vocab_size:
        raise ValueError("V7 paketi geri okunamadı")
    return hashlib.sha256(Path(out_path).read_bytes()).hexdigest()


def is_v7(x) -> bool:
    return isinstance(x, TypedV7)


def karantina(codec, dialogues, ctx: int = CTX):
    """Pencereye sığmayan konuşmayı KESMEDEN ayırır. Dönüş: (sığanlar, [(sıra, uzunluk)]).
    Uzunluk BOS + kayıt + EOS; eğitim penceresi ctx+1 belirteç okur, ölçü laboratuvardakiyle aynı (n > ctx dışarıda)."""
    from .cevap_kaybi import kodla
    sigan, disari = [], []
    for j, d in enumerate(dialogues):
        ids, mask = kodla(codec, d)
        n = len(ids) + 2
        if n > ctx:
            disari.append((j, n))
        else:
            sigan.append((d, ids, mask))
    return sigan, disari


def v7_growth_plan(ck, active_path, codec):
    """Açık laboratuvar göçü: 17.408 checkpoint → V7. Önce eski kimlik doğrulanır, sonra önek; eklenecek birleştirmeler döner.
    V6 kimliği burada hiçbir şeyi doğrulamaz (V6 göçü ayrı: dialog_guard.v6_growth_plan)."""
    from .dialog_guard import checked, check_checkpoint
    from .v6_codec import ACTIVE
    if not is_v7(codec) or hashlib.sha256(active_path.read_bytes()).hexdigest() != ACTIVE:
        raise ValueError("Beklenen: sabit 17408 → V7")
    old = checked(active_path)
    check_checkpoint(ck, old, active_path)
    if (ck["config"]["vocab_size"] != old.vocab_size or old.pattern != codec.pattern
            or old.merges != codec.merges[:len(old.merges)]):
        raise ValueError("Tokenizer öneki uyuşmuyor")
    return codec.merges[len(old.merges):]


def require_v7_replay(meta, codec):
    if (not is_v7(codec) or meta.get("tokenizer_sha256") != kimlik()
            or meta.get("mask") != "typed-answer-eos-v1" or meta.get("ctx") != CTX):
        raise ValueError("Tekrar kaydı V7 ile yeniden kodlanmalı")


assert kimlik() != hashlib.sha256((V6_RULES + ":" + V6_SHA).encode()).hexdigest()
