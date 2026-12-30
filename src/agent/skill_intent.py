"""Suggest installed guide titles when a full task has no strict directory match.

Queries are already bounded by the caller. Only metadata enters this module.
An empty list preserves the directory's normal no-match response.
"""
from __future__ import annotations

import re
from typing import Any, Sequence

_Guide = dict[str, Any]
_ACADEMIC = re.compile(
    r"论文|文献|稿件|手稿|综述|投稿|期刊|科研|学术|研究(?:成果|报告|方案|计划|方法|摘要|发现)|组会|摘要|分图|引言|参考文献"
    r"|\b(?:papers?|articles?|manuscripts?|stud(?:y|ies)|academic|scientific|research|"
    r"abstracts?|publication|conference|seminar|lab meeting|panels?)\b")
# A failed strict search must not discard a private source or a refusal.
_RESTRICTED = re.compile(
    r"未知|缺失|不存在|不认识|未安装|不支持|找不到的|私有|虚构|内部|本地(?:目录|文档|资料|索引|数据库)"
    r"|不用|不要(?!改[变动])|无[需须]|不需要|别再|先别|避免|禁止"
    r"|\b(?:unknown|missing|unavailable|uninstalled|unsupported|nonexistent|private|internal|"
    r"do not|don['’]t|skip|avoid|exclude)\b")
_GUIDE_TERMS = frozenset("doi dois bibtex pdf ppt pptx apa mla tex latex english chinese".split())
_TASKS = (
    (r"综述|荟萃分析|纳入标准|\b(?:literature review|systematic review|meta-analysis|screen(?:ing)? abstracts)\b",
     ("literature review", "systematic review")),
    (r"审稿|同行评[议审]|\b(?:peer[- ]review(?:er)?|referee report)\b", ("peer review",)),
    (r"引文|引用格式|参考文献|\b(?:bibtex|bibliograph\w*|citation style)\b",
     ("citation management", "bibliography", "citations")),
    (r"统计功效|检验效能|样本量|\b(?:sample size|statistical power|power analysis)\b",
     ("statistical power", "power analysis")),
    (r"统计检验|配对检验|置信区间|假设检验|显著性|\b(?:statistical tests?|confidence intervals?|hypothesis test\w*|p-values?)\b",
     ("statistical analysis", "statistics")),
    (r"基金申请|科研经费|资助申请|\b(?:research (?:grants?|funding)|grant (?:writing|application|budget|proposal)s?)\b",
     ("research grants", "grant writing")),
)
# Ambiguous words such as "slides", "polish" and "figure" need a second cue.
_CONTEXT_TASKS = (
    (r"\breviewers?\b", ("peer review",)),
    (r"幻灯片|学术报告|演示文稿|\b(?:slides?|slide deck|oral presentation)\b", ("scientific slides", "presentations")),
    (r"引用|\b(?:citations?|references?)\b", ("citation management", "bibliography", "citations")),
    (r"润色|校对|改写|\b(?:polish\w*|proofread\w*|copyedit\w*)\b", ("polishing", "scientific writing")),
    (r"图表|插图|分图|图例|主图|绘图|\b(?:figures?|charts?|plotting|plots?)\b", ("figure", "scientific visualization")),
    (r"起草|撰写|写作|写一|写(?:论文|稿件|摘要)|改进|编写|\b(?:writ\w*|draft\w*|edit\w*|revise|rewrite|compose)\b",
     ("scientific writing", "nature writing")),
)
_LOOKUP = re.compile(
    r"检索|定位|搜|查|找|条目|记录|\b(?:find|search\w*|look(?:ing)? (?:for|up)|locate|retrieve|track down|record|entry)\b")


def _task_titles(text: str) -> tuple[str, ...]:
    for pattern, titles in _TASKS:
        if re.search(pattern, text):
            return titles
    lookup = _LOOKUP.search(text)
    if (lookup and re.search(r"数据库|\bdatabases?\b", text)
            and re.search(r"公开|公共|条目|科研|学术|\b(?:public|scientific|research|record|entry)\b", text)):
        return ("database lookup", "database search")
    if re.search(r"\breviewers?\b", text) and re.search(r"\bjournals?\b", text):
        return ("peer review",)
    if _ACADEMIC.search(text):
        for pattern, titles in _CONTEXT_TASKS:
            if re.search(pattern, text):
                return titles
    if lookup and re.search(r"文章|论文|文献|\b(?:papers?|articles?|manuscripts?)\b", text):
        return ("paper lookup", "literature search", "paper search")
    return ()


def _unknown_qualifier(query: str, words: list[str], named: set[str], catalog: Sequence[_Guide]) -> bool:
    """Avoid broadening an unrecognized database, software name or topic."""
    text = query.casefold()
    allowed = named | _GUIDE_TERMS
    chinese = re.search(r"[\u4e00-\u9fff]", text)
    if chinese and set(words) - allowed:
        return True

    # Within a sentence, a capitalized token can denote a specific source.
    for match in re.finditer(r"[a-zA-Z]+", query):
        token = match[0]
        if token.casefold() in allowed or len(token) < 3:
            continue
        prefix = query[:match.start()].rstrip()
        proper = prefix and prefix[-1] not in ".!?:。！？" and token.istitle()
        if token.isupper() or re.search("[a-z][A-Z]", token) or proper:
            return True

    # Lowercase source names also constrain a lookup.
    source = re.search(r"\b(?:search|query|browse)\s+([a-z]+)\s+for\b", text)
    if source and source[1] not in allowed and not re.fullmatch(
            r"papers?|articles?|journals?|literature|databases?|records?|titles?", source[1]):
        return True
    if _LOOKUP.search(text):
        for match in re.finditer(r"\b(?:using|via|through|with|indexed by|named)\s+([a-z]+)", text):
            if match[1] not in allowed and not re.fullmatch(
                    r"an?|the|my|its|their|these|this|titles?|authors?|keywords?|abstracts?", match[1]):
                return True
    if (not chinese and len(words) > 1
            and words[-2] in named | {"about", "via", "using", "from", "on", "in", "with"}):
        last = words[-1]
        if last not in allowed and not any(
                re.search(rf"\b{last}\b", str(m.get("description", "")), re.I) for m in catalog):
            return True
    return False


def suggest_guides(query: str, catalog: Sequence[_Guide]) -> list[tuple[int, _Guide]]:
    """Prefer explicit identifiers, then established task names and their aliases."""
    text = query.strip().casefold()
    if (not text or re.fullmatch(r"[a-z0-9_.-]+", text) or _RESTRICTED.search(text)
            or re.search(r"[_@/\\]|[a-z][0-9]|[0-9][a-z]|[a-z]\.[a-z]", text)):
        return []
    names = {m["skill_id"].casefold(): m for m in catalog}
    words = re.findall(r"[a-z]+", text)
    named = {w for w in words if len(w) >= 4 and w in names}
    if _unknown_qualifier(query, words, named, catalog):
        return []
    if named:
        return [(1, names[name]) for name in sorted(named)]
    tasks = _task_titles(text)
    if not tasks:
        return []
    result = []
    for name, item in names.items():
        title = name.replace("-", " ").replace("_", " ")
        for rank, term in enumerate(tasks):
            if title == term or title.endswith(" " + term):
                result.append((len(tasks) - rank, item))
                break
    return result
