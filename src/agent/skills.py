"""
Skills middleware: load SKILL.md metadata and content for CB/MLS.

Discovers two roots:
  1. VenusFactory2 native: ``src/agent/skills/``
  2. scientific-agent-skills (optional submodule):
     ``src/agent/skills/vendor/scientific-agent-skills/skills/``

On name collisions, VF2 keeps the bare ``skill_id``; the scientific package is
registered as ``sas_<dirname>`` so the full upstream library stays addressable.
"""
from __future__ import annotations

import functools
import hashlib
import json
import re
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, List, Optional, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
_VF_SKILLS_DIR = Path(__file__).resolve().parent / "skills"
_SAS_SKILLS_DIR = _REPO_ROOT / "src" / "agent" / "skills" / "vendor" / "scientific-agent-skills" / "skills"
# Back-compat alias used by older callers/tests.
from agent.rsi.engine.context import get_resources as _get_research_resources
from agent.skill_intent import suggest_guides

_research_resources = _get_research_resources()
if _research_resources is not None:
    _VF_SKILLS_DIR = _research_resources.skills
    # Third-party skills must be explicitly copied into this version's root.
    _SAS_SKILLS_DIR = _research_resources.workspace / "disabled_external_skills"
_SKILLS_DIR = _VF_SKILLS_DIR

_SAS_PREFIX = "sas_"
_MAX_SKILL_BYTES = 1024 * 1024

# Agent Skills top-level frontmatter keys (closed set). VF2 extras go under metadata.
_ALLOWED_TOP_LEVEL = {
    "name",
    "description",
    "license",
    "compatibility",
    "allowed-tools",
    "metadata",
}


def _parse_frontmatter(text: str) -> Dict[str, Any]:
    """Parse YAML-like frontmatter between first --- and second ---.

    Handles three forms:
      key: value                       — single-line scalar
      key: >-                          — YAML folded scalar (lines joined with spaces, no final newline)
        line1
        line2
      key: >                           — YAML folded scalar (lines joined with spaces, trailing newline)
        line1
    Also collects indented `metadata:` block keys into metadata.<key>.
    """
    out: Dict[str, Any] = {}
    if not text.strip().startswith("---"):
        return out
    parts = text.split("---", 2)
    if len(parts) < 3:
        return out
    lines = parts[1].strip().splitlines()

    i = 0
    in_metadata = False
    metadata: Dict[str, str] = {}
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if in_metadata and indent > 0 and ":" in stripped:
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip().strip("'\"").strip()
            if key:
                metadata[key] = value
            i += 1
            continue
        if in_metadata and indent == 0:
            in_metadata = False

        if ":" not in stripped:
            i += 1
            continue
        key, _, value = stripped.partition(":")
        key = key.strip()
        value = value.strip()
        if key == "metadata" and (not value or value in ("|", ">", ">-")):
            in_metadata = True
            i += 1
            continue
        # Folded scalar: collect indented continuation lines
        if value in (">", ">-", "|", "|-"):
            collected: List[str] = []
            base_indent = None
            j = i + 1
            while j < len(lines):
                cont = lines[j]
                if not cont.strip():
                    j += 1
                    continue
                cont_indent = len(cont) - len(cont.lstrip())
                if base_indent is None:
                    base_indent = cont_indent
                if cont_indent < base_indent or cont_indent == 0:
                    break
                collected.append(cont.strip())
                j += 1
            joined = " ".join(collected).strip().strip("'\"").strip()
            if key:
                out[key] = joined
            i = j
            continue
        # Single-line scalar
        value = value.strip("'\"").strip()
        if key and value:
            out[key] = value
        i += 1
    if metadata:
        out["metadata"] = metadata
    return out


# Whitelist aliases so nature_* manifests can load shared fragments without
# arbitrary path traversal. Legacy manifests used ``../_shared/``; the on-disk
# directory is ``_shared_nature/``.
_SHARED_PATH_ALIASES = (
    ("../_shared/", "_shared_nature/"),
    ("../_shared_nature/", "_shared_nature/"),
    ("_shared_nature/", "_shared_nature/"),
)


def _scientific_skills_dir() -> Optional[Path]:
    if _SAS_SKILLS_DIR.is_dir():
        return _SAS_SKILLS_DIR.resolve()
    return None


def _skill_roots() -> List[Tuple[str, Path]]:
    """Ordered roots: VF2 first, then scientific-agent-skills if present."""
    roots: List[Tuple[str, Path]] = []
    if _VF_SKILLS_DIR.is_dir():
        roots.append(("venusfactory", _VF_SKILLS_DIR.resolve()))
    sas = _scientific_skills_dir()
    if sas is not None:
        roots.append(("scientific", sas))
    return roots


@functools.lru_cache(maxsize=1)
def _skill_id_to_root() -> Dict[str, Path]:
    """Map public skill_id → absolute package directory."""
    mapping: Dict[str, Path] = {}
    claimed: set[str] = set()
    for source, root in _skill_roots():
        for path in sorted(root.iterdir()):
            if not path.is_dir() or path.name.startswith("_"):
                continue
            package = path.resolve()
            if (not package.is_relative_to(root) or package == root
                    or _contained_file(package, package / "SKILL.md") is None):
                continue
            dirname = path.name
            if source == "venusfactory":
                skill_id = dirname
            elif dirname in claimed:
                skill_id = f"{_SAS_PREFIX}{dirname}"
            else:
                skill_id = dirname
            # Never overwrite a VF2 (or earlier) claim.
            if skill_id in mapping:
                continue
            mapping[skill_id] = package
            claimed.add(dirname)
            claimed.add(skill_id)
    return mapping


def _contained_file(root: Path, path: Path) -> Path | None:
    try:
        resolved = path.resolve(strict=True)
        return resolved if resolved.is_relative_to(root) and resolved.is_file() else None
    except (OSError, RuntimeError, ValueError):
        return None


def _package_root(skill_id: str) -> Path | None:
    if not isinstance(skill_id, str) or not skill_id or skill_id.startswith("_") or "/" in skill_id or "\\" in skill_id:
        return None
    root = _skill_id_to_root().get(skill_id)
    if root is None:
        return None
    try:
        # Cached paths must not acquire a new symlink target after discovery.
        if root.resolve(strict=True) != root or not root.is_dir():
            return None
    except (OSError, RuntimeError):
        return None
    if not any(root != base and root.is_relative_to(base) for _, base in _skill_roots()):
        return None
    return root


def resolve_skill_path(skill_id: str, relative_path: Optional[str] = None) -> Optional[Path]:
    """Resolve only a package resource or an explicitly allowed shared fragment."""
    root = _package_root(skill_id)
    if root is None:
        return None
    if relative_path is None or relative_path in ("", "SKILL.md"):
        return _contained_file(root, root / "SKILL.md")
    if not isinstance(relative_path, str) or "\0" in relative_path:
        return None
    raw = relative_path.replace("\\", "/")
    if Path(raw).is_absolute() or PureWindowsPath(raw).drive:
        return None
    while raw.startswith("./"):
        raw = raw[2:]
    vf_root = _VF_SKILLS_DIR.resolve()
    if root.parent == vf_root:
        for prefix, _ in _SHARED_PATH_ALIASES:
            if not raw.startswith(prefix):
                continue
            suffix = Path(raw[len(prefix):])
            if suffix.is_absolute() or ".." in suffix.parts:
                return None
            shared_root = (vf_root / "_shared_nature").resolve()
            if shared_root == vf_root or not shared_root.is_relative_to(vf_root):
                return None
            return _contained_file(shared_root, shared_root / suffix)
    relative = Path(raw)
    if relative.is_absolute() or ".." in relative.parts:
        return None
    return _contained_file(root, root / relative)


def _read_frontmatter(stream) -> bytes:
    """Read only the optional header when building the index."""
    lines = []
    remaining = 16 * 1024
    while remaining:
        line = stream.readline(remaining)
        if not line:
            break
        remaining -= len(line)
        if not lines and not line.strip():
            continue
        if not lines and line.strip() != b"---":
            break
        lines.append(line)
        if len(lines) > 1 and line.strip() == b"---":
            return b"".join(lines)
    # A guide without a complete, bounded header is still searchable by ID.
    return b""


def _read_skill_file(path: Path, *, header_only: bool = False) -> str | None:
    # Both the index and the selected guide use the same scoped, no-follow read.
    from utils.scoped_files import open_file, read_bytes

    for _, root in _skill_roots():
        if path.is_relative_to(root):
            try:
                relative = path.relative_to(root).as_posix()
                if header_only:
                    with open_file(root, relative, max_bytes=_MAX_SKILL_BYTES) as stream:
                        return _read_frontmatter(stream).decode("utf-8")
                return read_bytes(root, relative, max_bytes=_MAX_SKILL_BYTES).decode("utf-8")
            except (OSError, ValueError, RuntimeError, UnicodeError):
                return None
    return None


def get_skill_root(skill_id: str) -> Optional[str]:
    """Return the authorized package root for host-side resource loading only."""
    root = _package_root(skill_id)
    if root is not None and _contained_file(root, root / "SKILL.md") is not None:
        return str(root)
    return None


def _rel_skill_md_path(skill_md: Path) -> str:
    try:
        return str(skill_md.resolve().relative_to(_REPO_ROOT))
    except ValueError:
        return str(skill_md)


@functools.lru_cache(maxsize=1)
def get_skills_metadata() -> List[Dict[str, Any]]:
    """
    Discover SKILL.md under VF2 + scientific-agent-skills roots.

    Each dict: skill_id, name, description, path, version, license,
    name_matches_dir, source (venusfactory|scientific).
    """
    result: List[Dict[str, Any]] = []
    id_map = _skill_id_to_root()
    # Invert root→source for tagging
    root_source: Dict[str, str] = {}
    for source, root in _skill_roots():
        root_source[str(root.resolve())] = source

    for skill_id, pkg in sorted(id_map.items(), key=lambda kv: kv[0]):
        skill_md = pkg / "SKILL.md"
        path = resolve_skill_path(skill_id)
        raw = _read_skill_file(path, header_only=True) if path is not None else None
        if raw is None:
            continue
        meta = _parse_frontmatter(raw)
        nested = meta.get("metadata") if isinstance(meta.get("metadata"), dict) else {}
        name = meta.get("name", skill_id)
        source = root_source.get(str(pkg.parent.resolve()), "venusfactory")
        # pkg.parent is skills root; for VF2 pkg is under _VF_SKILLS_DIR
        if _SAS_SKILLS_DIR.is_dir() and pkg.resolve().is_relative_to(_SAS_SKILLS_DIR.resolve()):
            source = "scientific"
        elif pkg.parent.resolve() == _VF_SKILLS_DIR.resolve():
            source = "venusfactory"
        result.append({
            "skill_id": skill_id,
            "name": name,
            "description": meta.get("description", ""),
            "path": _rel_skill_md_path(skill_md),
            "version": nested.get("version") or meta.get("version", ""),
            "license": meta.get("license", ""),
            "name_matches_dir": name == skill_id or name == pkg.name,
            "source": source,
            "dirname": pkg.name,
        })
    return result


@functools.lru_cache(maxsize=1)
def get_skills_metadata_string() -> str:
    """Keep the legacy planner's ID check without putting descriptions in prompts."""
    items = get_skills_metadata()
    if not items:
        return "(No skills loaded.)"
    lines = [get_skills_catalog_for_agent()]
    remaining = 6144 - len(lines[0].encode())
    # The legacy skill-first check recognizes these literal skill_id markers.
    for item in sorted(items, key=lambda row: row.get("source") != "venusfactory"):
        line = "skill_id: `" + item["skill_id"] + "`"
        cost = 1 + len(line.encode())
        if cost > remaining:
            break
        remaining -= cost
        lines.append(line)
    return "\n".join(lines)


@functools.lru_cache(maxsize=1)
def get_skills_catalog_for_agent() -> str:
    """Discover skills on demand instead of embedding the reference library."""
    return ("Skills are reference workflows. Check tool access. Use list_skills(query=task) "
            "then read_skill(skill_id). To continue, reuse relative_path and version "
            "with offset=next_offset until null.")


def get_skill_content(skill_id: str, relative_path: Optional[str] = None) -> Optional[str]:
    """
    Return content of a file inside the skill package.
    Default relative_path is SKILL.md. MLS may request references/, static/, manifest.yaml.
    """
    path = resolve_skill_path(skill_id, relative_path)
    if path is None:
        return None
    return _read_skill_file(path)


def list_skill_ids() -> List[str]:
    """Return list of available skill_id values."""
    return [m["skill_id"] for m in get_skills_metadata()]


_MAX_PAGE_BYTES = 8192
_MAX_PAGE_CHARS = 6000


def _response_size(response: Dict[str, Any]) -> int:
    """Measure the same UTF-8 JSON payload both tool adapters send."""
    return len(json.dumps(response, ensure_ascii=False).encode("utf-8"))


def build_read_skill_response(
    skill_id: str,
    relative_path: Optional[str] = None,
    offset: int = 0,
    limit: int = _MAX_PAGE_CHARS,
    version: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a resumable, byte-bounded page with Unicode character offsets."""
    if (type(offset) is not int or not 0 <= offset <= _MAX_SKILL_BYTES
            or type(limit) is not int or not 1 <= limit <= _MAX_PAGE_CHARS
            or (version is not None and (not isinstance(version, str) or len(version) != 64))):
        return {"success": False, "error": "Use a nonnegative offset, limit 1–6000 and the returned version."}
    if relative_path is not None and (not isinstance(relative_path, str) or len(relative_path) > 1024):
        return {"success": False, "error": "Use a relative resource path up to 1024 characters."}
    root = _package_root(skill_id)
    if root is None:
        return {
            "success": False,
            "error": "Unknown or unavailable skill_id.",
            "next_step": "Search list_skills(query=task, limit=10), then read the selected skill_id.",
        }
    content = get_skill_content(skill_id, relative_path)
    if content is None:
        return {
            "success": False,
            "error": "Could not read the requested skill resource.",
            "skill_id": skill_id,
            "next_step": "Use a relative resource path from the selected guide, or search list_skills.",
        }
    current = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if version is not None and version != current:
        return {"success": False, "error": "Guide changed. Restart at offset 0 without a version."}
    if offset > len(content):
        return {"success": False, "error": "Offset exceeds the length of the selected resource."}

    sas = _scientific_skills_dir()
    result = {
        "success": True, "skill_id": skill_id, "relative_path": relative_path or "SKILL.md",
        "source": "scientific" if sas is not None and root.is_relative_to(sas) else "venusfactory",
        "version": current, "offset": offset, "total_chars": len(content),
    }

    def page(end: int) -> Dict[str, Any]:
        return {**result, "next_offset": end if end < len(content) else None, "content": content[offset:end]}

    end = min(offset + limit, len(content))
    candidate = page(end)
    if _response_size(candidate) <= _MAX_PAGE_BYTES:
        return candidate
    # Escapes, punctuation and multi-byte characters cost different amounts.
    # Split only at character boundaries and never return an empty continuation.
    lo, hi = offset, end - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _response_size(page(mid)) <= _MAX_PAGE_BYTES:
            lo = mid
        else:
            hi = mid - 1
    if lo == offset:
        return {"success": False, "error": "Use a shorter resource path."}
    return page(lo)


# These phrases rank documentation only. They never grant access to tools.
_PAPERS = ("literature", "article", "articles", "paper", "papers", "bibliographic", "manuscript",
           "manuscripts", "scholarly works", "abstracts", "文献", "论文", "稿件", "文稿")
_DATABASES = ("database", "databases", "数据库")
# The shared tool matcher omits platform-wide terms from compound tasks.
# When one is the entire subject of a guide lookup, match real metadata.
_TOPICS = (("protein", "proteins", "蛋白", "蛋白质"),
           ("model", "models", "模型"), ("tool", "tools", "工具"), ("scientist", "科学家"))
_SKILL_ALIASES = (
    ("literature review", "literature-review", "systematic review", "systematic literature review",
     "系统综述", "系统性综述", "文献综述", "系统评价"),
    ("peer review", "peer-review", "同行评审", "同行评议"),
    ("citation", "citations", "bibliography", "bibliographies", "reference", "references",
     "引用", "引文", "参考文献", "参考书目"),
    ("figure", "figures", "chart", "charts", "plotting", "visualization", "可视化", "绘图", "图表", "作图", "插图"),
    ("writing", "write", "drafting", "写作", "撰写"),
    ("polishing", "polish", "proofreading", "proofread", "润色", "校对"),
    _DATABASES, _PAPERS,
)

# Remove request framing while keeping content words as required constraints.
# In particular, a miss on a named source must not be silently broadened.
_REQUEST = re.compile(
    r"\b(?:find|look up|search(?: for)?|please|help|my|using|from|into)\b"
    r"|请问|帮我|请|能否|一下|查找|搜寻|检索|查阅|搜索|一篇|一份|相关|(?:从|在)(?=\s*[a-zA-Z])"
    r"|(?<=[a-z0-9])\s*(?:中的?|里的?|的)(?=\s|帮|查|找|搜|文献|论文|相关|$)"
    r"|[查找搜](?=\s*(?:(?:一篇|一份|相关)\s*)*(?:论文|文献|资料))"
)
_ACTIVITY = (
    (r"引用|引文|参考文献|\b(?:references?|citations?|bibliograph\w*)\b",
     r"整理|管理|检查|核对|格式化|\b(?:format|manage|management|check|verify|validate)\b"),
    (r"图|\b(?:figures?|charts?|plots?)\b",
     r"绘制|画|制作|一张|一幅|\b(?:draw|create|make)\b"),
)


def _guide_groups(query):
    from mcp_tools.tools.discovery.matching import query_groups

    text = query.casefold().strip()
    if re.fullmatch(r"[a-z0-9][a-z0-9_.-]*", text) and any(s in text for s in "_-."):
        return [(text,)]
    text = _REQUEST.sub(" ", text)
    text = re.sub(r"\b(?:research|academic)\s+(?=(?:papers?|articles?)\b)", " ", text)
    for trigger, modifiers in _ACTIVITY:
        if re.search(trigger, text):
            text = re.sub(modifiers, " ", text)
    text = re.sub(r"(?<!\S)图(?!\S)", " 图表 ", text)
    text = re.sub(r"(?:公共)?数据库(?:查询)?|\b(?:query\s+(?:a\s+)?)?(?:public\s+)?databases?\b",
                  " database ", text)
    text = re.sub(r"(?:科研|科学|英文)(?=论文|插图|稿件|文稿)", "", text)
    text = re.sub(r"做(?=\s*(?:文献综述|系统综述))", " ", text)
    text = text if text.strip() else query
    groups = query_groups(text, extra_aliases=_SKILL_ALIASES)
    return groups or query_groups(text, extra_aliases=_TOPICS)


def _guide_score(name, description, groups):
    from mcp_tools.tools.discovery.matching import relevance

    title = name.casefold().replace("-", " ").replace("_", " ")
    score = relevance(groups, title, f"{name} {title} {description}")
    if score is None:
        return None
    # Prefer a named source over a guide mentioning that source in its summary.
    if any(title in group for group in groups):
        score += 8
    if groups in ([_PAPERS], [_DATABASES]) and "lookup" in title.split() and score >= 4:
        score += 4
    return score


def build_list_skills_response(query: str = "", limit: int = 10, offset: int = 0) -> Dict[str, Any]:
    """One summary per result. Resume at the returned offset, even for byte-limited pages."""
    if (not isinstance(query, str) or len(query) > 200 or type(limit) is not int
            or not 1 <= limit <= 30 or type(offset) is not int or offset < 0):
        return {"success": False, "error": "Use query up to 200 characters, limit 1–30 and a nonnegative offset."}
    term = query.casefold().strip()
    groups = _guide_groups(term)
    found = []
    catalog = get_skills_metadata()
    for item in catalog:
        name = item["skill_id"]
        description = str(item.get("description", ""))
        if term and name.casefold() == term:
            score = 0
        elif term and not groups:
            continue
        else:
            score = _guide_score(name, description, groups)
        if score is not None:
            found.append((score, item))
    if term and not found:
        found = suggest_guides(query, catalog)
    found.sort(key=lambda row: (row[1]["skill_id"].casefold() != term, -row[0], row[1]["skill_id"]))
    page = [
        {"skill_id": item["skill_id"], "description": str(item.get("description", ""))[:180],
         "source": item.get("source", "venusfactory")}
        for _, item in found[offset:offset + limit]
    ]
    while True:
        ids = [row["skill_id"] for row in page]
        end = offset + len(page)
        # Retain the two legacy ID views without duplicating descriptions.
        result = {"success": True, "items": page, "skills": "\n".join(ids), "available_ids": ids,
                  "total": len(found), "next_offset": end if end < len(found) else None}
        if term and not found:
            result["next_step"] = ("No matching guide. Try a shorter keyword or check the tool "
                                   "directory for an executable search.")
        if _response_size(result) <= _MAX_PAGE_BYTES:
            return result
        if len(page) < 2:
            return {"success": False, "error": "Skill metadata is too large for one page."}
        page.pop()


def invalidate_skills_cache() -> None:
    """Clear cached skills metadata. Call after adding/removing skills at runtime."""
    _skill_id_to_root.cache_clear()
    get_skills_metadata.cache_clear()
    get_skills_metadata_string.cache_clear()
    get_skills_catalog_for_agent.cache_clear()
