"""Public Chan v1 catalogue. Quarantine the unmodified ZIP outside git."""
from directory_check import *
import re,os,sys,base64
from pathlib import Path
CAPACITY="bb19d6f190e3aa70c292f10dd58f549a3a40d2c5671ab3b09fa1d30729707471"
CENTRAL="cf6bd4c286c04f23c6ab97c43653c20bdaa36dc39a896f9e597db952bdef2088"
FOLDER=Path("../blind_public_source")
NAME=FOLDER/"chan-v1.zip"
LEDGER=Path("source_requests.jsonl")

def check():
    need(digest(Path("CAPACITY.md").read_bytes())==CAPACITY,"plan")
    need(digest(Path("SCOPE.md").read_bytes())==PLAN,"scope")
    need(not FOLDER.is_symlink() and not NAME.is_symlink(),"path")

def metadata():
    check()
    files=json.loads(get(META))
    row,=(x for x in files if x["id"]==PRIMARY)
    need(row["size"]==SIZE and row["filename"]=="20240827_Systematic_Review_Data.zip","catalogue")
    fields=row["content_details"]
    link=fields["download_url"]
    address=urlsplit(link)
    need(address.scheme=="https" and address.hostname=="data.mendeley.com" and
         PRIMARY in address.path,"location")
    h=fields['sha256_hash']
    if not re.fullmatch(r'[a-fA-F0-9]{64}',h):
        h=base64.b64decode(h,validate=True).hex()
    need(len(h)==64,"hash")
    return link,h.lower()

def record(r):
    with LEDGER.open("a",encoding="utf8") as f:
        f.write(json.dumps(r,sort_keys=True)+"\n")

def retrieve():
    link,h=metadata()
    FOLDER.mkdir(mode=0o700,exist_ok=True)
    need(not NAME.exists(),"existing file")
    head={"User-Agent":"VenusFactory2Bibliometrics/1","Accept-Encoding":"identity"}
    partial=NAME.with_suffix(".part")
    done=partial.stat().st_size if partial.exists() else 0
    need(not partial.is_symlink() and done<SIZE,"offset")
    if done:
        head["Range"]=f"bytes={done}-{SIZE-1}"
    r=dict(plan=CAPACITY,utc=datetime.now(timezone.utc).isoformat(),advertised=h,
           offset=done,request=digest(link.encode()),size=0)
    try:
        with urlopen(Request(link,headers=head),timeout=90) as resp:
            r.update(code=resp.status,length=resp.headers.get("Content-Length"))
            need(resp.url.startswith("https://") and resp.status==(206 if done else 200),"response")
            if done:
                need(resp.headers.get("Content-Range")==f"bytes {done}-{SIZE-1}/{SIZE}","range")
            need(r['length'] in (None,str(SIZE-done)),"length")
            with partial.open('ab' if done else 'xb') as f:
                while data:=resp.read(2**20):
                    r['size']+=len(data)
                    need(r['size']+done<=SIZE,"excess")
                    f.write(data)
                    if r['size']%(64*2**20)==0:
                        print("bytes",r["size"]+done,flush=True)
        need(done+r["size"]==SIZE,"short")
        with partial.open("rb") as f:
            r["received"]=__import__("hashlib").file_digest(f,"sha256").hexdigest()
        need(h==r['received'],"mismatch")
        partial.rename(NAME)
        r["valid"]=True
    except Exception as e:
        r.update(failure=type(e).__name__,status=getattr(e,"code",None))
        raise
    finally:
        record(r)
    print("checked",SIZE,h)

def verify():
    check()
    source=[json.loads(x) for x in LEDGER.read_text().splitlines()]
    row,=(r for r in source if r.get("valid"))
    need(row["plan"]==CAPACITY and NAME.stat().st_size==SIZE,"provenance")
    with NAME.open("rb") as f:
        need(__import__("hashlib").file_digest(f,"sha256").hexdigest()==row["advertised"]==row["received"],"bytes")
        f.seek(-22,2)
        tag,a,b,n,k,length,start,comment=struct.unpack("<4s4H2IH",f.read())
        need(tag==b"PK\x05\x06" and a==b==0 and n==k==5 and not comment and start+length+22==SIZE,"end")
        f.seek(start)
        need(digest(f.read(length))==CENTRAL,"directory")

if __name__=='__main__':
    try:
        retrieve()
        verify()
    except Exception as e:
        print(type(e).__name__,str(e) if type(e) is ValueError else getattr(e,"code",None))
        raise SystemExit(1)
