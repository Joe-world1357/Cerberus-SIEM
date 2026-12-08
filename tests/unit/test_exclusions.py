"""Validated scan exclusions (FR-P3-010)."""

from __future__ import annotations

from pathlib import Path

import pytest

from cerberus.application.scanner.exclusions import (
    ExclusionError,
    exclusion_label,
    is_excluded,
    normalize_exclusions,
    parse_exclusion_text,
)


@pytest.mark.unit
def test_parse_exclusion_text_splits_and_trims() -> None:
    assert parse_exclusion_text("*.tmp, node_modules;\n/cache") == (
        "*.tmp",
        "node_modules",
        "/cache",
    )


@pytest.mark.unit
def test_normalize_exclusions_cleans_and_deduplicates() -> None:
    assert normalize_exclusions([" node_modules/ ", "", "*.tmp", "*.tmp", "./cache/"]) == (
        "node_modules",
        "*.tmp",
        "cache",
    )
    assert normalize_exclusions("a,b") == ("a", "b")
    assert normalize_exclusions(()) == ()


@pytest.mark.unit
@pytest.mark.parametrize(
    "pattern",
    ["/", "bad\x00pattern", "line\nbreak", "x" * 600],
)
def test_normalize_exclusions_rejects_invalid_patterns(pattern: str) -> None:
    with pytest.raises(ExclusionError):
        normalize_exclusions([pattern])


@pytest.mark.unit
def test_normalize_exclusions_rejects_non_strings() -> None:
    with pytest.raises(ExclusionError):
        normalize_exclusions([1])  # type: ignore[list-item]


@pytest.mark.unit
def test_exclusions_match_components_and_relative_paths(tmp_path: Path) -> None:
    root = tmp_path / "root"
    nested = root / "node_modules" / "pkg" / "index.js"
    nested.parent.mkdir(parents=True)
    nested.write_text("x", encoding="utf-8")

    assert is_excluded(nested, root, ["node_modules"])
    assert is_excluded(nested, root, ["pkg/*.js"])
    assert is_excluded(nested, root, ["**/index.js"])
    assert not is_excluded(nested, root, ["*.tmp"])
    assert not is_excluded(nested, root, ())


@pytest.mark.unit
def test_exclusion_label_is_explicit() -> None:
    assert exclusion_label(()) == "No exclusions configured"
    assert exclusion_label(["*.tmp"]).startswith("1 exclusion active")
    label = exclusion_label(["a", "b", "c", "d"])
    assert label.startswith("4 exclusions active")
    assert label.endswith("...")
