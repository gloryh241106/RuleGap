"""Quy tắc phụ thuộc (architecture 5.2), đọc câu lệnh import bằng ast."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "rulegap"
ENGINE_FORBIDDEN = {"sqlite3", "sqlalchemy", "httpx", "time", "datetime", "random"}


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def project_package(module: str) -> str | None:
    parts = module.split(".")
    return parts[1] if parts[0] == "rulegap" and len(parts) > 1 else None


def files_in(package: str) -> list[Path]:
    return sorted((ROOT / package).rglob("*.py"))


@pytest.mark.parametrize("path", files_in("engine"), ids=lambda p: p.name)
def test_engine_imports_nothing_from_project_or_io(path):
    for module in imported_modules(path):
        assert project_package(module) in (None, "engine"), f"{path.name}: {module}"
        assert module.split(".")[0] not in ENGINE_FORBIDDEN, f"{path.name}: {module}"


@pytest.mark.parametrize("path", files_in("domain"), ids=lambda p: p.name)
def test_domain_imports_only_engine(path):
    for module in imported_modules(path):
        assert project_package(module) in (None, "engine", "domain"), f"{path.name}: {module}"


@pytest.mark.parametrize("path", files_in("web"), ids=lambda p: p.name)
def test_web_does_not_import_engine_or_domain(path):
    for module in imported_modules(path):
        assert project_package(module) not in {"engine", "domain"}, f"{path.name}: {module}"
