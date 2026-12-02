"""MMseqs2 homologue search via ColabFold web API.

Submit a protein sequence → poll → download tar.gz → read A3M headers → return hits.

Adapted from google-deepmind/science-skills (Apache-2.0):
- skills/protein_sequence_similarity_search/scripts/mmseqs2_search.py
"""
import gzip
import heapq
import os
import tarfile
import time
import urllib.parse
from pathlib import PurePosixPath
from typing import Any, BinaryIO, Dict, Iterator, List, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


COLABFOLD_HOST = "https://api.colabfold.com"
MAX_ALIGNMENT_HITS = 300
MAX_DOWNLOAD_BYTES = 64 * 1024**2
MAX_TAR_BYTES = 256 * 1024**2
MAX_A3M_BYTES = 64 * 1024**2
MAX_ARCHIVE_MEMBERS = 256
POLLING_TIMEOUT = 15 * 60  # seconds

A3M_FIELDS = [
    "target",
    "bit_score",
    "identity",
    "e_value",
    "q_start",
    "q_end",
    "q_len",
    "t_start",
    "t_end",
    "t_len",
]


def _session() -> requests.Session:
    s = requests.Session()
    r = Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=frozenset({"GET", "POST"}))
    s.mount("https://", HTTPAdapter(max_retries=r))
    s.mount("http://", HTTPAdapter(max_retries=r))
    return s


def _normalize_sequence(query: str) -> str:
    q = (query or "").strip()
    if not q:
        raise ValueError("empty sequence")
    if os.path.isfile(q):
        with open(q, "r", encoding="utf-8") as f:
            text = f.read().strip()
        if text.startswith(">"):
            text = "".join(text.split("\n")[1:])
        return text.strip()
    if q.startswith(">"):
        return "".join(q.split("\n")[1:]).strip()
    return q


class _LimitedReader:
    def __init__(self, stream, limit: int):
        self.stream = stream
        self.remaining = limit

    def read(self, size: int = -1) -> bytes:
        limit = self.remaining + 1
        data = self.stream.read(limit if size < 0 else min(size, limit))
        self.remaining -= len(data)
        if self.remaining < 0:
            raise ValueError("ColabFold result exceeds the archive size limit")
        return data


def _parse_a3m_headers(stream: BinaryIO, q_len: int) -> Iterator[Dict[str, Any]]:
    for line in stream:
        if not line.startswith(b">"):
            continue
        parts = line.decode("utf-8").strip().split()
        if len(parts) < 10:
            continue
        try:
            hit = dict(zip(A3M_FIELDS, parts, strict=True))
            for col in ("q_start", "q_end", "q_len", "t_start", "t_end", "t_len"):
                hit[col] = int(hit[col])
            for col in ("bit_score", "identity", "e_value"):
                hit[col] = float(hit[col])
            if q_len > 0 and hit["q_end"] > hit["q_start"]:
                cov = min((hit["q_end"] - hit["q_start"] + 1) / q_len * 100.0, 100.0)
            else:
                cov = 0.0
            aln_len = (hit["t_end"] - hit["t_start"] + 1) if hit["t_end"] > hit["t_start"] else 0
            hit["target_id"] = hit["target"][1:]
            hit["q_cov"] = cov
            hit["aln_len"] = aln_len
            yield hit
        except (ValueError, IndexError):
            continue


def _read_result_hits(stream: BinaryIO, q_len: int, include_mgnify: bool) -> List[Dict[str, Any]]:
    names = ["uniref.a3m"]
    if include_mgnify:
        names.append("bfd.mgnify30.metaeuk30.smag30.a3m")
    by_name = {}
    with gzip.GzipFile(fileobj=_LimitedReader(stream, MAX_DOWNLOAD_BYTES)) as decoded:
        with tarfile.open(fileobj=_LimitedReader(decoded, MAX_TAR_BYTES), mode="r|") as archive:
            for count, member in enumerate(archive, 1):
                if count > MAX_ARCHIVE_MEMBERS:
                    raise ValueError("Too many files in ColabFold result")
                name = str(PurePosixPath(member.name))
                if name not in names:
                    continue
                if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or member.sparse is not None:
                    continue
                if member.size < 0 or member.size > MAX_A3M_BYTES:
                    raise ValueError("ColabFold alignment exceeds the file size limit")
                with archive.extractfile(member) as alignment:
                    by_name[name] = heapq.nsmallest(
                        MAX_ALIGNMENT_HITS, _parse_a3m_headers(alignment, q_len), key=lambda hit: hit["e_value"]
                    )
    # Preserve UniRef precedence for ties, regardless of archive order.
    hits = [hit for name in names for hit in by_name.get(name, ())]
    return sorted(hits, key=lambda hit: hit["e_value"])[:MAX_ALIGNMENT_HITS]


def search_mmseqs2_colabfold(
    sequence_or_fasta_path: str,
    include_mgnify: bool = False,
    poll_interval: float = 10.0,
    timeout_secs: int = POLLING_TIMEOUT,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Run a full submit-poll-download-parse pipeline.

    Returns (hits, metadata) where hits is a list of dicts (sorted by e_value,
    capped at MAX_ALIGNMENT_HITS) and metadata describes the run.
    """
    sequence = _normalize_sequence(sequence_or_fasta_path)
    q_len = len(sequence)

    sess = _session()
    payload = urllib.parse.urlencode({"q": f">Query_1\n{sequence}\n", "mode": "all"})

    resp = sess.post(
        f"{COLABFOLD_HOST}/ticket/msa",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=60,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"ColabFold MSA submit failed [{resp.status_code}]: {resp.text[:500]}")
    ticket = resp.json()
    ticket_id = ticket.get("id")
    if not ticket_id:
        status = ticket.get("status", "UNKNOWN")
        raise RuntimeError(f"ColabFold submission rejected: status={status} payload={ticket}")

    start = time.monotonic()
    while time.monotonic() - start < timeout_secs:
        sresp = sess.get(f"{COLABFOLD_HOST}/ticket/{ticket_id}", timeout=30)
        if sresp.status_code != 200:
            raise RuntimeError(f"ColabFold status check failed [{sresp.status_code}]: {sresp.text[:200]}")
        state = sresp.json().get("status", "UNKNOWN")
        if state == "COMPLETE":
            break
        if state in ("ERROR", "MAINTENANCE"):
            raise RuntimeError(f"ColabFold MMseqs2 job {ticket_id} failed with status: {state}")
        time.sleep(poll_interval)
    else:
        raise TimeoutError(f"ColabFold MMseqs2 job {ticket_id} did not complete within {timeout_secs}s")

    with sess.get(f"{COLABFOLD_HOST}/result/download/{ticket_id}", timeout=120, stream=True) as result:
        result.raw.decode_content = True
        if result.status_code != 200:
            detail = result.raw.read(200).decode("utf-8", errors="replace")
            raise RuntimeError(f"ColabFold result download failed [{result.status_code}]: {detail}")
        all_hits = _read_result_hits(result.raw, q_len, include_mgnify)

    meta = {
        "engine": "MMseqs2 (ColabFold)",
        "ticket_id": ticket_id,
        "query_length": q_len,
        "hit_count": len(all_hits),
        "include_mgnify": include_mgnify,
    }
    return all_hits, meta


__all__ = ["COLABFOLD_HOST", "MAX_ALIGNMENT_HITS", "search_mmseqs2_colabfold"]
