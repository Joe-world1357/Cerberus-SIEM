"""Executable architecture rules (Phase 0 dependency guardrails).

These tests do not prove the design is correct, but they fail the build if a later
phase introduces a forbidden import edge. The SRS forbids UI access to persistence
and privileged operations, and requires the detection engine to be UI-independent.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import cerberus.contracts as contracts

SRC = Path(__file__).resolve().parents[2] / "src"
PACKAGE_ROOT = SRC / "cerberus"

FORBIDDEN: dict[str, tuple[str, ...]] = {
    "cerberus.ui": (
        "cerberus.data",
        "cerberus.integrations",
        "sqlite3",
        "sqlalchemy",
        "subprocess",
    ),
    "cerberus.application": (
        "cerberus.ui",
        "cerberus.data",
        "cerberus.integrations",
        "sqlite3",
        "sqlalchemy",
        "subprocess",
    ),
    "cerberus.domain": (
        "cerberus.contracts",
        "cerberus.application",
        "cerberus.data",
        "cerberus.integrations",
        "cerberus.ui",
    ),
    "cerberus.contracts": (
        "cerberus.application",
        "cerberus.data",
        "cerberus.integrations",
        "cerberus.ui",
        "sqlite3",
        "sqlalchemy",
        "subprocess",
    ),
    "cerberus.data": (
        "cerberus.ui",
        "cerberus.application",
    ),
    "cerberus.integrations": (
        "cerberus.ui",
        "cerberus.application",
    ),
}

REQUIRED_PROTOCOLS = (
    "IFileScanner",
    "IEventCollector",
    "ILogParser",
    "IDetectionEngine",
    "IAlertRepository",
    "IQuarantineManager",
    "IReportGenerator",
    "IReputationProvider",
)


def _module_name(path: Path) -> str:
    relative = path.relative_to(SRC).with_suffix("")
    parts = list(relative.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _package_parts(path: Path) -> list[str]:
    parts = _module_name(path).split(".")
    if path.name != "__init__.py":
        parts = parts[:-1]
    return parts


def _resolve_relative_import(path: Path, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    package = _package_parts(path)
    keep = len(package) - (node.level - 1)
    base = package[:keep]
    if node.module:
        base.append(node.module)
    return ".".join(base)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.add(_resolve_relative_import(path, node))
    return found


def _matches(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def _python_files() -> list[Path]:
    return sorted(PACKAGE_ROOT.rglob("*.py"))


@pytest.mark.unit
def test_required_packages_exist() -> None:
    for name in ("domain", "contracts", "application", "data", "integrations", "ui"):
        assert (PACKAGE_ROOT / name / "__init__.py").is_file(), name


@pytest.mark.unit
def test_all_eight_component_interfaces_are_exported() -> None:
    for name in REQUIRED_PROTOCOLS:
        assert hasattr(contracts, name), name


@pytest.mark.unit
def test_dependency_rules_hold() -> None:
    violations: list[str] = []
    for path in _python_files():
        module = _module_name(path)
        package = ".".join(module.split(".")[:2])
        for imported in _imports(path):
            if not imported:
                continue
            for prefix in FORBIDDEN.get(package, ()):
                if _matches(imported, prefix):
                    violations.append(f"{path.relative_to(SRC)}: {module} imports {imported}")
    assert not violations, "\n".join(violations)


@pytest.mark.unit
def test_only_integrations_may_spawn_processes_and_only_data_may_use_sqlite() -> None:
    violations: list[str] = []
    for path in _python_files():
        module = _module_name(path)
        if module.startswith("cerberus.integrations."):
            continue
        for imported in _imports(path):
            if _matches(imported, "subprocess"):
                violations.append(f"{module} imports subprocess")
            if module.startswith("cerberus.data."):
                continue
            if _matches(imported, "sqlite3") or _matches(imported, "sqlalchemy"):
                violations.append(f"{module} imports {imported}")
    assert not violations, "\n".join(violations)
