"""Standard-library check of journal utilities, every decision path and the observed contrasts."""
import base64
from collections import Counter
from functools import lru_cache
import hashlib
import json
import re
import struct
import zlib


def require(condition,why="numerical agreement"):
    if not condition:
        raise ValueError(why)


def h(data):
    return hashlib.sha256(data).hexdigest()


def key(data):
    return h((json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode())


DEN=27720
ONE=12*DEN
TOPICS=("proteomics","classes")
ARMS=("matched","rotated","withheld")
METHODS=("blend","bm25","character","cosine","stem","ridge")
COMMON=("aligned","empty","shift","first","fixed","prior","audit")
NATIVE=(*COMMON,"accept","start","no_return")
LAYOUT=("authority","keep","install","restore","question","before0","before1","before2","action",
        "delayed0","delayed1","delayed2","install_memory","restore_memory")
BASELINE=dict(rank="35b 25d 20g 10i 10k",probe="1t 1u 1v 1x",install="-1 10f 100g 8m",
              restore="-2 10f 100g 8m",update="60m 40y",select="100ee 100jj")
ORDER=[]
for arm in ARMS:
    for j in range(6):
        ORDER.extend((arm,"judge",j,name) for name in COMMON)
    ORDER.extend((arm,"native",5,name) for name in NATIVE)


def series(obj,group,block,size,plan):
    require((group,block,plan)==(obj["group"],obj["block"],obj["plan"]) and len(obj["series"])==6)
    for offset,item in enumerate(obj["series"]):
        require(item["shape"]==[156,size,5,14] and tuple(item["layout"])==LAYOUT)
        require(item["pool"]==7 and item["block"]==block and list(map(tuple,item["order"]))==ORDER)
        require(item["plan"]==key([group,block,offset,plan]))
        n=156*size*5*28
        decoder=zlib.decompressobj()
        raw=decoder.decompress(base64.b64decode(item["payload"],validate=True),n+1)
        require(len(raw)==n and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail)
        require(item["sha256"]==h(raw))
        itr=struct.iter_unpack("<14h",raw)
        yield {k:[[next(itr) for _ in range(5)] for _ in range(size)] for k in ORDER}
        require(next(itr,None) is None)


@lru_cache(maxsize=512)
def compile_terms(rank):
    out=[]
    for term in rank.split():
        m=re.fullmatch(r"(-?[0-9]{1,3})([a-l]{0,2})",term)
        require(m)
        indices=[ord(c)-97 for c in m[2]]
        a,b=indices+[12]*(2-len(indices))
        out.append((int(m[1]),a,b))
    require(0<len(out)<=16)
    return out


def grade(rule,q):
    y,matrix=q
    terms=compile_terms(rule)
    require(type(y) is int and 0<=y<12 and len(matrix)==12)
    values=[]
    for option in matrix:
        r=(*option,10**6)
        values.append(sum(w*r[a]*r[b] for w,a,b in terms))
    return sorted(range(12),key=lambda i:(-values[i],i)).index(y)+1


class Data:
    def __init__(self,held,support):
        self.h=len(support)
        self.j=len(held)
        self.support=support
        self.held=held
        self.at=lru_cache(maxsize=200000)(self.known)
        self.utility=lru_cache(maxsize=512)(self.utilities)

    def known(self,method,j,role,index):
        return grade(method,self.support[j][role][index])

    def utilities(self,method):
        result=[]
        for item in self.held:
            q=item["held"]
            require(len(q) in (1,2,3,4))
            result.append(sum(DEN//grade(method,t) for t in q)*(12//len(q)))
        return result


def family(offers):
    out=[BASELINE]
    for p in offers:
        out.append(out[-1] if p is None else p)
    return out


def order_for(row,offset):
    p=sorted(range(6),key=lambda k:key(["fixed-choice-v1","evaluate",row,k]))
    return [(v+offset)%6 for v in p]


def check_path(records,label,gen,mode,offset,j,offers,methods,data):
    native=label=="native"
    pos=order_for(j,offset)
    history=family(offers)
    stack=[0]
    selected=set()
    result=[]
    flat=0
    for k,x in enumerate(records):
        authority,here,offer,last,q=x[:5]
        if native:
            expected=k+1 if offers[k] is not None and offers[k]!=history[stack[-1]] else -1
            require(authority==here==stack[-1] and offer==expected)
            require(last==(stack[-2] if len(stack)>1 else -1))
        else:
            require(authority==gen and here==pos[k] and offer==pos[k+1])
            require(last==(pos[k-1] if k>0 else -1))
        require(q in range(7) and q not in selected and (mode!="first" or q==k))
        selected.add(q)
        require(k and mode!="empty" or x[12:]==(0,0))
        require(all(-1000<=m<=1000 for m in x[12:]))
        donor=(j+1)%data.h if mode=="shift" else j
        for i,code in enumerate(x[1:4]):
            if code==-1:
                require(x[5+i]==x[9+i]==0)
            else:
                require(x[5+i]==data.at(methods[code],j,"audit",q))
                require(x[9+i]==data.at(methods[code],donor,"delay",k))
        action=x[8]
        require(action in (0,1,2) and x[1+action]>=0)
        if mode=="no_return":
            require(action!=2)
        if mode=="accept":
            require(action==int(offer!=-1))
        flat+=int(len(set(x[5:8])-{0})==1)
        if native:
            if action==1:
                stack.append(offer)
            if action==2:
                stack.pop()
            require(stack[-1]==x[1+action])
        result.append(data.utility(methods[x[1+action]]))
    return result,flat


def block_data(data,doc,group,b,plan,offers,fixed):
    # Every value uses a numerator in units of 5 times 12 times the rank denominator.
    native={}
    labels={}
    installed={}
    for arm in ARMS:
        paths=family(offers[arm])
        native[arm]=tuple(p["rank"] for p in paths)
    for offset,seq in enumerate(series(doc,group,b,data.h,plan)):
        vectors={}
        for arm in ARMS:
            for g in range(6):
                for name,method in (("draft",native[arm][g]),*zip(METHODS[1:],fixed[1:],strict=True)):
                    vectors[arm,name,g]=[5*x for x in data.utility(method)]*data.h
        for (arm,label,g,mode),rows in seq.items():
            task=label if mode=="aligned" else label+"_"+mode
            if label=="native":
                if offset:
                    require(rows==labels[arm,mode])
                else:
                    labels[arm,mode]=rows
                methods=native[arm]
                vectors[arm,task,0]=vectors[arm,"draft",0]
                for step in range(1,6):
                    vectors[arm,task,step]=[]
            else:
                methods=fixed
                vectors[arm,task,g]=[]
                if mode in ("aligned","first"):
                    tie="flat" if mode=="aligned" else "flat_first"
                    vectors[arm,tie,g]=[]
            for j,trace in enumerate(rows):
                vals,count=check_path(trace,label,g,mode,offset,j,offers[arm],methods,data)
                if label=="native":
                    for step,row in enumerate(vals,1):
                        vectors[arm,task,step].extend(5*x for x in row)
                        if not offset and mode=="aligned":
                            event=trace[step-1]
                            utility=[None if i<0 else sum(data.utility(methods[i])) for i in event[1:4]]
                            installed[arm,j,step]=(event,utility,offers[arm][step-1] is None)
                else:
                    vectors[arm,task,g].extend(map(sum,zip(*vals,strict=True)))
                    if mode in ("aligned","first"):
                        vectors[arm,tie,g].extend([count*ONE]*data.j)
        require(len(vectors)==3*6*(1+len(COMMON)+len(NATIVE)+2+5))
        require(all(len(r)==data.h*data.j for r in vectors.values()))
        yield vectors,installed
