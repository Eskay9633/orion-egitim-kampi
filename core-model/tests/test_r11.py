import copy
import json
import numpy as np
import pytest
import torch
from orion_core import chat, dialog_guard as dg, grow, r11
from orion_core.bpe import BPE, BOS, EOS, FIRST_MERGE
from orion_core.model import GptConfig, TinyGpt


def test_gold():
    d={'seed':7,'log':[dict(type='pazar',day=4,item='elma',unit='kg',
                            prices=[dict(town='Şafak',price=5),dict(town='Yayla',price=7)])]}
    a,b=next(r11.receipts(d))
    assert r11.ledger(a) and r11.ledger(b)
    assert a['turns'][0][1]!=b['turns'][0][1]
    assert a['turns'][1]==b['turns'][1]
    for i in range(4):
        bad=copy.deepcopy(a)
        bad['turns'][i][1]+=' Tam tersidir.'
        assert not r11.ledger(bad)
    assert not r11.ledger(dict(a,bilgi=''))
    assert not r11.ledger(dict(a,bilgi=a['bilgi'].replace('5 TL','8 TL')))
    assert r11.ledger(dict(a,bilgi=a['bilgi']+' Hava 16 derece.'))


def test_span(tmp_path):
    np.zeros(2048,dtype='uint16').tofile(tmp_path/'train.bin')
    seq=[BOS]+[7]*1022+[EOS,BOS,12,EOS]
    np.array(seq,dtype='uint16').tofile(tmp_path/'dialog.bin')
    dg.mark(tmp_path,[True,True])
    w=chat.Windows(tmp_path,1024,5,1)
    x,y,m=w.batch_mask(4)
    assert m.all() and (x[:,0]==BOS).all() and (y[:,-1]==-100).all()
    assert (y==EOS).sum()==4
    assert torch.equal(chat.Windows(tmp_path,1024,5,1).batch(4)[0],x)
    with pytest.raises(ValueError):chat.Windows(tmp_path,512,5,1)
    w.bounds=[1024,1024,1027];w.progress=lambda:0
    assert not (w.batch(8)[0]==12).any()
    dg.mark(tmp_path,[])
    assert chat.Windows(tmp_path,1024,5,1).spans is None


def test_identity(tmp_path):
    old=BPE([]); a=BPE([(8,9)]); b=BPE([(9,8)])
    cfg=GptConfig(vocab_size=FIRST_MERGE,d_model=8,n_layer=1,n_head=1,d_ff=16,ctx=8)
    model=TinyGpt(cfg)
    sd,cfg2=grow.extend_state(model.state_dict(),cfg,new_merges=a.merges)
    assert torch.equal(sd['tok.weight'][:-1],model.tok.weight)
    assert torch.equal(sd['tok.weight'][-1],model.tok.weight[[8,9]].mean(0))
    new=TinyGpt(cfg2);new.load_state_dict(sd)
    assert not any('lm_head' in name for name,_ in new.named_parameters())
    opt=torch.optim.AdamW(new.parameters())
    opt.state[new.tok.weight]['exp_avg']=torch.ones_like(model.tok.weight)
    assert grow.pad_opt_state(opt)==1
    assert not opt.state[new.tok.weight]['exp_avg'][-1].any()
    ck=dict(config=cfg2.to_dict(),model=sd,tokenizer_sha256=dg.identity(a))
    path=tmp_path/'ck.pt';torch.save(ck,path)
    dg.check_checkpoint(torch.load(path,weights_only=True),a,path)
    with pytest.raises(ValueError):dg.check_checkpoint(ck,b,path)
    assert dg.identity(old)==dg.identity(a,FIRST_MERGE)
    p=tmp_path/'tokenizer.json';a.save(p);dg.checked(p)
    obj=json.loads(p.read_text());obj['specials'].reverse();p.write_text(json.dumps(obj))
    with pytest.raises(ValueError):dg.checked(p)


def test_prepare(tmp_path,monkeypatch):
    monkeypatch.setattr(chat,'persona_dialogues',lambda *a,**k:[])
    p=tmp_path/'rows'; tok=tmp_path/'t.json';BPE([]).save(tok)
    r=r11.seal(dict(kind='aritmetik-carpim',source='kurgu-kasaba',license='orion-kendi',
        training_allowed=True,turns=[['4 kilo peynir lazım, kilosu 195 TL. Toplam ne tutar?', '4 × 195 = 780. Sonuç: 780 TL.'],['İki kilo alsam kaç lira eder?', 'İki kilo için toplam 390 lira ödersin.']]))
    p.write_text(json.dumps(r))
    out=tmp_path/'data'
    chat.prepare(out,5000,512,texts=['Bugün hava açık. '*50]*4,tokenizer=tok,open_data=False,extra_dialogs=str(p))
    assert np.load(out/'sim-spans.npy').shape==(2,1)
    x,y=chat.Windows(out,1024,7,1).batch(1)
    assert x[0,0]==BOS and (y==EOS).sum()==1


def test_equal_width_fixture():
    # Aynı genişlikte farklı son birleşimler ve eski önek
    a=BPE([(8,9),(9,10)]);b=BPE([(8,9),(10,11)])
    assert dg.identity(a,FIRST_MERGE+1)==dg.identity(b,FIRST_MERGE+1)
    assert dg.identity(a)!=dg.identity(b)


def test_gate_negative_and_unchanged():
    o={'acik':[1,2]};e={'pazar':[1],'kayit':[dict(kap=7,yuk=8)]}
    sale={'kayit':[dict(gun=2,al=2)],'tamam':True}
    path=r11.bag.gecis(o,e,sale)
    assert path==r11.bag.gecis(o,e,dict(sale,iz=['Başka anlatım']))
    assert path!=r11.bag.gecis(o,dict(e,pazar=[]),sale)
    assert path!=r11.bag.gecis(o,e,dict(sale,tamam=False))


def test_kd_mask():
    x=torch.zeros(1,3,5);y=x.clone();y[0,2,2]=3
    assert chat.kd_loss(x,y).item()>0
    assert chat.kd_loss(x,y,valid=torch.tensor([[True,True,False]])).item()==0
