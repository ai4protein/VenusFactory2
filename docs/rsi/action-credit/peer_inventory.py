"""Summarize eLife XML paths from git ls-tree --name-only on standard input."""

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable

COMMIT = "3047fb5c159447c04242a5675d74024d6fa4678a"
XML_SHA256 = "1e9d78aca38585009fd1e65849b9586c767495e4f5a3e2f9d9892b2043e154c2"
XML_PATH = re.compile(
    r"(?:(articles)/elife-|preprints/elife-preprint-)([0-9]+)-v([1-9][0-9]*)\.xml"
)


def inventory(lines: Iterable[str]) -> dict:
    """Group numeric manuscript identifiers separately within each directory."""
    articles = defaultdict(set)
    preprints = defaultdict(set)
    paths = []
    for line in lines:
        path = line.rstrip("\r\n")
        if not path.endswith(".xml"):
            continue
        match = XML_PATH.fullmatch(path)
        if match is None:
            raise ValueError("unexpected XML path format")
        article, identifier, version = match.groups()
        versions = (articles if article else preprints)[int(identifier)]
        number = int(version)
        if number in versions:
            raise ValueError("duplicate identifier and version within a directory")
        versions.add(number)
        paths.append(path)

    if not articles or not preprints:
        raise ValueError("both XML directories are required")
    paired = preprints.keys() & articles.keys()
    revised = {i for i, vs in preprints.items() if {1, 2} <= vs}
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update((path + "\n").encode("ascii"))
    return {
        "xml_sha256": digest.hexdigest(),
        "xml_paths": len(paths),
        "article_paths": sum(map(len, articles.values())),
        "article_ids": len(articles),
        "preprint_paths": sum(map(len, preprints.values())),
        "preprint_ids": len(preprints),
        "preprint_version_histogram": dict(Counter(map(len, preprints.values()))),
        "preprint_ids_contiguous_from_v1": sum(
            min(vs) == 1 and max(vs) == len(vs) for vs in preprints.values()
        ),
        "paired_ids": len(paired),
        "paired_ids_with_both_v1": sum(
            1 in articles[i] and 1 in preprints[i] for i in paired
        ),
        "preprint_ids_with_v1_v2": len(revised),
        "paired_ids_with_preprint_v1_v2": len(revised & paired),
        "unpaired_ids_with_preprint_v1_v2": len(revised - paired),
        "preprint_ids_without_article": len(preprints) - len(paired),
    }


if __name__ == "__main__":
    try:
        counts = inventory(sys.stdin)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    if counts["xml_sha256"] != XML_SHA256:
        raise SystemExit("XML path inventory differs from the pinned snapshot")
    print(json.dumps({"reference_commit": COMMIT, **counts}, indent=2, sort_keys=True))
