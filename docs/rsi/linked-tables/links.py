"""Recover one main-text table link per article. Everything textual stays in RAM."""
from collections import Counter
import re
from xml.etree import ElementTree as ET
from math import isqrt
from source import sha, normal

DROP={"xref","ext-link","uri","inline-formula","disp-formula","sup","table-wrap","fig",
      "supplementary-material","inline-supplementary-material","graphic","media","fn","label",
      "back","caption","sub-article","app","ref-list","table-wrap-foot","boxed-text",
      "fig-group","app-group","table-wrap-group","disp-quote","alternatives","fn-group"}
MARK="\x01"  # cannot occur in a well-formed XML 1.0 text node
PREFIX=r"\b(?:table|tab\.?|tbl\.?)\s*(?:no\.?\s*)?"
WHOLE=re.compile(PREFIX+r"([1-9][0-9]?)\.?",re.I)
BARE=re.compile(PREFIX+r"$",re.I)
RESIDUAL=re.compile(r"\b(?:tables?|tabs?|tbls?|figs?|figures?)\b",re.I)
NEXT=re.compile(r"^\s*(?:(?:[-\u2010-\u2015\u2212/,:;&]|\b(?:to|through|and|or)\b)"
                r"\s*(?:(?:and|or)\s+)?)?[\(\[]?\s*(?:[a-z]?\d|[a-z]\b|[ivxlcdm]+\b)",re.I)
PREV=re.compile(r"\d\s*(?:[-\u2010-\u2015\u2212/,&]|\b(?:to|through|and|or)\b)\s*$",re.I)
NUM=re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?!\w|\.\d)")
TERM=re.compile(r"(?<!\w)[a-z]{3,}(?!\w)")
STOP=set("the and for was were that with this are from results table figure tables than which has had all data their between these our both each also not its have value values shown including".split())
LABELS=("caption","number","mixed","words","first","third")


def key(*values):
    return sha("|".join(values).encode("utf-8"))


def visible(node,refs=None,candidates=None):
    if node is None:
        return ""
    chunks=[node.text or ""]
    for child in node:
        if refs is not None and child.tag=="xref" and (
                child.get("ref-type")=="table" or
                set(child.get("rid","").split()).intersection(candidates or {}) or
                RESIDUAL.search(visible(child))):
            refs.append(child)
            chunks.append(MARK)
        elif child.tag in DROP or child.tag=="p":
            chunks.append(" ")
        else:
            chunks.append(visible(child,refs,candidates))
        chunks.append(child.tail or "")
    return "".join(chunks)


def plain(node):
    # Allow paragraph blocks in captions and data cells, without entering figures.
    if node is None:
        return ""
    return " ".join([visible(node)]+[visible(p) for p in node.findall("p")])


def words(s):
    return set(TERM.findall(s.lower()))-STOP


def numbers(s):
    return set(NUM.findall(s))


def cosine(a,b):
    if not a or not b:
        return 0
    return isqrt(len(a&b)**2*10**8//(len(a)*len(b)))


def result_section(sec):
    if sec.get("sec-type","").lower()=="results":
        return True
    s=" ".join(re.findall("[a-z]+",visible(sec.find("title")).lower()))
    return s in {"results","results and discussion","results discussion","results and interpretation"}


def nodes(parent,tag,active=False):
    for child in parent:
        if child.tag==tag and (tag!="p" or active):
            yield child
        if child.tag in DROP:
            continue
        if child.tag=="sec":
            title=visible(child.find("title")).lower()
            skip=(child.get("sec-type","").lower() in
                  {"methods","materials","materials|methods","methods|materials"} or
                  re.match(r"^\s*(?:[0-9.]+\s*)?(?:materials?|methods?|methodology|experimental procedures)\b",title))
            step=not skip and (active or result_section(child))
        else:
            step=active
        yield from nodes(child,tag,step)


def candidate(node):
    table=node.find("table")
    label=WHOLE.fullmatch(visible(node.find("label")).strip())
    caption=plain(node.find("caption"))
    if table is None or not label or not words(caption):
        return None
    cells=" ".join(plain(x) for x in table.findall("tbody/tr/td")+table.findall("tr/td"))
    if not words(cells) and not numbers(cells):
        return None
    head=" ".join(plain(x) for x in table.findall("thead/tr/*") if x.tag in {"th","td"})
    rowlabels=" ".join(plain(x) for x in table.findall("tbody/tr/th")+table.findall("tr/th"))
    return label[1],words(caption+" "+head),numbers(cells),words(" ".join((caption,head,rowlabels,cells)))


def passage(node,candidates):
    refs=[]
    s=visible(node,refs,candidates)
    if len(refs)!=1 or refs[0].get('ref-type')!='table':
        return "references",None
    ref=refs[0]
    ids=ref.get("rid","").split()
    if len(ids)!=1 or ids[0] not in candidates:
        return "unresolved",None
    label=candidates[ids[0]][0]
    left,right=s.split(MARK)
    reftext=visible(ref).strip()
    m=WHOLE.fullmatch(reftext)
    if m and m[1]==label:
        kind="whole"
    elif reftext==label and (m:=BARE.search(left)):
        left=left[:m.start()]
        kind="prefix"
    else:
        return "label",None
    if (PREV.search(left) or NEXT.search(right) or re.match(r"^\w",right)
            or re.search(r"\w$",left)):
        return "ambiguous",None
    s=left+" "+right
    if RESIDUAL.search(s):
        return "residual",None
    w,n=words(s),numbers(s)
    if not n or len(w)<5:
        return "short",None
    return kind,(ids[0],w,n)


def evaluate(article,question,candidates):
    target,w,n=question
    scores={}
    for i,(name,(_,lex,nums,body)) in enumerate(candidates.items()):
        txt=cosine(w,lex)
        exact=len(n&nums)*10000//len(n)
        scores[name]=(txt,exact,txt+exact,cosine(w,body),-i,-abs(i-2))
    output=[]
    for col in range(len(LABELS)):
        top=max(v[col] for v in scores.values())
        tied=[k for k,v in scores.items() if v[col]==top]
        chosen=min(tied,key=lambda k:key("pilot-tie-v1",article,k))
        output.append([int(chosen==target),len(tied),int(target in tied)])
    return output


def authors(meta):
    keys=set()
    partial=False
    names=meta.findall("contrib-group/contrib[@contrib-type='author']")
    for x in names:
        last=normal(x.findtext("name/surname"))
        first=normal(x.findtext("name/given-names"))
        if last and first:
            keys.add(("name",last,first))
        else:
            partial=True
        for id_ in x.findall("contrib-id"):
            if id_.get("contrib-id-type","").lower()=="orcid":
                digits=normal(id_.text)[-16:]
                if re.fullmatch("[0-9]{15}[0-9x]",digits):
                    keys.add(("id",digits))
    return keys,partial


def parse(raw,article):
    counts=Counter()
    if b"<!ENTITY" in raw.upper() or b"\0" in raw:
        return "entity",counts,None
    doc=ET.fromstring(raw)
    if doc.tag!="article" or doc.get("article-type")!="research-article":
        return "type",counts,None
    front=doc.find("front/article-meta")
    if front is None:
        return "metadata",counts,None
    ids={(x.text or "").strip().upper().removeprefix("PMC") for x in front.findall("article-id")
         if x.get("pub-id-type") in ("pmc","pmcid","pmcaid")}
    if ids!={article.removeprefix("PMC")}:
        return "identity",counts,None
    links=[x.get("{http://www.w3.org/1999/xlink}href","").lower()
           for x in front.findall(".//license")+front.findall(".//license//ext-link")]
    if not any(re.fullmatch(r"https?://(?:www\.)?creativecommons\.org/licenses/by/[0-9.]+/?",x) for x in links):
        return "license",counts,None
    names,partial=authors(front)
    if not names:
        return "author",counts,None
    body=doc.find("body")
    if body is None:
        return "body",counts,None
    tables=list(nodes(body,"table-wrap"))
    if not 2<=len(tables)<=20:
        return "table_count",counts,None
    candidates={x.get("id"):candidate(x) for x in tables}
    if (len(candidates)!=len(tables) or not all(candidates) or None in candidates.values()
            or len({x[0] for x in candidates.values()})!=len(tables)):
        return "table_format",counts,None
    keep=[]
    for i,paragraph in enumerate(nodes(body,"p")):
        reason,value=passage(paragraph,candidates)
        counts[reason]+=1
        if value:
            keep.append((key("pilot-question-v1",article,str(i)),reason,value))
    if not keep:
        return "no_query",counts,None
    _,kind,query=min(keep)
    row=dict(n=len(tables),split=int(kind=="prefix"),partial=int(partial),
             scores=evaluate(article,query,candidates))
    return "used",counts,(row,names)
