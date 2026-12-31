"""Opt-in laboratory codec. No plain-text role inference or tool execution."""
import hashlib
import json
from pathlib import Path
import regex
from .bpe import BPE, FIRST_MERGE, LEGACY_PRETOKENIZE

SHA = "25f5a98936e0cd86d369fd82a829b7a7aafaeccb1ed907ef371f45663b74a7ee"
RULES = "orion/typed-fields/v6.1/no-macros"
ACTIVE = "1382ccd48d6ed2e1e4b4393697d7a7f1e22e55b741d743fd31146062461e7bfb"
WORDS = regex.compile(LEGACY_PRETOKENIZE)
CONTROL = regex.compile(r"(?m)^\s*(?:İş:|Kullanıcı:|Orion:|Bilgi:)")


def info(head):
    if not head:
        return ""
    if not head.startswith("Bilgi: ") or not head.endswith("\n"):
        raise ValueError("V6 requires a typed information field")
    value = head[7:-1]
    if not value or " ".join(value.split()) != value:
        raise ValueError("Noncanonical information")
    return value


class TypedV6(BPE):
    def __init__(self, raw):
        if hashlib.sha256(raw).hexdigest() != SHA:
            raise ValueError("V6 SHA")
        self.raw = raw
        doc = json.loads(raw)
        super().__init__(doc["merges"], doc["pretokenize"])
        n = doc["base_size"]
        self.base = BPE(self.merges[:n-FIRST_MERGE], self.pattern)
        self.bridge = {self.merges[i-FIRST_MERGE]: i for i in range(n, n+doc["bridge_add"])}
        self.phrases = {r["pair"]: r["id"] for r in doc["phrase_rules"]}
        self.extra = doc["extra_word_rules"]
        self.labels = {r["label"]: (r["plain_id"], r["newline_id"]) for r in doc["post_merge_rules"]}

    def to_json(self):
        return json.loads(self.raw)

    def save(self, path):
        Path(path).write_bytes(self.raw)

    def extend(self, *args, **kwargs):
        raise ValueError("Pinned V6")

    def word(self, s):
        chunks = self.base._pre.findall(s)
        if len(chunks) < 2 or not regex.fullmatch(r" ?\p{L}+", s) or s.strip() in self.labels_without_colon:
            return self.base.encode(s)
        spans = [(t, j, j) for j, c in enumerate(chunks) for t in self.base._encode_chunk(c)]
        while True:
            choices = [(self.bridge[a, b], i)
                       for i, ((a, l, _), (b, _, r)) in enumerate(zip(spans, spans[1:]))
                       if l != r and (a, b) in self.bridge]
            if not choices:
                return [t for t, _, _ in spans]
            token, i = min(choices)
            spans[i:i+2] = [(token, spans[i][1], spans[i+1][2])]

    labels_without_colon = ("Bilgi", "Kullanıcı", "Orion")

    def body(self, s):
        chunks = WORDS.findall(s)
        safe = not CONTROL.search(s)
        result = []
        i = 0
        while i < len(chunks):
            part = chunks[i]
            i += 1
            if safe and i < len(chunks) and part + chunks[i] in self.phrases:
                result.append(self.phrases[part + chunks[i]])
                i += 1
            elif safe and part in self.extra:
                result.append(self.extra[part])
            else:
                result.extend(self.word(part))
        return result

    def record(self, turns, head="", question=None):
        ids, mask = [], []

        def add(tokens, answer=0):
            ids.extend(tokens)
            mask.extend([answer] * len(tokens))

        if head:
            add([self.labels["Bilgi:"][0]] + self.body(" " + info(head)))
        for q, a in turns:
            add([self.labels["Kullanıcı:"][bool(ids)]] + self.body(" " + q))
            add([self.labels["Orion:"][1]])
            add(self.body(" " + a), 1)
        if question is not None:
            add([self.labels["Kullanıcı:"][bool(ids)]] + self.body(" " + question))
            add([self.labels["Orion:"][1]])
        return ids, mask

    def encode(self, text):
        from .cevap_kaybi import Dialogue
        if not isinstance(text, Dialogue):
            raise ValueError("V6 requires typed turns")
        return self.record(text.turns, text.head)[0]
