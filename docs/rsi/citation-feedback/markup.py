"""Extract only bibliographic contexts and title candidates in memory from JATS."""
from collections import Counter
from dataclasses import dataclass
import re
from xml.etree import ElementTree as ET

from identity import key, normal, serials

# Title and context processing are independent of the recorded target and reference order.
STOP = frozenset("""
a an and are as at be been before both but by can cannot could data did do does due during each
either et ever for from had has have having he her here his how however if in into is it its
may might more most much no not of on one only or other our ours out over present previous
previously reported results several she should show showed shown since some studies study
such than that the their them then there these they this those through thus to two under
use used using very was we were what when where which while who why will with within would
also among between after see al can further many well via with without found different based
analysis similar suggest demonstrated shown fig figure table respectively known
""".split())

SAFE_SECTION = re.compile(r'\b(?:intro(?:duction)?|background|discussion|conclusions?|overview|perspectives?|outlook|context|summary|review)\b')
REJECT_SECTION = re.compile(r'\b(?:protocols?|method(?:s|ology|ologies)?|materials?|experiment(?:s|al)?|procedures?|resources?|recipes?|acknowledg(?:e)?ments?|abbreviations?|funding|contributions?|disclosures?|supplementary|availability|appendix)\b')
URL = re.compile(r'(?:https?://|www[.]|doi\s*:|(?:pmc|pmid)\s*:?\s*\d|10[.]\d{4,9}/)\S*', re.I)
LICENSE = re.compile(r'https?://(?:www\.)?creativecommons\.org/licenses/by/(?:[1234]\.0|2\.5)/?')
SKIP = {'fig','fig-group','table-wrap','table-wrap-group','supplementary-material','media',
        'inline-formula','disp-formula','code','preformat','boxed-text','ext-link','uri','email',
        'fn','graphic','inline-graphic','named-content','disp-quote','tex-math','math','object-id'}
LIMIT = 8*1024**2


class Exclude(ValueError):
    """Only fixed, aggregate-safe reasons enter the public ledger."""


def require(ok, reason):
    if not ok:
        raise Exclude(reason)


def local(tag):
    return tag.rsplit('}',1)[-1]


def text(node):
    return ''.join(node.itertext()).strip() if node is not None else ''


def doi(s):
    return re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)','',s.strip().casefold()).strip()


def terms(s, names=frozenset()):
    words = normal(URL.sub(' ',s)).split()
    return tuple(w for w in words if 2<=len(w)<=36 and w not in STOP and w not in names
                 and any(c.isalpha() for c in w) and not re.fullmatch(r'(?:19|20)\d\d[a-z]', w))


def document(raw):
    require(0<len(raw)<=LIMIT and b'\0' not in raw and b'<!ENTITY' not in raw.upper()
            and not re.search(br'<!DOCTYPE\s[^>]*\[',raw,re.I), 'xml_format')
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError,ValueError,LookupError):
        raise Exclude('xml_parse') from None
    visited = 0
    stack = [(root,0)]
    while stack:
        node, depth = stack.pop()
        visited += 1
        require(visited<=150000 and depth<=90,'xml_complexity')
        node.tag = local(node.tag)
        stack.extend((child,depth+1) for child in node)
    require(root.tag=='article','article')
    return root


def permissions(front):
    licenses = front.findall('permissions/license')
    values = set()
    for node in licenses:
        for child in node.iter():
            for name,url in child.attrib.items():
                if local(name)=='href' and 'creativecommons.org/licenses/' in url.casefold():
                    values.add(url.strip().lower())
            if child.tag=='license_ref':
                values.add(text(child).lower())
    require(values and all(LICENSE.fullmatch(x) for x in values), 'license')


def front_matter(root, record):
    article = root.find('front/article-meta')
    journal = root.find('front/journal-meta')
    require(article is not None and journal is not None,'front')
    permissions(article)
    def ids(types):
        return {text(n) for n in article.findall('article-id') if n.get('pub-id-type') in types and text(n)}
    archive = {x.upper().removeprefix('PMC') for x in ids({'pmc','pmcid','pmcaid'})}
    require(archive=={record['c'][3:]},'pmc')
    require(ids({'pmid'})=={record['i']},'med')
    require({key(doi(v)) for v in ids({'doi'})}=={record['d']},'doi')
    require(archive and record['c'].startswith('PMC'),'pmc')
    years = {text(n) for n in article.findall('pub-date/year')}
    require(years and all(re.fullmatch('[0-9]{4}',y) and 2018<=int(y)<=2024 for y in years),'year')
    serial = {v for n in journal.findall('issn') for v in serials(text(n))}
    require(not serial.isdisjoint(record['serials']),'serial')
    role = root.get('article-type')
    require(role in ('research-article','review-article'),'type')
    author_keys = set()
    for member in article.findall('.//contrib[@contrib-type="author"]'):
        for node in member.findall('contrib-id[@contrib-id-type="orcid"]'):
            value = re.sub(r'^https?://orcid\.org/', '', text(node).lower())
            if re.fullmatch(r'\d{4}-\d{4}-\d{4}-\d{3}[0-9x]', value):
                author_keys.add(key('orcid/'+value))
        for name in member.findall('.//name'):
            surname = normal(text(name.find('surname')))
            given = normal(text(name.find('given-names')))
            if surname and len(given.split(' ',1)[0])>=3:
                author_keys.add(key('name/'+surname+'/'+given))
    require(author_keys,'authors')
    publisher = key(normal(text(journal.find('publisher/publisher-name'))))
    body = root.find('body')
    require(body is not None,'body')
    global_terms = terms(text(article.find('title-group/article-title')))
    require(len(global_terms)>=2,'citing_title')
    return body, dict(authors=sorted(author_keys), publisher=publisher,
                      issn=sorted(serial), review=(role=='review-article')),global_terms


@dataclass(frozen=True)
class Reference:
    words: tuple
    aliases: tuple


@dataclass(frozen=True)
class Anchor:
    paragraph: int
    left: tuple
    right: tuple
    rid: str


def references(root):
    entries = root.findall('back/ref-list//ref')
    require(entries,'bibliography')
    tags = Counter(r.get('id') for r in entries)
    people = set()
    staged = {}
    for r in entries:
        # Remove explicit surname words for everyone before looking up any target.
        for node in r.iter('surname'):
            people.update(normal(text(node)).split())
        rid = r.get('id')
        titles = r.findall('.//article-title')
        if not rid or tags[rid]!=1 or len(titles)!=1 or len(rid.split())!=1:
            continue
        value = text(titles[0])
        words = terms(value)
        if not 3<=len(words)<=60:
            continue
        keys = {key('title/'+normal(value))}
        for node in r.iter('pub-id'):
            if node.get('pub-id-type')=='doi' and doi(text(node)):
                keys.add(key('doi/'+doi(text(node))))
            if node.get('pub-id-type')=='pmid' and text(node).isdigit():
                keys.add(key('med/'+text(node)))
        staged[rid]=Reference(words,tuple(sorted(keys)))
    count = Counter(v for row in staged.values() for v in row.aliases)
    good = {k:r for k,r in staged.items() if all(count[v]==1 for v in r.aliases)}
    require(len(good)>=12,'short_list')
    require(len(good)<=200,'long_list')
    return good,people


def paragraphs(body):
    def traverse(sec, accepted):
        heading = normal(sec.get('sec-type','')+' '+text(sec.find('title')))
        if REJECT_SECTION.search(heading):
            return
        ok = accepted or bool(SAFE_SECTION.search(heading))
        for child in sec:
            if child.tag=='p' and ok:
                yield child
            if child.tag=='sec':
                yield from traverse(child,ok)
    for section in body.findall('sec'):
        yield from traverse(section,False)


def pieces(para, names):
    parts = [[]]
    links = []
    def boundary(rid=None):
        links.append(rid)
        parts.append([])
    def visit(node):
        if node.text:
            parts[-1].append(node.text)
        for child in node:
            if child.tag=='xref':
                ids = child.get('rid','').split()
                boundary(ids[0] if child.get('ref-type')=='bibr' and len(ids)==1 else None)
            elif child.tag in SKIP or child.tag in ('p','list'):
                boundary()
            else:
                visit(child)
            if child.tail:
                parts[-1].append(child.tail)
    visit(para)
    words = [terms(''.join(seg), names) for seg in parts]
    for idx,rid in enumerate(links):
        if rid is None:
            continue
        left,right = words[idx],words[idx+1]
        if (idx>0 and len(left)<2) or (idx+1<len(links) and len(right)<2):
            continue
        l,r = left[-26:],right[:12]
        if len(l)+len(r)>=6:
            yield l,r,rid


def extract(raw, record):
    root = document(raw)
    body, meta, citing = front_matter(root,record)
    refs, names = references(root)
    seen = set()
    anchors = []
    for j,para in enumerate(paragraphs(body)):
        for l,r,rid in pieces(para,names):
            if rid in refs and rid not in seen:
                anchors.append(Anchor(j,l,r,rid))
                seen.add(rid)
                break
    meta.update(candidates=len(refs), contexts=len(anchors))
    return meta, citing, refs, anchors
