"""Quy tắc phụ thuộc (architecture 5.2, CONVENTION 2.1), đọc câu lệnh import bằng ast.

web → app → {domain, ai, access, storage}; ai → {domain, access, storage}; access → storage;
domain → engine. Ngoài domain, chỉ được import hai mô-đun hợp đồng của engine (types, config,
CONVENTION 5.2) vì chúng nằm trong chữ ký của scan_combo; không gọi hàm của engine trực tiếp.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1] / "rulegap"
ENGINE_FORBIDDEN = {"sqlite3", "sqlalchemy", "httpx", "time", "datetime", "random"}
ENGINE_CONTRACT = {"rulegap.engine.types", "rulegap.engine.config"}

# Gói → các gói dự án được import (ngoài chính nó). "settings" là rulegap/settings.py.
ALLOWED = {
    "storage": set(),
    "access": {"storage", "settings"},
    "ai": {"domain", "access", "storage", "settings", "engine"},
    "app": {"domain", "ai", "access", "storage", "settings", "engine"},
    "web": {"app"},
}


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


@pytest.mark.parametrize(
    ("package", "path"),
    [(pkg, path) for pkg in ALLOWED for path in files_in(pkg)],
    ids=lambda v: v if isinstance(v, str) else v.name,
)
def test_layer_imports_follow_dependency_graph(package, path):
    for module in imported_modules(path):
        target = project_package(module)
        if target in (None, package):
            continue
        assert target in ALLOWED[package], f"{package}/{path.name}: {module}"
        if target == "engine":
            assert module in ENGINE_CONTRACT, f"{package}/{path.name}: {module}"


@pytest.mark.parametrize("path", sorted(ROOT.rglob("*.py")), ids=lambda p: p.name)
def test_only_storage_uses_sqlalchemy_and_only_ai_uses_httpx(path):
    package = path.relative_to(ROOT).parts[0]
    for module in imported_modules(path):
        top = module.split(".")[0]
        if top == "sqlalchemy":
            assert package == "storage", f"{path}: {module}"
        if top == "httpx":
            assert package == "ai", f"{path}: {module}"
