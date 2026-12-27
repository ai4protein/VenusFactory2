"""Closed numerical rule revision. This module has no access to a model."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re

PLAN="342ebc91d6a8418f6f1e93a1f6674c63e6f4c5107acea854dd0f433f8cc9b5e7"
SOURCE="54010941767b8d18dcd2528875225f84378182bfface622b9a0960f6ba7cd338"
VOCAB="oupcletbrsd"
TERM=re.compile(r"[+-][0-9]{2}["+VOCAB+"]{3}")
ZERO="+00ooo"
ACT=("reject","install","retain","rollback")
BUCKET=("up","down","tied_worse","tied_same","tied_better")


def need(test):
    if not test:
        raise ValueError("Integrity or type check")


def digest(raw):
    return sha256(raw).hexdigest()


def wire(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def source():
    here=Path(__file__).resolve().parent
    local=here/"windows.json"
    source=local if local.exists() else here.parent/"panels-54010941767b.json"
    data=source.read_bytes()
    need(digest(data)==SOURCE)
    return data


def parse(rule):
    need(type(rule) is str and 6<=len(rule)<=83)
    parts=rule.split(" ")
    need(1<=len(parts)<=12 and all(TERM.fullmatch(t) for t in parts))
    return " ".join(parts+[ZERO]*(12-len(parts)))


def sign(x):
    return int(x>0)-int(x<0)


def points(x):
    return x[0]+x[1]


def features(visible,now,origin):
    need(1<=len(visible)<=3 and now in (0,1) and origin in (0,1))
    gains=[]
    losses=[]
    for w in visible:
        alt,cur=w[1-now],w[now]
        gains.append(points(alt)-points(cur))
        losses.append(round((cur[3]-alt[3])*1e12))
    u,p=gains[-1],sign(losses[-1])
    return dict(o=1,u=u,p=p,c=sum(gains),l=sign(sum(losses)),
                e=int(abs(losses[-1])>=2*10**11)*p,
                t=int(u==0),b=int(u*p<0),r=int(now!=origin),s=len(visible),
                d=alt[2]-cur[2])


def choose(rule,f):
    value=0
    for token in rule.split(" "):
        v=int(token[:3])
        for feature in token[3:]:
            v*=f[feature]
        value+=v
    return int(value>0)


def events(row,rule,origin,forced=False):
    need(len(row)==4)
    current=1-origin if forced else origin
    for t in ((2,) if forced else (1,2,3)):
        f=features(row[:t],current,origin)
        change=choose(rule,f)
        bucket=("up" if f["u"]>0 else "down" if f["u"]<0 else BUCKET[3+f["p"]])
        action=ACT[2*f["r"]+change]
        current^=change
        yield t,current,action,bucket


def evaluate(block,rule,*,rotated=False,forced=False):
    need(len(block)>=2 and parse(rule)==rule)
    mat=Counter()
    cases=[]
    for k,row in enumerate(block):
        future=block[(k+len(block)//2)%len(block)] if rotated else row
        for origin in (0,1):
            for t,z,action,bucket in events(row,rule,origin,forced):
                q=points(future[t][z])
                diff=q-points(future[t][1-z])
                mat[action,bucket,sign(diff)]+=1
                mat[action,bucket,"net"]+=diff
                cases.append((k,origin,t,z,action,bucket,q,diff))
    return mat,cases


def feedback(block,rule,rotated):
    mat,cases=evaluate(block,rule,rotated=rotated)
    need(len(cases)==len(block)*6)
    lines=[]
    for a in ACT:
        for b in BUCKET:
            vals=" ".join(f"{mat[a,b,k]:03d}" for k in (1,-1,0))
            lines.append(f"{a:8} {b:11} {vals} {mat[a,b,'net']:+04d}")
    return "\n".join(lines)
