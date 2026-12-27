"""Numerical co-citation features. No access to held-out links."""
from collections import defaultdict
from dataclasses import dataclass
from math import isqrt
from itertools import combinations

import numpy as np

from tally import need, digest


FIELDS = ("count","pairs","breadth","best","freq","cosine","jaccard","focus","recent",
          "peak","affinity","rare")
M = 10**6
MAX = 1000
LIMIT = 5


def tie_order(question, candidate):
    return digest(f"review-tie-v1/{question}/{candidate}".encode("ascii")),candidate


def take(scores):
    """Indices of selected items in descending score, then original tie order."""
    n = len(scores)
    if n <= LIMIT:
        return tuple(sorted(range(n), key=lambda i:-int(scores[i])))
    # The last position in a tie is resolved by original order, not argpartition.
    threshold = np.partition(scores,n-LIMIT)[n-LIMIT]
    before = np.flatnonzero(scores > threshold)
    tied = np.flatnonzero(scores == threshold)[:LIMIT-len(before)]
    return tuple(sorted(map(int,before), key=lambda i:-int(scores[i]))) + tuple(map(int,tied))


def normalize(matrix):
    need(matrix.ndim == 2 and matrix.shape[1]==len(FIELDS) and matrix.dtype==np.int64,
         "feature matrix")
    if not len(matrix):
        return np.empty((0,len(FIELDS)),dtype=np.int16)
    maximum = matrix.max(axis=0)
    need(matrix.min()>=0 and int(maximum.max())<=2**62//MAX,"feature range")
    return ((matrix*MAX)//np.maximum(1,maximum)).astype(np.int16)


@dataclass(frozen=True,slots=True)
class Table:
    items: tuple
    raw: np.ndarray

    def leaders(self):
        return tuple(take(self.raw[:,j]) for j in range(len(FIELDS)))

    def normalized(self):
        return normalize(self.raw)


class Graph:
    """Every lookup uses a single immutable cutoff year."""

    def __init__(self, year, roster, background, excluded, probes):
        def keep(i):
            return i not in excluded and digest(str(i).encode()) not in probes

        # Filter before creating any degree table or seed index.
        postings = defaultdict(list)
        docs = []
        seen = set()
        for key in sorted(roster,key=int):
            when = int(key)
            if when >= year:
                continue
            for number in roster[key]:
                date, doc = background[number]
                need(number not in seen and when==date==doc["year"] and
                     doc["number"]==number and doc["status"]=="covered","background mismatch")
                seen.add(number)
                refs = tuple(i for i in doc["links"] if keep(i))
                need(len(set(refs))==len(refs), "item repetition")
                index = len(docs)
                docs.append((year-when,refs))
                for i in refs:
                    postings[i].append(index)
        self.docs = docs
        self.postings = dict(postings)
        self.year = year

    def table(self, question, seeds):
        need(len(seeds)==len(set(seeds)), "duplicate seed")
        visible = set(seeds)
        shared = defaultdict(int)
        weights = defaultdict(int)
        for j, i in enumerate(sorted(visible)):
            nodes = self.postings.get(i,())
            for k in nodes:
                shared[k] |= 1<<j
                weights[k] += M//len(nodes)

        values = {}
        for k, mask in shared.items():
            lag, refs = self.docs[k]
            h, n = mask.bit_count(), len(refs)
            cosine = isqrt((M*h)**2//(len(visible)*n))
            jac = M*h//(len(visible)+n-h)
            focus, recent, rare = M*h//n, M*h//lag, weights[k]
            for item in refs:
                if item in visible:
                    continue
                row = values.get(item)
                if row is None:
                    row = [0]*len(FIELDS)
                    values[item] = row
                row[0] += 1
                row[1] += h
                row[2] |= mask
                row[3] = max(row[3],h)
                row[5] += cosine
                row[6] += jac
                row[7] += focus
                row[8] += recent
                row[9] = max(row[9],cosine)
                row[11] += rare
        order = tuple(sorted(values,key=lambda x:tie_order(question,x)))
        for i, row in values.items():
            row[2] = row[2].bit_count()
            row[4] = len(self.postings[i])
            row[10] = M*row[0]//row[4]
        matrix = np.array([values[i] for i in order],dtype=np.int64).reshape(-1,len(FIELDS))
        return Table(order,matrix)


def differences(leaders):
    sets = tuple(map(set,leaders))
    need(len(sets)==len(FIELDS) and len({len(s) for s in sets})==1 and
         all(len(s)==len(r)<=LIMIT for s,r in zip(sets,leaders,strict=True)), "ranking length")
    return [len(a-b) for a,b in combinations(sets,2)]
