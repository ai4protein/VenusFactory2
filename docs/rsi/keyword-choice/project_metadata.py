"""Extract numeric features and isolate the keyword decisions in one local pass."""
from collections import Counter
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import unicodedata

import frame_counts as counts
from frame_counts import need,digest

HERE=Path(__file__).resolve().parent
PLAN="4c1a1948f5f5913cf7c09ec02e72a362ce8b33187fa1ddc75eee129987b3272d"
TOPICS={name:frozenset((name,plural)) for name,plural in counts.TERMS}
SEED={"protein","proteins"}
OTHER=SEED.union(*TOPICS.values())
STOP=set(next(s for s in (HERE/"ASSIGNMENT.md").read_text().splitlines() if s.startswith("    protein ")).split())


def normalize(s):
    return " ".join(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",s).casefold()))


def text(node):
    return "".join(node.itertext()) if node is not None else ""


def fingerprint(s):
    return digest(s.encode()) if s else None


def identity(node):
    """Return only fingerprints. Never use names in candidate or response fields."""
    if node is None or not len(node) or node.get("CompleteYN","Y")!="Y":
        return []
    keys=set()
    for a in node:
        if a.tag!="Author" or a.find("CollectiveName") is not None or a.get("ValidYN","Y")!="Y":
            return []
        last=normalize(a.findtext("LastName") or "")
        given=normalize(a.findtext("ForeName") or "")
        initials=normalize(a.findtext("Initials") or "").replace(" ","")
        if not last or not initials:
            return []
        first=normalize(re.split(r"[,;\n]",text(a.find("AffiliationInfo/Affiliation")),maxsplit=1)[0])
        if first:keys.add(fingerprint("initials|"+last+"|"+initials+"|"+first))
        if given and given.replace(" ","")!=initials and max(map(len,given.split()))>1:
            token="name|"+last+"|"+given
        else:
            if not first:return []
            token="initials|"+last+"|"+initials+"|"+first
        keys.add(fingerprint(token))
        for tag in a.findall("Identifier"):
            if (tag.get("Source") or "").lower()=="orcid":
                code=re.sub(r"^https?://(?:www\.)?orcid\.org/","",(tag.text or "").strip().lower())
                if re.fullmatch(r"[0-9]{15}[x0-9]",code.replace("-","")):
                    keys.add(fingerprint("orcid|"+code.replace("-","")))
                else:
                    return []
    return sorted(keys)


def candidate_words(title):
    return list(dict.fromkeys(w for w in title if len(w)>=3 and w.isalpha() and w not in STOP))


def project_words(title,abstract):
    words=candidate_words(title)
    t=Counter(title)
    a=Counter(abstract)
    first={w:i for i,w in reversed(list(enumerate(abstract)))}
    numeric=[[title.index(w),t[w],len(w),a[w],first.get(w,-1)] for w in words]
    return words,numeric


def keywords(node):
    found=node.findall("KeywordList[@Owner='NOTNLM']")
    if len(found)!=1 or not len(found[0]) or found[0].get("CompleteYN","Y")!="Y":
        return None
    values=set()
    for phrase in found[0]:
        item=normalize(text(phrase))
        if phrase.tag!="Keyword" or not item:return None
        values.update(item.split())
    return values


def role(title,topic):
    words=set(title)
    hit=[name for name,v in TOPICS.items() if words&v]
    return not bool(words&SEED) and hit==[topic]


def source_dois(article):
    values=set()
    parent="PubmedBookData" if article.tag=="PubmedBookArticle" else "PubmedData"
    for tag in [*article.findall(parent+"/ArticleIdList/ArticleId[@IdType='doi']"),
                *article.findall("MedlineCitation/Article/ELocationID[@EIdType='doi']")]:
        s=re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)","",(tag.text or "").strip().casefold())
        if s:values.add(fingerprint(s))
    return sorted(values)


def exposed(body):
    stem=r"\b(?:(?:author\s+)?key\s*words?|index\s+terms?)"
    nodes=[body.find("ArticleTitle"),*body.findall("Abstract/AbstractText")]
    labels=[unicodedata.normalize("NFKC",n.get("Label","")) for n in nodes if n is not None]
    combined=unicodedata.normalize("NFKC"," ".join(text(n) for n in nodes))
    return bool(re.search(stem+r"\s*:",combined,re.I) or
                any(re.search(stem+r"\b",v,re.I) for v in labels))


def english(body):
    codes=[normalize(text(x)) for x in body.findall("Language")]
    if codes!=["eng"] or len(body.findall("Abstract"))!=1:
        return False
    for node in [*body.findall("Abstract"),*body.findall("Abstract/AbstractText")]:
        for field in ("Language","lang","{http://www.w3.org/XML/1998/namespace}lang"):
            tag=node.get(field,"eng").casefold().split("-")[0]
            if tag not in ("en","eng"):return False
    return True


def project(article,topic):
    need(topic in TOPICS,"domain")
    book=article.tag=="PubmedBookArticle"
    need(article.tag=="PubmedArticle" or book,"unrecognized record")
    citation=article.find("BookDocument" if book else "MedlineCitation")
    body=citation if book else citation.find("Article")
    pmid=citation.findtext("PMID")
    need(pmid and re.fullmatch("[1-9][0-9]{0,9}",pmid),"publication number")
    n=normalize(text(body.find("ArticleTitle")))
    a=normalize(" ".join(text(x) for x in body.findall("Abstract/AbstractText")))
    title,abstract=n.split(),a.split()
    words,features=project_words(title,abstract)
    selected=keywords(citation)
    # Only this private array depends on membership, in a paper-specific order.
    outcomes=None if selected is None else [int(v in selected) for v in words]
    journals=citation.findall("MedlineJournalInfo/NlmUniqueID")
    journal=normalize(text(journals[0])) if len(journals)==1 else ""
    pubs={normalize(text(p)) for p in body.findall("PublicationTypeList/PublicationType")}
    authors=identity(body.find("AuthorList"))
    linked=sorted({(v.text or "").strip() for v in citation.findall("CommentsCorrectionsList/CommentsCorrections/PMID")
                   if re.fullmatch("[1-9][0-9]{0,9}",(v.text or "").strip())},key=int)
    version=(any(k in x.attrib for k in ("VersionID","VersionDate","Version","version") for x in (citation,body))
             or citation.find("PMID").get("Version","1")!="1"
             or bool(citation.findall("CommentsCorrectionsList/CommentsCorrections")))
    pubmed_ids={text(x).strip() for x in article.findall("PubmedData/ArticleIdList/ArticleId[@IdType='pubmed']")}
    record=dict(number=pmid,journal=fingerprint(journal),authors=authors,links=linked,dois=source_dois(article),
                version=version or bool(pubmed_ids-{pmid}),title=fingerprint(n),abstract=fingerprint(a),
                article=not book and "journal article" in pubs and english(body),
                exposed=exposed(body),topic_ok=role(title,topic),documented=selected is not None,nt=len(title),na=len(abstract),x=features)
    return record,outcomes


def decode(xml,topic,requested):
    root=ET.fromstring(xml)
    need(root.tag=="PubmedArticleSet" and len(root)==len(requested),"source response")
    pairs={}
    for a in root:
        item,target=project(a,topic)
        k=item["number"]
        need(k not in pairs,"unexpected repetition")
        pairs[k]=(item,target)
    need(set(requested)==set(pairs),"identifier coverage")
    return [pairs[k][0] for k in requested],[pairs[k][1] for k in requested]
