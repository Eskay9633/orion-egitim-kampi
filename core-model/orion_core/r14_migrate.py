"""Local migration from an already assembled, immutable R13 source."""
from pathlib import Path
import hashlib,torch,shutil,json,os
from . import dialog_guard as g,grow,muon
from .model import TinyGpt,GptConfig
PARTS=[(1900000000,'dcfc16ab9dc5bcfd1431d0bcafed6acea26035f8944a0d0f29a24ff747d5bff9'),(1137201009,'bbcf0313ad3dbfbbae95c9bb0828b6b3e916d291399c5001ca3a4ae6fd43bc03')]
def require(ok):
 if not ok: raise ValueError('R14 doğrulaması başarısız')
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check_parts(p,parts):
 with p.open('rb') as f:
  for size,sha in parts:
   h=hashlib.sha256()
   while size:
    b=f.read(min(1<<20,size));require(b);size-=len(b);h.update(b)
   require(h.hexdigest()==sha)
  require(not f.read(1))
def load(p):
 return torch.load(p,weights_only=True,map_location='cpu',mmap=True)
def preflight(folder,candidate):
 base=folder/'tokenizer.json'
 file=folder/'delta.pt'
 require(digest(base)=='7e31ea1b281c07117658b2dce17df516567471a9e5ad5a351aaa8dd7773317df')
 require(digest(candidate)=='1382ccd48d6ed2e1e4b4393697d7a7f1e22e55b741d743fd31146062461e7bfb')
 require(digest(file)=='ec05ccce3d717dc9693b26546199e53d65571fa2c430412c457824b36c2de217')
 delta=load(file)
 m=delta['manifest']
 require(dict(m,sha256=digest(file))==json.loads((folder/'manifest.json').read_text()))
 new=g.checked(candidate)
 require(m['old']==g.identity(g.checked(base))==g.identity(new,16384))
 require(m['tokenizer_sha256']==g.identity(new) and m['step']==98240 and m['optimizer']=='muon')
 require(delta['embedding'].shape==(1024,1024) and torch.isfinite(delta['embedding']).all())
 require(len(delta['moments'])==2 and all(v.shape==(1024,1024) and not v.any() for v in delta['moments'].values()))
 return delta
def extend(src,base,candidate):
 old=g.checked(base);new=g.checked(candidate)
 require(all(new.vocab[i]==v for i,v in old.vocab.items()) and g.identity(old)==g.identity(new,16384))
 g.check_checkpoint(src,new,base)
 cfg=GptConfig(**src['config'])
 merges=new.merges[len(old.merges):]
 require(len(merges)==1024)
 sd,c=grow.extend_state(src['model'],cfg,new_merges=merges)
 def eq(a,b):return torch.equal(a.reshape(-1).view(torch.uint8),b.reshape(-1).view(torch.uint8))
 for k,v in src['model'].items():require(eq(v,sd[k][:len(v)]))
 w=sd['tok.weight']
 for i,(a,b) in enumerate(merges,16384):require(eq(w[i],((w[a].float()+w[b].float())/2).to(w.dtype)))
 with torch.device('meta'):m=TinyGpt(c)
 m.load_state_dict(sd,assign=True,strict=True)
 require(m.tok.weight.data_ptr()==w.data_ptr() and not any('lm_head' in k for k in sd))
 kind=src.get('optim','adamw');print(kind,src.get('step'))
 opt=muon.build(m,0.001,muon_lr=0.02) if kind=='muon' else torch.optim.AdamW(m.parameters())
 opt.load_state_dict(src['opt'])
 n=grow.pad_opt_state(opt)
 require(n==2)
 out=opt.state_dict()
 count=0;delta={}
 for idx,s in src['opt']['state'].items():
  for k,v in s.items():
   t=out['state'][idx][k]
   if torch.is_tensor(v):
    count+=1
    if v.shape!=t.shape:
     require(v.shape==(16384,c.d_model) and not t[16384:].any())
     delta[idx,k]=t[16384:].clone()
     t=t[:16384]
    require(eq(v,t))
   else:require(t==v)
 require(len(delta)==2)
 updated=dict(src,config=c.to_dict(),model=sd,opt=out,tokenizer_sha256=g.identity(new))
 g.check_checkpoint(updated,new,base)
 manifest=dict(step=src.get('step'),config=c.to_dict(),optimizer=kind,opt_tensors=count,padded=n,model_tensors=len(sd),tokenizer_sha256=g.identity(new),old=g.identity(old),source='kaggle-devam-dev',standalone=False)
 return updated,dict(manifest=manifest,embedding=w[16384:].clone(),moments=delta)
def save(updated,path,candidate):
 with path.open('xb') as f:torch.save(updated,f)
 read=load(path)
 g.check_checkpoint(read,g.checked(candidate),candidate)
 def same(a,b):
  if torch.is_tensor(a):require(torch.equal(a.reshape(-1).view(torch.uint8),b.reshape(-1).view(torch.uint8)))
  elif isinstance(a,dict):
   require(a.keys()==b.keys())
   for k in a:same(a[k],b[k])
  elif isinstance(a,(list,tuple)):
   require(len(a)==len(b))
   for x,y in zip(a,b):same(x,y)
  else:require(a==b)
 same(updated,read)
 return digest(path)
def migrate(folder,candidate,source,target):
 delta=preflight(folder,candidate)
 require(not target.exists() and shutil.disk_usage(target.parent).free>3400000000)
 check_parts(source,PARTS)
 updated,actual=extend(load(source),folder/'tokenizer.json',candidate)
 require(actual['manifest']==delta['manifest'])
 require(torch.equal(actual['embedding'],delta['embedding']))
 require(actual['moments'].keys()==delta['moments'].keys())
 for key,v in actual['moments'].items():require(torch.equal(v,delta['moments'][key]))
 return save(updated,target,candidate)
if __name__=='__main__':
 import sys
 print(migrate(*map(Path,sys.argv[1:])))
