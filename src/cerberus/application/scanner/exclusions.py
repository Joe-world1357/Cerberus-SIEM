"""Validated scan exclusions (FR-P3-010).

Patterns are shell-style globs matched against the target-relative path, the full path,
and individual path components. The format is deliberately small and visible rather than
a hidden ignore-file convention.
"""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Sequence
from pathlib import Path

MAX_PATTERN_LENGTH = 512
_SPLIT_RE = re.compile(r"[\n,;]+")


class ExclusionError(ValueError):
    """A configured exclusion pattern is not usable."""


def parse_exclusion_text(text: str) -> tuple[str, ...]:
    """Split a user-entered comma/newline/semicolon list into raw patterns."""
    if not isinstance(text, str):
        raise ExclusionError("exclusions must be text")
    return tuple(part.strip() for part in _SPLIT_RE.split(text) if part.strip())


def normalize_exclusions(patterns: Sequence[str]) -> tuple[str, ...]:
    """Validate, normalise, and de-duplicate exclusion globs.

    Empty values are dropped, because an empty line in a text field is not a pattern.
    A value that is only whitespace is treated the same way. Control characters and
    overlong patterns are rejected explicitly.
    """
    if isinstance(patterns, str):
        raw: Sequence[str] = parse_exclusion_text(patterns)
    else:
        raw = patterns

    normalized: list[str] = []
    seen: set[str] = set()
    for value in raw:
        if not isinstance(value, str):
            raise ExclusionError("each exclusion must be a string")
        pattern = value.strip().replace("\\", "/")
        if not pattern:
            continue
        if "\x00" in pattern or any(ord(char) < 32 for char in pattern):
            raise ExclusionError("exclusions must not contain control characters")
        if len(pattern) > MAX_PATTERN_LENGTH:
            raise ExclusionError(
                f"exclusion is longer than {MAX_PATTERN_LENGTH} characters"
            )
        if pattern == "/":
            raise ExclusionError("the filesystem root cannot be excluded")
        while pattern.startswith("./"):
            pattern = pattern[2:]
        pattern = pattern.rstrip("/")
        if not pattern:
            raise ExclusionError("the filesystem root cannot be excluded")
        if pattern not in seen:
            seen.add(pattern)
            normalized.append(pattern)
    return tuple(normalized)


def is_excluded(path: Path, root: Path, patterns: Sequence[str]) -> bool:
    """Return ``True`` when *path* matches any configured exclusion."""
    if not patterns:
        return False
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = path.as_posix()
    full = path.as_posix()
    components = tuple(part for part in relative.split("/") if part)
    suffixes = {
        "/".join(components[index:]) for index in range(1, len(components))
    }

    for pattern in patterns:
        if "/" in pattern:
            if (
                fnmatch.fnmatchcase(relative, pattern)
                or fnmatch.fnmatchcase(full, pattern)
                or any(fnmatch.fnmatchcase(suffix, pattern) for suffix in suffixes)
            ):
                return True
        elif any(fnmatch.fnmatchcase(part, pattern) for part in components):
            return True
    return False


def exclusion_label(patterns: Sequence[str]) -> str:
    """Human-readable summary used by the UI and scan summaries."""
    if not patterns:
        return "No exclusions configured"
    if len(patterns) == 1:
        return f"1 exclusion active: {patterns[0]}"
    preview = ", ".join(patterns[:3])
    if len(patterns) > 3:
        preview += ", ..."
    return f"{len(patterns)} exclusions active: {preview}"
