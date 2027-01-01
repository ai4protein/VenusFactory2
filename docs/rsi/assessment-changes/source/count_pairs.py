"""Count versioned metadata, separating first-version topic screening from pair checks."""
from collections import defaultdict,Counter
from hashlib import sha256
import subprocess
from pathlib import Path
import json
import os
import sys
import argparse

import file_index as idx
import safe_jats as x
import paired_fields as a
import second_fields as b


def digest(raw):
    return sha256(raw).hexdigest()


def signature(items):
    return digest("".join(doc.blob+"\n" for doc in items).encode("ascii"))


def classify(doc,raw):
    left,right=a.read(raw,doc),b.read(raw,doc)
    if left != right:
        diff=[name for name in vars(left) if getattr(left,name)!=getattr(right,name)]
        print("Fields disagree:",", ".join(diff))
        raise ValueError("Two projections disagreed")
    return left,right


def records(src,items):
    r1,r2={},{}
    problems=Counter()
    for d in items:
        assert d.ms not in r1
        raw=x.bytes_for(src,d)
        if raw is None:
            problems["absent"]+=1
            continue
        try:
            row,other=classify(d,raw)
        except (ValueError,SyntaxError,x.expat.ExpatError) as exc:
            problems[type(exc).__name__]+=1
            continue
        r1[d.ms],r2[d.ms]=row,other
    if problems:
        print("Incomplete source data or invalid structure",dict(problems))
        raise ValueError("Complete agreement and input required")
    assert len(r1)==len(r2)==len(items)
    return r1,r2


def begin(src,tree):
    first=idx.select(tree,"first")
    assert len(first)==3886
    f,g=records(src,first)
    main={k for k,item in f.items() if item.title_topic}
    wide={k for k,item in f.items() if item.broad}
    assert main<=wide
    assert main=={k for k,r in g.items() if r.title_topic}
    assert wide=={k for k,r in g.items() if r.title_topic or r.abstract_topic}
    second=[d for d in idx.select(tree,"second") if d.ms in wide]
    assert len(second)==len(wide) and all(d.version==2 for d in second)
    report=dict(first_objects=signature(first),second_objects=signature(second),
                structural=a.by_version(list(f.values())),title=len(main),wide=len(wide),
                reserved=12,paired_population=len(first))
    assert report["structural"]["title"]==len(main) and report["structural"]["broad"]==len(wide)
    return f,g,main,wide,second,report


def merged(mapping):
    """Disjoint-set implementation for title sharing across articles and versions."""
    parents={ms:ms for ms in mapping}
    seen={}
    def root(v):
        while v!=parents[v]:
            parents[v]=parents[parents[v]]
            v=parents[v]
        return v
    for ms,tags in mapping.items():
        for key in tags:
            article=seen.setdefault(key,ms)
            first,last=sorted((root(article),root(ms)))
            parents[last]=first
    groups=defaultdict(list)
    for ms in sorted(mapping):
        groups[root(ms)].append(ms)
    parts=sorted(tuple(members) for members in groups.values())
    assert parts==b.populations(mapping)
    assert sum(map(len,parts))==len(mapping)
    return parts


def independent_counts(first,second,index,blocked=None):
    """No personal data. A whole connected group is dropped on any contact."""
    keys={k:first[k].indexed_title|second[k].indexed_title for k in index}
    assert all(keys.values())
    blocks=merged(keys)
    n=len(blocks)
    remaining=[v for v in blocks if set(v).isdisjoint(blocked or set())]
    return dict(papers=len(index),units=n,largest=max(map(len,blocks),default=0),
                repeated=sum(len(t)>1 for t in blocks),
                different_titles=sum(first[i].indexed_title!=second[i].indexed_title for i in index),
                remaining_papers=sum(map(len,remaining)),remaining_units=len(remaining))


def finish(src,tree):
    first,alt,main,wide,second,opening=begin(src,tree)
    later,verify=records(src,second)
    selections={}
    result={"opening":opening}
    for key,group in (("title",main),("broad",wide)):
        report,selected=a.paired(first,later,group)
        b.certify(alt,verify,group,report,selected)
        report["grouping"]=independent_counts(first,later,selected)
        selections[key]=selected
        result[key]=report
    assert selections["title"]<=selections["broad"]
    return result,selections,first,later


def offline(proc):
    assert proc.returncode==0 and not proc.stderr
    return proc.stdout


def main():
    if not __debug__:
        raise SystemExit("Use Python without -O or -OO.")
    opt=argparse.ArgumentParser(description=__doc__)
    opt.add_argument("repository",type=Path,help="Local Git repository with pinned trees and selected eLife XML objects")
    opt.add_argument("--first-only",action="store_true")
    opt.add_argument("--compare",type=Path,help="Local JSON summary to verify")
    args=opt.parse_args()
    location=args.repository.resolve(strict=True)
    assert location.is_dir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","GH_","GITHUB_"))}
    env.update(GIT_TERMINAL_PROMPT="0",GIT_NO_LAZY_FETCH="1",GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_NOSYSTEM="1",GIT_OPTIONAL_LOCKS="0",GIT_ALLOW_PROTOCOL="file")
    base=["git","--no-lazy-fetch","-C",str(location)]
    tree=offline(subprocess.run(base+["ls-tree","-r",idx.HEAD,"--","articles","preprints"],
                                env=env,capture_output=True,stdin=subprocess.DEVNULL,timeout=120))
    with subprocess.Popen(base+["cat-file","--batch"],env=env,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as git:
        try:
            results=begin(git,tree)[-1] if args.first_only else finish(git,tree)[0]
        finally:
            git.stdin.close()
            if sys.exc_info()[0]:
                git.terminate()
            rc=git.wait(timeout=90)
        assert rc==0 and not git.stdout.read(1) and not git.stderr.read(1)
    if args.compare is not None:
        assert results==json.loads(args.compare.read_bytes())
        print("All public aggregates match both projections.")
    else:
        print(json.dumps(results,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
