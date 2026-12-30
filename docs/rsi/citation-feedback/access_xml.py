"""Bounded Europe PMC XML requests. Keep public attempt receipts and no response bodies."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from http.client import HTTPException
import re
import threading
import time
from urllib import error, request

from markup import LIMIT, Exclude, extract
from transport import API, RefuseRedirect, append, digest, lines, need, stamp

DENIAL = {401,403,429}
STOP = DENIAL | {400,405}
SKIP = {404,410}
SPACE = 1.0
MAX_REQUESTS = 3


def location(article):
    need(re.fullmatch(r'PMC[1-9][0-9]*', article))
    return API+article+'/fullTextXML'


def job_key(row):
    return digest(location(row['c']).encode())


def request_bytes(article):
    """Return a bounded byte string. An oversized response is treated as truncated."""
    url = location(article)
    req = request.Request(url, headers={
        'User-Agent':'VenusFactory2-CitationResearch/1.0',
        'Accept':'application/xml,text/xml',
        'Accept-Encoding':'identity'})
    opener = request.build_opener(RefuseRedirect)
    with opener.open(req,timeout=50) as r:
        need(r.status==200 and r.geturl()==url,'endpoint changed')
        return r.read(LIMIT+1)


def inspect(ledger, bindings=None, partial=False):
    current = {}
    done = {}
    count = Counter()
    seen = set()
    previous = None
    last = None
    blocked = False
    for row in ledger:
        i = row['slot']
        k = row['request']
        clock = datetime.fromisoformat(row['utc'])
        need(type(i) is int and i>=0 and re.fullmatch('[a-f0-9]{64}',k))
        need(clock.utcoffset()==timedelta() and (last is None or clock>=last))
        last = clock
        if bindings is not None:
            need(i in bindings and k==bindings[i])
        need(i not in done)
        if row['event']=='start':
            need(i not in current and not blocked)
            need(previous is None or (clock-previous).total_seconds()>=SPACE-.002,'start spacing')
            previous = clock
            need(len(current)<MAX_REQUESTS)
            need(k not in seen or count[i]>0)
            seen.add(k)
            count[i] += 1
            need(count[i] == row['attempt'] <= 3)
            current[i] = row
        else:
            opening = current.pop(i)
            need(row['attempt']==count[i] and opening['request']==k)
            if row['event']=='complete':
                need(row['status']==200 and re.fullmatch('[a-f0-9]{64}',row['response']))
                need(0<=row['size']<=LIMIT+1)
                need(row['size']<=LIMIT or row['reason']=='oversize')
                done[i]=row
            elif row['event']=='failure':
                blocked |= row['status'] in STOP or row['error'] in ('RetryLimit','EndpointChange')
                if blocked or row['status'] in SKIP or count[i]==3:
                    done[i]=row
            else:
                need(row['event']=='interrupted')
                if count[i]==3:
                    done[i]=row
    if not partial:
        need(not current and not blocked)
        if bindings is not None:
            need(set(done)==set(bindings))
    return done, current, count, blocked


class Reader:
    def __init__(self,log,records,project,request_fn=request_bytes):
        self.log, self.project, self.fetch = log,project,request_fn
        self.lock = threading.Lock()
        self.throttle = threading.Lock()
        self.next_start = time.monotonic()+SPACE
        self.bindings = {i:job_key(v) for i,v in records.items()}
        need(len(set(self.bindings.values()))==len(records))
        self.records = records
        self.done,current,self.count,self.halted = inspect(lines(log),self.bindings,True)
        need(not self.halted, 'previous access halt')
        for i in sorted(current):
            self.finish(i,'interrupted',status=None)

    def start(self,i):
        # The mutex covers dispatch only. Other threads can record a denial while we wait.
        with self.throttle:
            while True:
                with self.lock:
                    need(not self.halted,'service halt')
                    delay = self.next_start-time.monotonic()
                    if delay<=0:
                        self.count[i]+=1
                        need(self.count[i]<=3 and i not in self.done)
                        append(self.log,dict(event='start',slot=i,request=self.bindings[i],
                                             utc=stamp(),attempt=self.count[i]))
                        self.next_start = time.monotonic()+SPACE
                        return
                time.sleep(delay)

    def finish(self,i,event,**fields):
        with self.lock:
            record = dict(event=event,slot=i,utc=stamp(),request=self.bindings[i],
                          attempt=self.count[i],**fields)
            append(self.log,record)
            self.halted |= fields['status'] in STOP or fields.get('error') in ('RetryLimit','EndpointChange')
            if event=='complete' or self.count[i]==3 or fields['status'] in SKIP or self.halted:
                self.done[i]=record
                if len(self.done)%25==0:
                    print('finished',len(self.done),'attempts',sum(self.count.values()),flush=True)

    def run_one(self,i):
        record = self.records[i]
        while i not in self.done:
            self.start(i)
            try:
                raw = self.fetch(record['c'])
            except (OSError, HTTPException, error.URLError) as e:
                code = getattr(e,'code',None)
                retry = None
                if isinstance(e,error.HTTPError):
                    retry = e.headers.get('Retry-After') if e.headers else None
                    e.close()
                reason = type(e).__name__
                pause = (4,12,20)[self.count[i]-1]
                if retry:
                    if not re.fullmatch(r'[0-9]{1,3}',retry) or int(retry)>90:
                        reason = 'RetryLimit'
                    else:
                        pause = max(pause,int(retry))
                if code in (500,502,503,504) or retry:
                    with self.lock:
                        self.next_start = max(self.next_start,time.monotonic()+pause)
                self.finish(i,'failure',error=reason,status=code)
                if self.halted:
                    raise ValueError('service halt') from None
                if i not in self.done:
                    time.sleep(pause)
                continue
            except ValueError:
                self.finish(i,'failure',status=None,error='EndpointChange')
                raise ValueError('unexpected endpoint') from None
            response = dict(status=200,size=len(raw),response=digest(raw))
            try:
                if len(raw)>LIMIT:
                    raise Exclude('oversize')
                meta, citing, refs, anchors = extract(raw, record)
            except Exclude as e:
                response.update(reason=str(e))
            else:
                response.update(self.project(i,record,meta,citing,refs,anchors))
            self.finish(i,'complete',**response)

    def run(self,slots):
        need(len(slots)==len(set(slots)) and set(slots)<=set(self.bindings))
        with ThreadPoolExecutor(max_workers=MAX_REQUESTS) as pool:
            tasks = [pool.submit(self.run_one,i) for i in slots if i not in self.done]
            try:
                for f in as_completed(tasks):
                    f.result()
            except BaseException:
                with self.lock:
                    self.halted=True
                for f in tasks:
                    f.cancel()
                raise
        need(set(slots)<=set(self.done))
        return [self.done[i] for i in slots]
