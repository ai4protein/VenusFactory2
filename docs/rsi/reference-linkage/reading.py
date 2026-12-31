"""Structural review checks. No similarity computation, training or execution."""
from collections import Counter
import re
import sys

import admission
from catalogue import need, sha

frame = admission.frame
old = frame.old
before=sys.path[:]
try:
    sys.path.insert(0,str(frame.OLD))
    import markup as m
finally:
    sys.path[:]=before
from markup import Exclude, doi, local, normal, key, require, serials, text  # noqa: E402

PUBLIC = "https://creativecommons.org/licenses/by/4.0/"
LINK = re.compile(r"https?://(?:www\.)?creativecommons\.org/licenses/by/4\.0/?")
MENTION = re.compile(r"\bproteins?\b",re.I)
REASONS = frozenset(("xml_format","xml_parse","xml_complexity","article","front","license",
                     "version","pmc","med","doi","year","serial","type","authors","body",
                     "citing_title","history_term","bibliography","short_list","long_list"))


def license_link(article):
    m.permissions(article)
    links=set()
    for node in article.findall("permissions/license"):
        for child in node.iter():
            for attr,url in child.attrib.items():
                if local(attr)=="href" and "creativecommons.org/licenses/" in url.casefold():
                    links.add(url.strip().lower())
            if local(child.tag)=="license_ref":
                links.add(text(child).lower())
    require(links and all(LINK.fullmatch(v) for v in links),"version")
    return PUBLIC


def names(article):
    authors=set()
    for member in article.findall('.//contrib[@contrib-type="author"]'):
        for node in member.findall('contrib-id[@contrib-id-type="orcid"]'):
            value=re.sub(r"^https?://orcid\.org/","",text(node).lower())
            if re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[0-9x]",value):
                authors.add(key("orcid/"+value))
        for spec in member.findall(".//name"):
            family=normal(text(spec.find("surname")))
            given=normal(text(spec.find("given-names")))
            if family and len(given.split(" ",1)[0])>=3:
                authors.add(key("name/"+family+"/"+given))
    require(authors,"authors")
    return sorted(authors)


def tags(title,dois,numbers,pmcs=()):
    """Both legacy and current representations for linked and unlinked works."""
    keys=set()
    if name:=normal(title):
        keys.update(("t"+key(name),"r"+key("title/"+name)))
    if asc:=" ".join(re.findall("[a-z0-9]+",title.lower())):
        keys.add("a"+key(asc))
    for v in dois:
        if clean:=doi(v):
            keys.update(("d"+key(clean),"r"+key("doi/"+clean)))
    for n in numbers:
        if n.isdigit():
            keys.add("r"+key("med/"+n))
            if n.isascii() and n.strip("0"):
                keys.add("r"+key("med/"+n.lstrip("0")))
    for v in pmcs:
        if re.fullmatch(r"(?:PMC)?[1-9][0-9]*",v.upper()):
            keys.add("p"+key("pmc"+v.upper().removeprefix("PMC")))
    return keys


def record_tags(r):
    values={"r"+key("med/"+r["i"])}
    if r["c"]:
        values.add("p"+key(r["c"].lower()))
    for prefix,k in (("t","t"),("a","ascii"),("d","d")):
        if r[k]:
            values.add(prefix+r[k])
    return values


def front(root,row):
    article=root.find("front/article-meta")
    journal=root.find("front/journal-meta")
    require(article is not None and journal is not None,"front")
    link=license_link(article)

    def ids(*types):
        return {text(n) for n in article.findall("article-id") if n.get("pub-id-type") in types and text(n)}

    archive={x.upper().removeprefix("PMC") for x in ids("pmc","pmcid","pmcaid")}
    require(row["c"].startswith("PMC") and archive=={row["c"][3:]},"pmc")
    require(ids("pmid")=={row["i"]},"med")
    require({key(doi(v)) for v in ids("doi")}=={row["d"]},"doi")
    require({text(n) for n in article.findall("pub-date/year")}=={"2026"},"year")
    serial={v for n in journal.findall("issn") for v in serials(text(n))}
    require(not serial.isdisjoint(row["serials"]),"serial")
    require(root.get("article-type")=="review-article","type")
    authors=names(article)
    body=root.find("body")
    require(body is not None,"body")
    title=text(article.find("title-group/article-title"))
    citing=m.terms(title)
    require(len(citing)>=2,"citing_title")
    fields=[title,*(" ".join(n.itertext()) for n in article.findall(".//abstract")),
            *(" ".join(n.itertext()) for n in article.findall(".//trans-abstract"))]
    require(all(not MENTION.search(v) for v in fields),"history_term")
    identity=tags(title,ids("doi"),ids("pmid"),archive)|record_tags(row)
    return body,dict(license=link,authors=authors,serials=sorted(serial),keys=sorted(identity)),citing


def identities(root,refs):
    values={}
    for node in root.findall("back/ref-list//ref"):
        rid=node.get("id")
        if rid not in refs:
            continue
        numbers=[]
        dois=[]
        pmcs=[]
        for tag in node.iter("pub-id"):
            code=tag.get("pub-id-type")
            if code=="doi":
                dois.append(text(tag))
            if code=="pmid":
                numbers.append(text(tag))
            if code in ("pmc","pmcid"):
                pmcs.append(text(tag))
        title=text(node.find(".//article-title"))
        labels=tags(title,dois,numbers,pmcs)
        need(labels.issuperset("r"+alias for alias in refs[rid].aliases))
        need(rid not in values)
        values[rid]=dict(keys=sorted(labels),numbers=sorted(set(numbers)))
    need(values.keys()==refs.keys())
    return values


def read_article(raw,row):
    root=m.document(raw)
    body,meta,citing=front(root,row)
    references,surnames=m.references(root)
    info=identities(root,references)
    aliases=Counter(k for item in info.values() for k in item["keys"])
    all_keys=sorted(aliases)
    good={rid for rid,item in info.items()
          if all(aliases[k]==1 and k not in meta["keys"] for k in item["keys"])}
    order=[rid for rid in references if rid in good]
    require(len(order)>=12,"short_list")
    entries=[dict(words=list(references[rid].words),**info[rid]) for rid in order]
    positions={rid:i for i,rid in enumerate(order)}
    anchors=[]
    seen=set()
    for j,para in enumerate(m.paragraphs(body)):
        for left,right,rid in m.pieces(para,surnames):
            if rid in positions and rid not in seen:
                anchors.append(dict(paragraph=j,pre=list(left),post=list(right),target=positions[rid]))
                seen.add(rid)
                break
    need(len(anchors)==len(seen)==len({a["paragraph"] for a in anchors}))
    return dict(meta=meta,citing=list(citing),references=entries,anchors=anchors,
                reference_keys=all_keys,response=sha(raw))


def structure(raw,row):
    """Pilot projection. No words, reference labels or paragraph positions leave."""
    try:
        article=read_article(raw,row)
    except Exclude as exc:
        need(str(exc) in REASONS)
        return dict(state=str(exc))
    return dict(state="parsed",meta=article["meta"],reference_keys=article["reference_keys"],
                titles=len(article["references"]),contexts=len(article["anchors"]))
