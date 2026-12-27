"""Read-only numerical submissions with complete private usage receipts."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys

import refit as f

LINKS = f.HERE.parent/"version-links"
LIVE = f.HERE.parent/"live-revision"
sys.path.insert(0,str(LINKS))
import correction
import delivery
import delivery_bank as receipts
from reader import wire, digest, require

TERMS = ("axis","w","step","light","strong","low","high","mean","spread")
TRANSLATE = dict(zip(TERMS,correction.FIELDS,strict=True))


def translated(node, depth=1):
    require(depth<=8,"depth")
    if type(node) is str:
        require(node in TRANSLATE, "source variable")
        return TRANSLATE[node]
    if type(node) is list:
        require(1<=len(node)<=4 and type(node[0]) is str,"invalid branch")
        return [node[0],*[translated(x,depth+1) for x in node[1:]]]
    return node


def parse(text):
    require(type(text) is str and 0<len(text)<=delivery.LIMIT, "size")
    tree = json.loads(text,object_pairs_hook=correction._unique,parse_int=correction._number,
                      parse_float=correction._number,parse_constant=correction._number)
    require(type(tree) is dict and set(tree)=={"update","entry","keep"},"schema")
    correction._compile(translated(tree["update"]))
    for name in ("entry","keep"):
        correction._compile(tree[name])
    return tree


def project(path, key, prompt):
    blob = path.read_bytes()
    row = json.loads(blob,object_pairs_hook=delivery._unique)
    require(type(row) is dict and row["id"]==key and row["prompt"]==prompt and
            row["prompt_sha256"]==digest(prompt) and row["requested"]==delivery.MODEL and
            row["effort"]==delivery.EFFORT and type(row["timeout_limit"]) is int
            and row["timeout_limit"]==receipts.TIMEOUT,"profile or prompt")
    receipts._validate(row)
    public = {k:row.get(k) for k in receipts.PUBLIC}
    public.update(receipt=digest(blob),program=None)
    raw = row["raw"]
    if row["error"] is not None:
        require(raw is None,"answer on failure")
        return public
    require(type(raw) is str and len(raw)==row["response_characters"]<=delivery.LIMIT and
            digest(raw)==row["answer_sha256"],"answer integrity")
    obj = json.loads(raw,object_pairs_hook=delivery._unique)
    require(type(obj) is dict and set(obj)==set(receipts.FIELDS) and
            all(type(v) is str and v.strip() for v in obj.values()), "answer type")
    try:
        tree = parse(obj["program"])
    except (ValueError,TypeError,RecursionError):
        public["error"] = "invalid_program"
    else:
        public.update(program=tree,formula_digest=digest(wire(tree)))
    return public


def run(folder,prompts,live):
    require(type(live) is bool and type(prompts) is dict and 1<=len(prompts)<=3,"wave")
    folder = Path(folder)
    require(folder.is_dir() and not folder.is_symlink(),"receipt directory")
    paths = {}
    for key,prompt in prompts.items():
        require(type(key) is str and re.fullmatch("[a-z0-9][a-z0-9-]{0,59}", key)
                and not re.fullmatch("con|prn|aux|nul|com[0-9]|lpt[0-9]",key) and
                type(prompt) is str and prompt.strip(), "slot")
        paths[key] = folder/(key+".json")
    receipts._check_paths(paths)
    if not all(p.is_file() for p in paths.values()):
        require(live and not any(p.exists() for p in paths.values()), "incomplete wave")
        with ThreadPoolExecutor(max_workers=len(paths)) as pool:
            jobs = [pool.submit(delivery.invoke,p,k,prompts[k],receipts.FIELDS,
                                timeout=receipts.TIMEOUT) for k,p in paths.items()]
            for job in jobs:
                job.result()
        receipts._check_paths(paths)
    return {k:project(p,k,prompts[k]) for k,p in paths.items()}
