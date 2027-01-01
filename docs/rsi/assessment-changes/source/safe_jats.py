"""Bounded structural reader for publisher XML. Does not load external entities."""
from collections import Counter
from hashlib import sha1
import re
from xml.parsers import expat


LIMIT = 16 * 1024**2


def bytes_for(proc,doc):
    blob=doc.blob.encode("ascii")
    assert re.fullmatch(rb"[0-9a-f]{40}",blob)
    proc.stdin.write(blob+b"\n")
    proc.stdin.flush()
    fields=proc.stdout.readline(100).strip().split(b" ")
    if fields == [blob,b"missing"]:
        return None
    assert len(fields)==3 and fields[0]==blob and fields[1]==b"blob"
    n=int(fields[2])
    assert 0<n<=LIMIT
    raw=proc.stdout.read(n)
    assert len(raw)==n and proc.stdout.read(1)==b"\n"
    assert sha1(f"blob {n}\0".encode()+raw,usedforsecurity=False).hexdigest()==doc.blob
    return raw


def refuse(*args):
    raise ValueError("unexpected XML construct")


def parse(blob,collector):
    assert 0<len(blob)<=LIMIT
    stack=[]
    seen=0
    def start(name,attributes):
        nonlocal seen
        seen+=1
        if len(stack)>160 or seen>600000 or len(attributes)>100 or len(name)>128:
            raise ValueError("unexpected shape")
        stack.append(name)
        collector.start(tuple(stack),attributes)
    def end(name):
        assert stack[-1]==name
        collector.end(tuple(stack))
        stack.pop()
    p=expat.ParserCreate()
    p.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    p.EntityDeclHandler=refuse
    p.ExternalEntityRefHandler=refuse
    p.UnparsedEntityDeclHandler=refuse
    p.StartElementHandler=start
    p.EndElementHandler=end
    if hasattr(collector,"content"):
        p.CharacterDataHandler=collector.content
    p.Parse(blob,True)
    assert not stack
    return seen


# Only recognized names can appear in the output.
TAGS=set(("article front article-meta article-id article-version article-version-alternatives "
          "pub-date issue-date year month day title-group article-title abstract body back text "
          "pub-date-not-available date history sub-article front-stub custom-meta-group custom-meta "
          "kwd-group kwd meta-name meta-value related-article related-object pub-history "
          "event event-desc self-uri commentary contrib-group article-categories subj-group "
          "permissions license subj-group subject").split())
VALUES=set(("editor-report editor-comment author-comment authors-comment author-reply review-article "
            "reply referee-report research-article preprint peer-review peer-review-report evaluation "
            "reviewed-preprint peer-review-article article-commentary reviewer-report original-article "
            "doi publisher-id pmid pmc pmcid publisher-manuscript-id elocation-id manuscript-id "
            "epub ppub electronic updated published received accepted revised rev-recd first-publication "
            "issue publication preprint-posted preprint-published posted accepted-manuscript "
            "evidence-strength claim-importance author-keywords author-generated subject author "
            "review-article short-report methods-research-article tools-resources brief-report "
            "registered-report research-communication content-type version-of-record article-version").split())
ATTR_NAMES={"article-type","date-type","pub-id-type","pub-type","publication-format","kwd-group-type",
            "article-version-type","event-type","subj-group-type","related-article-type","content-type"}
FOCUS=set(("article article-meta article-id article-version pub-date year month day article-title "
           "abstract sub-article pub-history history event date kwd-group kwd related-article "
           "subj-group license").split())


class Shape:
    def __init__(self):
        self.counts=Counter()
        self.meta={}
    def start(self,path,attrs):
        if len(path)>8 or path[-1] not in FOCUS or 'back' in path or 'body' in path:
            return
        key="/".join(v if v in TAGS else "*" for v in path)
        if path[-1] in ("year","month","day"):
            return
        values=tuple(sorted((a,b if b in VALUES else "other") for a,b in attrs.items() if a in ATTR_NAMES))
        self.counts[key,values]+=1
    def end(self,path):
        pass
