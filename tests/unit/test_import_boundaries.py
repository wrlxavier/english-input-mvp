"""Import-boundary tests enforcing Clean Architecture dependency rules."""

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = REPO_ROOT / "app" / "src"

FORBIDDEN_EXTERNAL_MODULES: tuple[str, ...] = (
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_settings",
    "uvicorn",
    "jinja2",
    "httpx",
    "requests",
    "urllib3",
    "aiohttp",
    "http.client",
    "urllib.request",
)

LAYER_FORBIDDEN_MODULES: dict[str, tuple[str, ...]] = {
    "domain": (
        *FORBIDDEN_EXTERNAL_MODULES,
        "application",
        "infrastructure",
        "presentation",
        "app.src.application",
        "app.src.infrastructure",
        "app.src.presentation",
    ),
    "application": (
        *FORBIDDEN_EXTERNAL_MODULES,
        "infrastructure",
        "presentation",
        "app.src.infrastructure",
        "app.src.presentation",
    ),
}


def _matches_forbidden(module_name: str, forbidden: tuple[str, ...]) -> str | None:
    for prefix in forbidden:
        if module_name == prefix or module_name.startswith(f"{prefix}."):
            return prefix
    return None


def find_forbidden_imports(
    source: str,
    *,
    forbidden: tuple[str, ...],
) -> list[tuple[int, str, str]]:
    """Return `(line_no, imported_module, matched_rule)` tuples for violations."""
    tree = ast.parse(source)
    violations: list[tuple[int, str, str]] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                matched = _matches_forbidden(alias.name, forbidden)
                if matched is not None:
                    violations.append((node.lineno, alias.name, matched))
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            module_match = _matches_forbidden(node.module, forbidden)
            if module_match is not None:
                violations.append((node.lineno, node.module, module_match))
                continue

            for alias in node.names:
                if alias.name == "*":
                    continue
                qualified = f"{node.module}.{alias.name}"
                qualified_match = _matches_forbidden(qualified, forbidden)
                if qualified_match is not None:
                    violations.append((node.lineno, qualified, qualified_match))

    return violations


def _scan_layer(layer_name: str) -> list[str]:
    layer_dir = SRC_ROOT / layer_name
    assert layer_dir.is_dir(), f"Expected layer directory to exist: {layer_dir}"

    forbidden = LAYER_FORBIDDEN_MODULES[layer_name]
    violations: list[str] = []

    for py_file in sorted(layer_dir.rglob("*.py")):
        source = py_file.read_text(encoding="utf-8")
        for lineno, imported, matched in find_forbidden_imports(
            source,
            forbidden=forbidden,
        ):
            rel_path = py_file.relative_to(REPO_ROOT)
            violations.append(
                f"{rel_path}:{lineno}: imports '{imported}' (forbidden: '{matched}')"
            )

    return violations


def test_domain_has_no_forbidden_imports() -> None:
    violations = _scan_layer("domain")
    assert not violations, "Domain import boundary violations:\n" + "\n".join(
        violations
    )


def test_application_has_no_forbidden_imports() -> None:
    violations = _scan_layer("application")
    assert not violations, "Application import boundary violations:\n" + "\n".join(
        violations
    )


def test_checker_detects_forbidden_imports_and_allows_stdlib() -> None:
    forbidden = LAYER_FORBIDDEN_MODULES["domain"]

    sample_violations = "\n".join(
        [
            "import fastapi",
            "from starlette.requests import Request",
            "from pydantic import BaseModel",
            "from pydantic_settings import BaseSettings",
            "import httpx",
            "import requests",
            "import urllib3",
            "import aiohttp",
            "from http import client",
            "import urllib.request",
            "from infrastructure.storage import sessions",
        ]
    )
    found = find_forbidden_imports(sample_violations, forbidden=forbidden)
    assert len(found) == 11

    allowed_source = "\n".join(
        [
            "from dataclasses import dataclass",
            "from http import HTTPStatus",
            "from pathlib import Path",
            "from urllib.parse import quote",
        ]
    )
    assert find_forbidden_imports(allowed_source, forbidden=forbidden) == []
