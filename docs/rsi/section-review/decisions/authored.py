"""Locator instructions and numerical scoring. No model invocation or external reads."""
import re
from gate import need


DESIGNS=(
    "Contrast a typical central Results location against a later-centered treatment.",
    "Contrast ignoring multiplicity against shifting the center for multiple occurrences.",
    "Contrast a cautious high abstention threshold against a more inclusive threshold.",
)
FIELDS=("current","candidate","rationale","failure")


def prompt(i):
    return """Specify two numerical document navigators. No tools, web or code.
A paper's abstract is flattened, with section headings removed. A fixed noun family has one to forty literal occurrences. You can see their character midpoint coordinates from 0 to 100 percent across the abstract, but not words. Choose one occurrence from the Results section, or abstain if none belongs there. One point for a correct answer including true abstention, zero otherwise.
Both locators have six integer parameters. Output current and candidate as exactly six space-separated decimal integers C H L P T D each. No commas, brackets or other syntax. For a paper with n occurrences, use center C+D*min(n-1,3) clamped from 0 to 100. At coordinate x the score in percent is L+(P-L)*max(0,1-abs(x-center)/H). Choose the earliest maximum, unless the maximum is strictly below T, when you abstain. These scores also estimate the probability that an occurrence belongs to Results.
Choose C between 30 and 90 inclusive, H from 10 through 65, L from 0 through 30, P from 55 through 100, L<T<=P, D from -8 through 8. No training data or article content is available. Aim for serious, plausible alternatives. In the rationale and failure strings explain the modeling assumption and a plausible failure in one sentence apiece. Do not include names or citations.
Design question
"""+DESIGNS[i%3]


def locator(raw):
    need(type(raw) is str and re.fullmatch(r"[0-9]{1,3}(?: [0-9]{1,3}){4} [+-]?[0-9]",raw))
    values=list(map(int,raw.split()))
    validate(values)
    return values


def validate(v):
    need(type(v) is list and len(v)==6 and all(type(n) is int for n in v))
    c,h,l,p,t,d=v
    need(30<=c<=90 and 10<=h<=65 and 0<=l<=30 and 55<=p<=100 and l<t<=p and -8<=d<=8)


def predict(coordinates,v):
    need(1<=len(coordinates)<=40)
    n=coordinates[0][1]
    need(all(den==n and 0<x<n for x,den in coordinates))
    need(all(a[0]<b[0] for a,b in zip(coordinates,coordinates[1:])))
    if v is None:
        return -1,(0.,)*len(coordinates)
    validate(v)
    c,h,l,p,t,d=v
    center=max(0,min(100,c+d*min(3,len(coordinates)-1)))
    numer=[l*h*n+(p-l)*max(0,h*n-abs(x*100-center*n)) for x,_ in coordinates]
    peak=max(numer)
    answer=numer.index(peak) if peak>=t*h*n else -1
    return answer,tuple(a/(100*h*n) for a in numer)


def score(papers,locator_pair):
    # Each cell contains two-paper correct count, abstention count and
    # summed article Brier scaled to integer trillionths.
    need(len(papers)==2 and len(locator_pair)==2)
    result=[]
    for rule in locator_pair:
        hits=empty=0
        loss=0.
        for xs,ys in papers:
            need(len(xs)==len(ys) and set(ys)<={0,1})
            answer,p=predict(xs,rule)
            empty+=int(answer==-1)
            hits+=int(not any(ys) if answer==-1 else ys[answer])
            loss+=sum((x-y)**2 for x,y in zip(p,ys,strict=True))/len(ys)
        result.append([hits,empty,round(loss*10**12)])
    return result
