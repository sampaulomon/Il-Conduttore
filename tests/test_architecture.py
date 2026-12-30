from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "src" / "il_conduttore"
ARCH = ROOT / "docs" / "ARCHITECTURE.md"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_architecture_names_three_planes_and_boundaries():
    text = ARCH.read_text(encoding="utf-8")
    for needle in (
        "Control",
        "Execution",
        "Principal data",
        "Dependency direction",
        "Verification",
    ):
        assert needle in text
    assert "rejected alternatives" in text.lower()


def test_core_imports_only_stdlib():
    imports = _imports(HARNESS / "core.py")
    assert all(not name.startswith("il_conduttore") for name in imports)
    allowed_roots = {
        "__future__",
        "collections",
        "datetime",
        "hashlib",
        "json",
        "os",
        "pathlib",
        "re",
        "tempfile",
        "threading",
        "typing",
    }
    assert {name.split(".")[0] for name in imports} <= allowed_roots
