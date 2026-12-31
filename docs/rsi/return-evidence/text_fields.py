"""Read text from indexed fields without rendering, evaluating or fetching markup."""
from html.parser import HTMLParser
import re

from archive_client import need

IGNORE = frozenset(("script", "style", "title", "label", "h1", "h2", "h3", "h4", "h5", "h6"))
BOUNDARY = frozenset(("abstract", "sec", "section", "div", "p", "br", "li", "hr", "tr", "td", "ul", "ol",
                      "table", "fig", "caption"))
MARK = re.compile(r"\bkey\s*words?\s*[:\uFF1A]", flags=re.I)
COPY = re.compile(r"^\s*(?:©|copyright\b|\(c\)\s*\d{4}|all rights reserved\b)", flags=re.I)


class Read(HTMLParser):
    def __init__(self, abstract):
        super().__init__(convert_charrefs=True)
        self.abstract = abstract
        self.parts, self.buffer, self.suppressed = [], [], []

    def boundary(self):
        text = "".join(self.buffer).strip()
        if text:
            self.parts.append(text)
        self.buffer.clear()

    def handle_starttag(self, tag, attrs):
        tag = tag.rsplit(":", 1)[-1]
        if tag in IGNORE and (self.abstract or tag in ("script", "style")):
            self.boundary()
            self.suppressed.append([tag, []])
        elif tag in BOUNDARY:
            self.boundary()

    def handle_endtag(self, tag):
        tag = tag.rsplit(":", 1)[-1]
        if self.suppressed and tag == self.suppressed[-1][0]:
            _, heading = self.suppressed.pop()
            if self.abstract and re.fullmatch(r"key\s*words?\s*[:\uFF1A]?", "".join(heading).strip(), re.I):
                self.parts.append("Keywords:")
        elif tag in BOUNDARY:
            self.boundary()

    def handle_data(self, text):
        if self.suppressed:
            self.suppressed[-1][1].append(text)
        else:
            self.buffer.append(text)


def fragments(text, abstract=False):
    need(isinstance(text, str))
    node = Read(abstract)
    node.feed(text)
    node.close()
    node.boundary()
    if not abstract:
        return node.parts
    lines = []
    for item in node.parts:
        for part in item.splitlines():
            part = part.strip()
            if not part or COPY.search(part):
                continue
            match = MARK.search(part)
            if match:
                start = part[:match.start()].strip()
                if start:
                    lines.append(start)
                return lines
            lines.append(part)
    return lines


def clean(text):
    return " ".join(fragments(text or ""))


def abstract(record):
    return fragments(record.get("abstractText") or "", abstract=True)
