"""Read title and accession metadata from the two versioned archives.

No extraction to the file system. The XML and ZIP readers accept only the
published inputs with the byte commitments below.
"""
from collections import Counter
import io
from pathlib import PurePosixPath
import re
import tarfile
import xml.etree.ElementTree as xml
from zipfile import ZipFile

import index_inputs as i

GENIA = "85b2aede313308c33783ba508d054d0af0ff9c7e48490f0db5168a9f88d74d1c"
PROGENE = "8d611ed092e4849319c39a51be56f1e2d889e350d6c028635220f8ae0a5d807d"
DIRECTORY = "7f14aea1263fe09d1d946fde32ba09c6d907750a4e0a5a8f14489d6b82dbebcc"
SIZE = 24926113383
CENTRAL = 24915084530
START = 12976717346
STOP = 13008775426
HALF = (START + STOP) // 2
ROOT = "progene/progene_corpus/"
INTAKE = "78ff2797835599fbea7f2786fe31bcceb98986a7989c086f0bb8507c8d341b2e"


def folder():
    return i.home() / "source2"


def genia():
    source = i.read(folder() / "genia3.tgz", GENIA)
    with tarfile.open(fileobj=io.BytesIO(source), mode="r:gz") as archive:
        with archive.extractfile("GENIA_term_3.02/GENIAcorpus3.02.xml") as stream:
            root = xml.fromstring(stream.read())
    articles = list(root.iter("article"))
    i.need(len(articles) == 2000)
    return articles


def article_title(article):
    return " ".join("".join(s.itertext()) for s in article.findall("title/sentence")).strip()


def genia_titles():
    result = []
    for position, article in enumerate(genia()):
        origin = article.findtext("articleinfo/bibliomisc")
        title = article_title(article)
        i.need(title and re.fullmatch("MEDLINE:[0-9]{8}", origin))
        result.append(dict(group="Genia", index=position, origin=origin, title=title, number=""))
    i.need(len({t["origin"] for t in result}) == 1999)
    return result


class Regions(io.RawIOBase):
    """Seek on two disjoint local slices. No network reads on a cache miss."""
    def __init__(self, regions):
        super().__init__()
        self.regions = regions
        self.offset = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.offset

    def seek(self, where, whence=0):
        i.need(whence in (0, 1, 2))
        target = where + (0, self.offset, SIZE)[whence]
        i.need(0 <= target <= SIZE, "outside archive")
        self.offset = target
        return self.offset

    def read(self, size=-1):
        end = SIZE if size < 0 else min(SIZE, self.offset + size)
        if end == self.offset:
            return b""
        for start, data in self.regions:
            if start <= self.offset and end <= start + len(data):
                part = data[self.offset - start:end - start]
                self.offset = end
                return part
        raise ValueError("outside permitted corpus and directory")


def corpus():
    def part(start, end):
        data = i.read(folder() / f"part-{start}-{end}.dat")
        i.need(len(data) == end - start)
        return data

    directory = part(CENTRAL, SIZE)
    data = part(START, HALF) + part(HALF, STOP)
    i.need(i.sha(directory) == DIRECTORY and i.sha(data) == PROGENE, "archive")
    return ZipFile(Regions(((START, data), (CENTRAL, directory))))


def progene_files(archive):
    names = [r.filename for r in archive.infolist() if START <= r.header_offset < STOP]
    i.need(len(names) == len(set(names)) == 66202 and all(n.startswith(ROOT) for n in names))
    files = {}
    urls = {}
    for name in names:
        t = PurePosixPath(name)
        if name.endswith("/Basedata.uri"):
            key = i.accession(archive.read(name).decode("utf-8").strip())
            i.need(key not in urls)
            urls[key] = name
        elif "/iob/" in name and name.endswith(".iob"):
            key = i.accession(t.stem)
            i.need(key not in files)
            files[key] = name
    i.need(len(files) == 3308 and files.keys() == urls.keys())
    return [(key, files[key], urls[key]) for key in sorted(files)]


def text_check(archive, name, uri):
    group = PurePosixPath(name).parts[2]
    i.need(group == PurePosixPath(uri).parts[2])
    words = [s.text or "" for s in xml.fromstring(archive.read(uri[:-4] + "/Basedata.xml"))]
    lines = archive.read(name).decode("utf-8").splitlines()
    tokens = [line.split()[0] for line in lines if line.strip()]
    i.need(words and tokens == words, "two tokenisations disagree")
    first = []
    for line in lines:
        if not line.strip():
            break
        first.append(line.split()[0])
    i.need(first)
    return group, words, first


def progene_titles():
    result = []
    with corpus() as archive:
        for k, (number, name, uri) in enumerate(progene_files(archive)):
            group, words, first = text_check(archive, name, uri)
            result.append(dict(group="ProGene", index=k, origin=group, number=number,
                               title=" ".join(first), beginning=" ".join(words[:160])))
    i.need(len(Counter(x["origin"] for x in result)) == 11)
    return result


def ascii_words(value):
    return re.findall("[a-z0-9]+", value.lower())


def sources():
    i.read(i.HERE / "EXPANSION.md", INTAKE)
    return genia_titles() + progene_titles()


if __name__ == "__main__":
    rows = sources()
    print(Counter(x["group"] for x in rows))
    print("ordered input", i.sha(i.pack(rows)))
