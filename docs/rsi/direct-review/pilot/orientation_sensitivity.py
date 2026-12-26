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
def paired(name,salt):
 out=[]
 for i,row in enumerate(json.loads((p/name/'panel.json').read_bytes())['rows']):
  case=Counter()
  for j,pools in enumerate(row['reviews']):
   for start in (0,3,6):
    order=sorted(range(16), key=lambda r:sha256(f'pair-direct-{salt}|{name}|{i}|{j}|{start}|{r}'.encode()).digest())
    for a,b in zip(order[::2],order[1::2]):
     case.update([tuple(q[b]-q[a] for q in pools[start:start+3])])
  assert case.total()==144
  out.append(case)
 return out
controls=dict(g0=lambda x,y:(x>0,x>0 and x+y>0),all=lambda x,y:(1,1),none=lambda x,y:(0,0),cont=lambda x,y:(x>0,x>0),review=lambda x,y:(x>0,x>0 and y>0),prev=lambda x,y:(1,y>0),plus=lambda x,y:(1,x+y>0),tie=lambda x,y:(x>=0,x>=0 and x+y>=0))
from statistics import mean
for name in ('trial-learning','generator-inheritance','index-transfer'):
 print(name)
 rows=[]
 for salt in range(16):
  train=paired(name,salt)
  sample=sum(train,Counter())
  values={k:loss(sample,f) for k,f in controls.items()}
  bounds=Counter()
  for (x,y,z),n in sample.items():
   if x<=0:
    bounds['missed_one']+=max(0,y)*n
    bounds['missed_two']+=max(0,z)*n
   else:
    bounds['trial']+=max(0,-y)*n
    bounds['missed_withdrawal']+=max(0,z)*(x+y<=0)*n
    bounds['harmful_continuation']+=max(0,-z)*(x+y>0)*n
  assert abs(values['g0']-bounds.total()/(200*sample.total()))<1e-12
  values.update({k:v/(200*sample.total()) for k,v in bounds.items()})
  rows.append(values)
 for k in rows[0]:
  series=[v[k] for v in rows]
  print(k,mean(series),min(series),max(series))
