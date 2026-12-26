"""Planning sensitivity using topic linkage before the eligibility filter."""
from collections import Counter,defaultdict
import json
from itertools import combinations
from statistics import NormalDist
from audit import inputs,universe
from aliases import load,filter_titles,check

def partition(raw,threshold):
    adjacency={k:set() for k in raw}
    for a,b in combinations(raw,2):
        shared=len(raw[a]&raw[b])
        if 100*shared>=threshold*min(len(raw[a]),len(raw[b])):
            adjacency[a].add(b)
            adjacency[b].add(a)
    components=[]
    todo=set(raw)
    while todo:
        seen=set()
        stack=[min(todo)]
        while stack:
            topic=stack.pop()
            if topic not in seen:
                stack.extend(adjacency[topic]-seen)
                seen.add(topic)
        todo-=seen
        components.append(seen)
    return components

def scenario(components,live,k):
    selected={topic for topic in live if len(live[topic])>=k}
    size=Counter(len(group&selected) for group in components)
    size.pop(0,None)
    count=sum(m*n for m,n in size.items())
    check(count==len(selected) and count>0)
    result={}
    for rho in (0,0.5,1):
        variance=sum(n*m*(1+(m-1)*rho) for m,n in size.items())
        eff=count*count/variance
        change=(NormalDist().inv_cdf(.975)+NormalDist().inv_cdf(.8))/(eff**.5)
        result[str(rho)]={"effective_topics":eff,"standardized_difference":change}
    return dict(eligible=count,represented=sum(size.values()),sizes=size,assumptions=result)

def main():
    rows=inputs()
    hashes,_=load()
    ids,names=universe()
    good,_=filter_titles(rows,ids,names,hashes)
    raw=defaultdict(set)
    for year,pairs in rows.items():
        for t,p in pairs:
            raw[year,t].add(p)
    result={}
    for threshold in (10,20,50):
        cc=partition(raw,threshold)
        result[threshold]={k:scenario(cc,good,k) for k in (180,300)}
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
