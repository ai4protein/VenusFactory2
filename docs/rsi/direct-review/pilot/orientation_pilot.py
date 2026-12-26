"""Diagnostic on already exposed 2025 and 2024 citation and 2008 indexing panels only."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
from math import fsum
from statistics import stdev
import json
p=Path('docs/rsi')
def groups(name):
 out=[]
 for row in json.loads((p/name/'panel.json').read_bytes())['rows']:
  case=Counter()
  for pools in row['reviews']:
   for i in (0,3,6):
    case.update(tuple(q[j]-q[0] for q in pools[i:i+3]) for j in range(1,16))
  assert case.total()==270
  out.append(case)
 return out
def loss(sample,f):
 return sum(n*(max(0,y)+max(0,z)-b*y-c*z) for (x,y,z),n in sample.items() for b,c in [f(x,y)])/(200*sample.total())
from hashlib import sha256
def paired(name):
 out=[]
 for i,row in enumerate(json.loads((p/name/'panel.json').read_bytes())['rows']):
  case=Counter()
  for j,pools in enumerate(row['reviews']):
   for start in (0,3,6):
    order=sorted(range(16), key=lambda r:sha256(f'pair-direct|{name}|{i}|{j}|{start}|{r}'.encode()).digest())
    for a,b in zip(order[::2],order[1::2]):
     case.update([tuple(q[b]-q[a] for q in pools[start:start+3])])
  assert case.total()==144
  out.append(case)
 return out
controls=dict(g0=lambda x,y:(x>0,x>0 and x+y>0),all=lambda x,y:(1,1),none=lambda x,y:(0,0),cont=lambda x,y:(x>0,x>0),review=lambda x,y:(x>0,x>0 and y>0),prev=lambda x,y:(1,y>0),plus=lambda x,y:(1,x+y>0),tie=lambda x,y:(x>=0,x>=0 and x+y>=0))
for source in (groups,paired):
 for name in ['trial-learning','generator-inheritance','index-transfer']:
  samples=source(name)
  print(source.__name__)
  pooled=sum(samples,Counter())
  print(name,pooled.total())
  for key,rule in controls.items():
   deltas=[loss(z,rule)-loss(z,controls['g0']) for z in samples];print(key,*[round(n,6) for n in (loss(pooled,rule),fsum(deltas)/len(samples),stdev(deltas)/len(samples)**.5)])
  for sx in (-1,0,1):
   sub=Counter({k:n for k,n in pooled.items() if (k[0]>0)-(k[0]<0)==sx})
   print(sx,sub.total(),[round(sum(k[j]*n for k,n in sub.items())/sub.total(),3) for j in (1,2)])
  print("expected z when admitted",[(sy, sum(n for (x,y,z),n in pooled.items() if x>0 and (y>0)-(y<0)==sy),sum(z*n for (x,y,z),n in pooled.items() if x>0 and (y>0)-(y<0)==sy)) for sy in (-1,0,1)])
