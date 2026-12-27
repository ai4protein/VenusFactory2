"""Check Boolean equivalence of the returned PubMed translation, independent of counts."""
from itertools import product
import re
from frame_counts import TERMS,YEARS,need

# Convert only the atoms in our fixed design to symbols. Refuse everything else.
def normalize(text):
    clean=re.sub(r"\s+"," ",text.lower().replace('"',"").strip())
    # PubMed may print an inclusive date range or just the four-digit year.
    clean=re.sub(r"\b([0-9]{4})/01/01\s*\[date - publication\]\s*:\s*\1/12/31\s*\[date - publication\]",r" @\1 ",clean)
    clean=re.sub(r"\b([0-9]{4})/01/01\s*:\s*\1/12/31\s*\[date - publication\]",r" @\1 ",clean)
    clean=re.sub(r"\b([0-9]{4})\s*\[date - publication\]",r" @\1 ",clean)
    clean=re.sub(r"\b([a-z]+)\s*\[title\]",r" @\1 ",clean)
    clean=re.sub(r"\benglish\s*\[language\]"," @english ",clean)
    clean=re.sub(r"\bjournal article\s*\[publication type\]"," @article ",clean)
    clean=re.sub(r"\b(hasabstract|haskeyword)\s*\[(?:filter|subset|all fields)\]",r" @\1 ",clean)
    clean=clean.replace("("," ( ").replace(")"," ) ")
    return clean.split()

def parse(tokens,atoms):
    i=0
    def atom():
        nonlocal i
        need(i<len(tokens),"missing expression")
        val=tokens[i]
        i+=1
        if val=="(":
            tree=sequence()
            need(i<len(tokens) and tokens[i]==")","unclosed")
            i+=1
            return tree
        need(val.startswith("@") and val[1:] in atoms,"unknown field")
        return val[1:]
    def sequence():
        nonlocal i
        head=atom()
        while i<len(tokens) and tokens[i]!=")":
            op=tokens[i]
            i+=1
            need(op in ("and","or","not"),"operator")
            head=(op,head,atom())
        return head
    expr=sequence()
    need(i==len(tokens),"unparsed tokens")
    return expr

def evaluate(tree,values):
    if isinstance(tree,str):return values[tree]
    op,left,right=tree
    a=evaluate(left,values)
    b=evaluate(right,values)
    return (a and b) if op=="and" else (a or b) if op=="or" else (a and not b)

def check(row):
    terms,=(t for t in TERMS if t[0]==row["topic"])
    years=tuple(map(str,YEARS)) if row["year"]=="union" else (str(row["year"]),)
    filters=("english","article","haskeyword","hasabstract")
    exclude=("protein","proteins")
    atoms=terms+years+filters+exclude
    parsed=parse(normalize(row["translation"]),set(atoms))
    for flags in product((False,True),repeat=len(atoms)):
        x=dict(zip(atoms,flags,strict=True))
        truth=any(x[t] for t in terms) and any(x[y] for y in years) and all(x[t] for t in filters) and not any(x[t] for t in exclude)
        need(evaluate(parsed,x)==truth,"non-equivalent translation")
