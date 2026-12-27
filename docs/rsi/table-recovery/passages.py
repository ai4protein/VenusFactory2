"""Anonymous table-retrieval scores from a single open research article."""
from collections import Counter
from hashlib import sha256
from math import isqrt
import re
from xml.etree import ElementTree as ET

DROP={"xref","ext-link","uri","inline-formula","disp-formula","sup","table-wrap","fig",
      "supplementary-material","inline-supplementary-material","graphic","media","fn","label"}
NUM=re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?!\w|\.\d)")
TERM=re.compile(r"(?<!\w)[a-z]{3,}(?!\w)")
STOP=set("the and for was were that with this are from results table figure tables than which has had all data their between these our both each also not its have value values shown including".split())
RESIDUAL=re.compile(r"\b(?:tab(?:le|les)?|tbl|fig(?:ure|ures)?)\b",re.I)
LABELS=("caption","number","mixed","words","first")


def sha(raw):
    return sha256(raw).hexdigest()


def key(*values):
    return sha("|".join(values).encode("utf-8"))


def scrub(node):
    if node is None or node.tag in DROP:
        return ""
    chunks=[node.text or ""]
    for child in node:
        chunks.extend((scrub(child),child.tail or ""))
    return " ".join(chunks).lower()


def words(string):
    return set(TERM.findall(string.lower()))-STOP


def numbers(string):
    return set(NUM.findall(string))


def cosine(a,b):
    if not a or not b:
        return 0
    return isqrt(len(a&b)**2*10**8//(len(a)*len(b)))


def result_section(sec):
    if sec.get("sec-type","").lower()=="results":
        return True
    s=" ".join(re.findall("[a-z]+",scrub(sec.find("title"))))
    return s in {"results","results and discussion","results discussion","results and interpretation"}


def nodes(parent,tag,active=False):
    for child in parent:
        if child.tag==tag and (tag!="p" or active):
            yield child
        if child.tag in DROP or child.tag in {"sub-article","app","back","ref-list"}:
            continue
        if child.tag=="sec":
            step=result_section(child) or (active and child.get("sec-type","") not in
                {"methods","materials","materials|methods","methods|materials"})
        else:
            step=active
        yield from nodes(child,tag,step)


def candidate(node):
    body=node.find("table")
    caption=scrub(node.find("caption"))
    if body is None or not words(caption) or not body.findall(".//td"):
        return None
    cells=scrub(body)
    if not words(cells) and not numbers(cells):
        return None
    head=scrub(body.find("thead"))
    return words(caption+" "+head),numbers(cells),words(caption+" "+cells)


def passage(node,candidates):
    refs=[x for x in node.iter("xref") if x.get("ref-type")=="table"]
    if len(refs)!=1:
        return "references",None
    ids=refs[0].get("rid","").split()
    if len(ids)!=1 or ids[0] not in candidates:
        return "unresolved",None
    s=scrub(node)
    if RESIDUAL.search(s):
        return "residual",None
    w,n=words(s),numbers(s)
    if not n or len(w)<5:
        return "short",None
    return "ok",(ids[0],w,n)


def evaluate(article,question,candidates):
    target,w,n=question
    # Each candidate receives one stable tie key, independent of the correct label.
    scores=[]
    for i,(name,(lex,nums,body)) in enumerate(candidates.items()):
        txt=cosine(w,lex)
        exact=len(n&nums)*10000//len(n)
        scores.append((name,key("candidate-tie-v1",article,name),
                       (txt,exact,txt+exact,cosine(w,body),-i)))
    wins=[]
    for col in range(len(LABELS)):
        best=max(row[2][col] for row in scores)
        tied=[row for row in scores if row[2][col]==best]
        first=min(tied,key=lambda row:row[1])[0]
        wins.append([int(first==target),len(tied)])
    return wins


def parse(raw,article):
    counts=Counter()
    if b"<!ENTITY" in raw.upper():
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
    body=doc.find("body")
    if body is None:
        return "body",counts,None
    tables=list(nodes(body,"table-wrap"))
    if not 3<=len(tables)<=20:
        return "table_count",counts,None
    candidates={x.get("id"):candidate(x) for x in tables}
    if len(candidates)!=len(tables) or not all(candidates) or None in candidates.values():
        return "table_format",counts,None
    keep={}
    for paragraph in nodes(body,"p"):
        reason,value=passage(paragraph,candidates)
        counts[reason]+=1
        if value:
            keep.setdefault(value[0],value)
    counts["distinct"]=len(keep)
    if len(keep)<3:
        return "too_few_targets",counts,None
    order=sorted(keep,key=lambda k:key("target-order-v1",article,k))
    return "used",counts,dict(n=len(candidates),windows=[evaluate(article,keep[k],candidates) for k in order[:3]])
