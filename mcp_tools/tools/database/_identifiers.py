"""Input normalization shared by HTTP and MCP without framework imports."""

from typing import List, Union


def split_identifiers(identifiers: str) -> Union[str, List[str]]:
    """Return a scalar for one token and preserve the all-empty legacy fallback."""
    parts = [part.strip() for part in identifiers.split(",") if part.strip()]
    if len(parts) > 1:
        return parts
    return parts[0] if parts else identifiers.strip()
