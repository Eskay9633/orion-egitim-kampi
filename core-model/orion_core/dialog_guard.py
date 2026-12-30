"""Orion diyalog aralıkları ve devam noktası sözlük kimliği."""
import hashlib
import json
import numpy as np
from .bpe import BPE, BOS, EOS, FIRST_MERGE, PAD


def identity(bpe, size=None):
    doc = bpe.to_json()
    if size is not None:
        if not FIRST_MERGE <= size <= bpe.vocab_size:
            raise ValueError("Sözlük boyutu uyuşmuyor")
        doc['merges'] = doc['merges'][:size-FIRST_MERGE]
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def checked(path):
    m = BPE.load(path)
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
