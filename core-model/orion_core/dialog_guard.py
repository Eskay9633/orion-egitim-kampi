"""Orion diyalog aralıkları ve devam noktası sözlük kimliği."""
import hashlib
import json
import numpy as np
from .bpe import BPE, BOS, EOS, FIRST_MERGE, PAD


ACTIVE_SIZE = 17408  # aktif sohbet tokenizer'ı (v6_codec.ACTIVE)


def identity(bpe, size=None):
    from .v6_codec import TypedV6, RULES, SHA
    from .v7_codec import is_v7, kimlik
    if is_v7(bpe):  # V7 kendi kimliğini taşır; V6 özetini asla devralmaz (TypedV6'dan türemez)
        if size == ACTIVE_SIZE:  # devam: 17.408 öneki düz BPE'dir, aktif tokenizer'ın kimliğiyle karşılaştırılır (göç)
            return identity(BPE(list(bpe.merges[:ACTIVE_SIZE - FIRST_MERGE]), bpe.pattern))
        if size not in (None, bpe.vocab_size):
            raise ValueError("V7 için açık göç gerekli")
        return kimlik()
    if isinstance(bpe, TypedV6):
        if size not in (None, bpe.vocab_size):
            raise ValueError("Explicit V6 migration required")
        return hashlib.sha256((RULES + ":" + SHA).encode()).hexdigest()
    doc = bpe.to_json()
    if size is not None and getattr(bpe, "ifade", None) and size != bpe.vocab_size:
        raise ValueError("İfade katmanlı sözlükte kısmi boy yok")
    if size is not None:
        if not FIRST_MERGE <= size <= bpe.vocab_size:
            raise ValueError("Sözlük boyutu uyuşmuyor")
        doc['merges'] = doc['merges'][:size-FIRST_MERGE]
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def checked(path, *, enable_v6=False):
    m = BPE.load(path, enable_v6=enable_v6)
    if json.loads(path.read_text(encoding='utf8')) != json.loads(json.dumps(m.to_json())):
        raise ValueError("Özel token veya tokenizer biçimi değişmiş")
    return m


def check_checkpoint(ck, bpe, legacy):
    n = ck['config']['vocab_size']
    if ck['model']['tok.weight'].shape != (n, ck['config']['d_model']):
        raise ValueError("Embedding boyutu uyuşmuyor")
    old = ck.get('tokenizer_sha256')
    if old is None:
        if n>16384:
            raise ValueError("Genişletilmiş sözlükte checkpoint özeti zorunlu")
        if not legacy.is_file():
            raise ValueError("Eski checkpoint için özgün tokenizer gerekli")
        source = checked(legacy)
        if source.vocab_size != n:
            raise ValueError("Kaynak tokenizer boyutu")
        old = identity(source)
    if old != identity(bpe,n):
        raise ValueError("Checkpoint tokenizer kimliği farklı")


def mark(data, flags):
    path = data/'sim-spans.npy'
    if not any(flags):
        path.unlink(missing_ok=True)
        return
    buf = np.memmap(data/'dialog.bin', dtype=np.uint16, mode='r')
    starts = np.flatnonzero(buf == BOS)
    ends = np.flatnonzero(buf == EOS)+1
    if (len(starts)!=len(flags) or len(ends)!=len(flags) or starts[0]!=0 or ends[-1]!=len(buf)
            or not np.array_equal(starts[1:],ends[:-1]) or np.any(starts>=ends)):
        raise ValueError("Diyalog sınırı bozuk")
    np.save(path, np.stack((starts[flags], ends[flags])))


def sample(src, spans, end, ctx, rng):
    """Simülasyon turunu kesmeden sığan ardışık kayıtları paketle."""
    return sample_span(src, spans, end, ctx, rng)[0]


def sample_span(src, spans, end, ctx, rng):
    """sample() ile aynı; ayrıca pencerenin kaynaktaki [pos, stop) aralığı (kayıp maskesi için)."""
    starts, ends = spans
    pos = int(rng.integers(end))
    j = int(np.searchsorted(ends, pos, side='right'))
    if j<len(starts) and starts[j]<=pos:
        pos = int(starts[j])
        stop = min(end,pos+ctx+1)
        k = int(np.searchsorted(ends, stop, side='right'))
        if k<=j:
            raise ValueError("Simülasyon konuşması pencereye sığmıyor")
        # Aradaki başka kaynakları kesme.
        while j+1<k and starts[j+1]==ends[j]:
            j+=1
        stop = int(ends[j])
    else:
        stop = min(end,int(starts[j]) if j<len(starts) else end)
        left = int(ends[j-1]) if j else 0
        pos = max(left,min(pos,stop-ctx-1))
        stop = min(stop,pos+ctx+1)
    x = np.full(ctx+1,PAD,dtype=np.int64)
    x[:stop-pos] = src[pos:stop]
    return x, pos, stop


def v6_growth_plan(ck, active_path, candidate):
    """Explicit lab migration only. Existing replay must be re-encoded from typed records."""
    from .v6_codec import ACTIVE, TypedV6
    if not isinstance(candidate, TypedV6) or hashlib.sha256(active_path.read_bytes()).hexdigest() != ACTIVE:
        raise ValueError("Expected pinned 17408 -> V6")
    old = checked(active_path)
    check_checkpoint(ck, old, active_path)
    if (ck['config']['vocab_size'] != old.vocab_size or old.pattern != candidate.pattern
            or old.merges != candidate.merges[:len(old.merges)]):
        raise ValueError("Tokenizer prefix mismatch")
    return candidate.merges[len(old.merges):]


def require_v6_replay(meta, codec):
    from .v6_codec import TypedV6
    if (not isinstance(codec, TypedV6) or meta.get('tokenizer_sha256') != identity(codec)
            or meta.get('mask') != 'typed-answer-eos-v1' or meta.get('ctx') != 1024):
        raise ValueError("Re-encode replay with typed V6")
