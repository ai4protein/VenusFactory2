"""Public manifest and ZIP structure only. Never extract members."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path,PurePosixPath
from urllib.request import urlopen,Request
from urllib.parse import urlsplit
import io,json,struct,time,zipfile

PLAN="c80bcc7cbe9b3e98aff1cd2907a1b50e4c12a9b4884e2d7b316c48fea61d5250"
META="https://data.mendeley.com/public-api/datasets/7sgmg89zb6/files?folder_id=root&version=1"
PRIMARY="01afaec8-0fe2-4d51-ad65-2a1c8d73fb4d"
SIZE=466689365
LOG=Path("directory_log.jsonl")

def digest(raw):
    return sha256(raw).hexdigest()

def need(ok,error):
    if not ok:
        raise ValueError(error)

def get(url, span=None):
    time.sleep(1)
    headers={"User-Agent":"VenusFactory2Bibliometrics/1","Accept-Encoding":"identity"}
    limit=200000
    if span:
        a,b=span
        limit=b-a+1
        need(0<=a<=b<SIZE and limit<=16000000,"range")
        headers["Range"]=f"bytes={a}-{b}"
    else:
        headers['Accept']='application/json'
    r=dict(plan=PLAN,request=digest(url.encode()),span=span,utc=datetime.now(timezone.utc).isoformat())
    try:
        with urlopen(Request(url,headers=headers),timeout=40) as resp:
            r.update(status=resp.status,length=resp.headers.get("Content-Length"),returned=resp.headers.get("Content-Range"))
            need(resp.url.startswith("https://"),"https")
            if span:
                need(resp.status==206 and r["returned"]==f"bytes {a}-{b}/{SIZE}","range not honored")
            raw=resp.read(limit+1)
            need(len(raw)==limit if span else len(raw)<=limit,"body length")
            r.update(size=len(raw),fingerprint=digest(raw))
            return raw
    except Exception as exc:
        r.update(failure=type(exc).__name__,code=getattr(exc,"code",None))
        raise
    finally:
        with LOG.open("a",encoding="utf-8") as f:
            f.write(json.dumps(r,sort_keys=True)+"\n")

def start():
    need(digest(Path("SCOPE.md").read_bytes())==PLAN,"plan")
    files=json.loads(get(META))
    row,=(x for x in files if x["id"]==PRIMARY)
    need(row["size"]==SIZE and row["filename"]=="20240827_Systematic_Review_Data.zip","catalogue")
    fields=row["content_details"]
    print("fields",sorted(fields),flush=True)
    link=fields["download_url"]
    address=urlsplit(link)
    need(address.scheme=="https" and address.hostname=="data.mendeley.com" and
         PRIMARY in address.path,"location")
    return link

def examine(link):
    end=get(link,(SIZE-22,SIZE-1))
    tag,a,b,n,k,length,start,comment=struct.unpack("<4s4H2IH",end)
    need(tag==b"PK\x05\x06" and a==b==0 and n==k and n>0 and not comment and start+length+22==SIZE,"end")
    central=get(link,(start,start+length-1))
    with zipfile.ZipFile(io.BytesIO(central+end)) as z:
        keys=z.infolist()
        need(len(keys)==n,"central structure")
        def suffix(k):
            x=PurePosixPath(k.filename).suffix.lower()
            return x if x in {".zip",".csv",".tsv",".json",".txt",".jsonl",".xlsx",".xml",".gz",".pkl",".rds",".parquet"} else "other"
        rows=[x for x in keys if not x.is_dir()]
        return dict(members=n,files=len(rows),types=dict(Counter(map(suffix,rows))),
                    bytes=sum(x.file_size for x in rows),compressed=sum(x.compress_size for x in rows),
                    encrypted=sum(bool(x.flag_bits&1) for x in rows),
                    codes=dict(Counter(k.compress_type for k in rows)),header=digest(central))

if __name__=='__main__':
    try:
        info=examine(start())
        print(info)
        with Path("structure.json").open("x",encoding='utf8') as out:
            out.write(json.dumps(info,sort_keys=True)+"\n")
    except Exception as error:
        print(type(error).__name__,str(error) if isinstance(error,ValueError) else getattr(error,"code",None))
        raise SystemExit(1)
