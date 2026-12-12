"""Keep citation evidence and links consistent from review through delivery."""
import re


_CODE = re.compile(r"(```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]*`)")
_LINK = re.compile(r"(!?)\[([^\]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)")
_ID = re.compile(r"\[(S\d+)\]")


def split_code(text):
    """Even items are prose, odd items are literal examples."""
    return _CODE.split(text)


def review_blocks(text):
    """Keep fenced examples intact even when they contain blank lines."""
    blocks = [""]
    for index, part in enumerate(split_code(text)):
        if index % 2:
            blocks[-1] += part
        else:
            first, *rest = re.split(r"\n\s*\n", part)
            blocks[-1] += first
            blocks.extend(rest)
    return blocks


def _prose(text):
    def label(match):
        image, name = match.groups()
        # A prelinked source keeps its ID, never the writer's destination.
        if not image and re.fullmatch(r"S\d+", name):
            return "[" + name + "]"
        return name

    return re.sub(r"https?://[^\s<>]+", "", _LINK.sub(label, text))


def citation_prose(text):
    return "".join(_prose(part) for part in split_code(text)[::2])


def cited_ids(text):
    return set(_ID.findall(citation_prose(text)))


def cite_report(text, sources):
    known = {source["id"]: source.get("url") for source in sources}

    def bind(match):
        identity = match[1]
        if identity not in known:
            return "[source unavailable]"
        url = known[identity]
        return f"[{identity}]({url})" if url else match[0]

    parts = split_code(text)
    for index in range(0, len(parts), 2):
        parts[index] = _ID.sub(bind, _prose(parts[index]))
    return "".join(parts)
