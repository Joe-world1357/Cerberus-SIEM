"""Local file scanner: traversal, hashing, exclusions, and IFileScanner (Phase 3)."""

from .exclusions import (
    ExclusionError,
    exclusion_label,
    is_excluded,
    normalize_exclusions,
    parse_exclusion_text,
)
from .hashing import sha256_file
from .local_scanner import LocalFileScanner
from .protocols import EngineClient

__all__ = [
    "EngineClient",
    "ExclusionError",
    "LocalFileScanner",
    "exclusion_label",
    "is_excluded",
    "normalize_exclusions",
    "parse_exclusion_text",
    "sha256_file",
]
