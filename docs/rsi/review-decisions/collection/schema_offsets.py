"""Read one CSV header per member. Discard bytes beyond the header."""
from directory_check import *
import csv,re,zlib

def directory(url):
    end=get(url,(SIZE-22,SIZE-1))
    tag,a,b,n,k,length,start,comment=struct.unpack("<4s4H2IH",end)
    need(tag==b"PK\x05\x06" and a==b==0 and n==k==5 and not comment and start+length+22==SIZE,"end")
    central=get(url,(start,start+length-1))
    need(digest(central)=="cf6bd4c286c04f23c6ab97c43653c20bdaa36dc39a896f9e597db952bdef2088","revision")
    with zipfile.ZipFile(io.BytesIO(central+end)) as z:
        rows=z.infolist()
        # ZipFile is pointed at a buffer starting at the central directory.
        # Its local offsets therefore need rebasing to the full public file.
        need(z.start_dir==0,"relative origin")
        for row in rows:
            row.header_offset+=start
            need(0<=row.header_offset<start and row.header_offset+30+row.compress_size<=start,"member bounds")
        need(min(row.header_offset for row in rows)==0,"first member")
        return rows

def header(url,k):
    need(k.compress_type==8 and k.filename.endswith(".csv"),"type")
    pos=k.header_offset
    data=get(url,(pos,min(pos+2047,pos+k.compress_size-1)))
    need(data[:4]==b'PK\x03\x04',"data")
    n,m=struct.unpack("<HH",data[26:30])
    need(data[30:30+n]==k.filename.encode(),"name")
    block=zlib.decompressobj(-15).decompress(data[30+n+m:],4096)
    need(b"\n" in block,"header size")
    cols=next(csv.reader([block.split(b"\n",1)[0].strip().decode("utf-8-sig")]))
    need(all(re.fullmatch("[A-Za-z0-9 _./()-]{0,60}",c) for c in cols),"field names")
    return cols

def scan():
    link=start()
    info=[dict(id=i,columns=header(link,k)) for i,k in enumerate(directory(link))]
    with Path("columns.json").open("x",encoding='utf8') as out:
        out.write(json.dumps(info,sort_keys=True)+"\n")
    print(info)

if __name__=="__main__":
    try:
        scan()
    except Exception as exc:
        print(type(exc).__name__,str(exc) if type(exc) is ValueError else getattr(exc,"code",None))
        raise SystemExit(1)
