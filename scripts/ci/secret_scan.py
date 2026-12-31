#!/usr/bin/env python3
"""#155 — Secret-exposure checks.

Scans tracked files (or a directory tree) for high-confidence credential
patterns: cloud access keys, GitHub tokens, PEM private keys, and
``password``/``secret``/``token`` assignments with non-placeholder values.
Findings are reported as ``path:line`` only — matched values are never
printed.  Deliberately-built fixtures in tests use synthetic values.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT

# Patterns are assembled so this file's own source does not match itself.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws-access-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github-token", re.compile(r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}")),
    ("github-pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("private-key", re.compile("-----BEGIN " + r"PRIVATE KEY")),
    (
        "credential-assignment",
        re.compile(
            r"(?i)\b(?:pass" + r"word|secr" + r"et|api[_-]?key|auth[_-]?token)"
            r"\s*[:=]\s*['\"][^\s'\"]{8,}['\"]"
        ),
    ),
]

_SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules"}
_PLACEHOLDERS = (
    "example",
    "placeholder",
    "changeme",
    "xxx",
    "todo",
    "test",
    "fake",
    "dummy",
    "sample",
    # Marks synthetic credential fixtures used by the test suite itself.
    "canary",
)


def scan_text(text: str, path: str = "<memory>") -> list[str]:
    """Return ``path:line:kind`` findings for secret-like content."""
    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        lowered = line.lower()
        if any(marker in lowered for marker in _PLACEHOLDERS):
            continue
        for kind, pattern in _PATTERNS:
            if pattern.search(line):
                findings.append(f"{path}:{lineno}:{kind}")
                break
    return findings


def _tracked_files(root: Path) -> list[Path]:
    out = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [root / p for p in out.stdout.split("\0") if p]


def scan_tree(root: Path) -> list[str]:
    findings: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in _SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix in {".pyc", ".png", ".jpg", ".pdf"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings.extend(scan_text(text, str(path.relative_to(root))))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--no-git", action="store_true", help="scan the tree instead of git ls-files"
    )
    args = parser.parse_args(argv)
    try:
        paths = [args.root] if args.no_git else _tracked_files(args.root)
    except subprocess.CalledProcessError:
        paths = [args.root]
    findings: list[str] = []
    if args.no_git or not paths:
        findings = scan_tree(args.root)
    else:
        for path in sorted(paths):
            if path.is_file():
                try:
                    findings.extend(scan_text(path.read_text(encoding="utf-8"), str(path)))
                except (UnicodeDecodeError, OSError):
                    continue
    if findings:
        print("secret-scan: FAIL")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print(f"secret-scan: no findings in {len(paths)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
