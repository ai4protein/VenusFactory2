"""Identity and calendar capacity, no rank features or task outcomes."""
import sys
from collections import Counter
from pathlib import Path

if __name__ == '__main__':
    app = (Path.cwd() / '../journal-evaluation').resolve()
    assert app.is_dir()
    sys.path.insert(0, str(app))
    import eval_strata as check
    from transport import digest, need, pack

    check.identity_only()
    a=check.a
    facts=a.public()
    members,indicators,flow=a.eligible.process()
    book,stats=a.role.assign(members)
    need(pack(flow)==pack(facts['flow']))
    need(pack(stats)==pack(facts['allocation']))
    need(pack(facts['coverage'])==pack(a.coverage(book,indicators)))
    need(pack(facts['selected'])==pack(a.role.audit(book,stats,indicators)))
    old={v.slot:v for _,p in book.values() for side in p for v in side}
    used={x for v in old.values() for x in v.authors}
    need(len(old)==661*24 and len(used)==stats['signatures'])
    need(len(used)==sum(len(v.authors) for v in old.values()))
    need(a.role.SIZE==12)
    previous=set(book)|{g for g in indicators if set(indicators[g])&{'first_role','second_role','old_role'}}
    count=Counter()
    remaining={}
    for (phase,g),rows in members.items():
        if phase!=1: continue
        for v in rows:
            need(2001<=v.year<=2006)
            if v.slot in old: count['assigned']+=1
            elif not used.isdisjoint(v.authors):count['linked_author']+=1
            else:
                count['remaining']+=1
                remaining.setdefault(g,[]).append(v)
    result=[]
    for rule in ('unseen','all'):
        groups={g for g,vs in remaining.items() if len(vs)>=24 and (rule=='all' or g not in previous)}
        new=set()
        report=Counter()
        for g in a.role.order(groups,'external-journal-audit'):
            chosen,_=a.role.attempt(remaining[g],new)
            if not chosen:continue
            chosen,authors=chosen
            need(new.isdisjoint(authors) and used.isdisjoint(authors))
            new.update(authors)
            pair=a.role.panels(chosen)
            report['groups']+=1
            report['never_in_a_panel']+=int(g not in previous)
            report['absent_last_allocation']+=int(g not in book)
            report['separated_year']+=int(max(r.year for r in pair[0])<min(r.year for r in pair[1]))
        result.append(dict(scope=rule,candidates=len(groups),selected=report,signatures=len(new)))
    print(pack(dict(source=digest(a.ROSTER.read_bytes()),excluded_signatures=len(used),eligible_late=count,capacity=result)).decode('ascii'))
