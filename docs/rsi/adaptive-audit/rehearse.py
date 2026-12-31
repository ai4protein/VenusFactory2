"""End-to-end assignment rehearsal on synthetic questions and local polynomial draws."""
import sys
from collections import Counter
from hashlib import sha256

from proposal_book import ARMS, BLOCKS, Book, SLOTS, TURNS, t
from rank_data import ROOT, Reference, digest, need, pack
from test_batch_walk import random_rule
from test_reference_walk import questions
from transport import write

OUT = ROOT / "rehearsal.json"


def exercise():
    reference = Reference(questions(2012, 24))
    waves = [t.Wave(reference, questions(2013+i, 24), i) for i in range(1, 5)]
    x = Book(reference, waves)
    h = sha256()
    sizes = []
    count = Counter()
    rejected = 0
    for n in range(len(x.order)):
        jobs = x.next()
        items = []
        for k, (job, text) in enumerate(jobs):
            sizes.append(len(text.encode()))
            h.update(text.encode())
            number = n*3+k
            offer = None if number % 11 == 0 else random_rule(4000+number).export()
            rejected += (offer is None)
            count[job.arm] += 1
            items.append(dict(case=job.key, request=digest(text.encode()), rule=offer,
                              status="valid" if offer is not None else "invalid_expression"))
        x.advance(items)
    value = x.summary()
    need(len(sizes) == SLOTS and set(count) == set(("shared", *ARMS)))
    need(count["shared"] == BLOCKS and all(count[arm] == BLOCKS*(TURNS-1) for arm in ARMS))
    need(len(value["series"]) == BLOCKS*len(ARMS))
    return dict(synthetic=True, physical_requests=0, prompts=SLOTS, invalid_draws=rejected,
                slots=count, bytes=[min(sizes), max(sizes)], transcript=h.hexdigest(),
                series=digest(pack(value)), teaching_journals_per_wave=24)


if __name__ == "__main__":
    need(sys.argv[1:] in (["--build"], ["--check"]))
    result = exercise()
    if sys.argv[1] == "--build":
        write(OUT, result)
    need(OUT.read_bytes() == pack(result))
    print(result)
