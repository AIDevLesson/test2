from __future__ import annotations

import ast
import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

APPROVED_PYTHON_PRODUCTION = {
    "alembic",
    "defusedxml",
    "fastapi",
    "Pillow",
    "pydantic",
    "pydantic-settings",
    "python-docx",
    "rdkit",
    "sqlalchemy",
    "uvicorn",
}
APPROVED_FRONTEND_PRODUCTION = {
    "ketcher-core",
    "ketcher-react",
    "ketcher-standalone",
    "react",
    "react-dom",
}
FORBIDDEN_RUNTIME_IMPORTS = {
    "anthropic",
    "boto3",
    "ftplib",
    "google.generativeai",
    "http.client",
    "httpx",
    "openai",
    "requests",
    "smtplib",
    "subprocess",
    "urllib.request",
}
FORBIDDEN_FRONTEND_TOKENS = {
    "console.",
    "dangerouslySetInnerHTML",
    "EventSource(",
    "indexedDB",
    "localStorage",
    "sessionStorage",
    "WebSocket(",
}


def _dependency_name(requirement: str) -> str:
    return re.split(r"[<>=!~\[]", requirement, maxsplit=1)[0]


def test_python_production_dependencies_are_exactly_approved() -> None:
    configuration = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    actual = {
        _dependency_name(requirement) for requirement in configuration["project"]["dependencies"]
    }
    assert actual == APPROVED_PYTHON_PRODUCTION


def test_frontend_production_dependencies_are_exactly_approved() -> None:
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert set(package["dependencies"]) == APPROVED_FRONTEND_PRODUCTION


def test_backend_has_no_external_provider_or_http_runtime_import() -> None:
    findings: list[str] = []
    for source_path in (ROOT / "backend" / "patentpilot").rglob("*.py"):
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        for node in ast.walk(tree):
            imported: list[str] = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported = [node.module]
            for module_name in imported:
                if any(
                    module_name == forbidden or module_name.startswith(f"{forbidden}.")
                    for forbidden in FORBIDDEN_RUNTIME_IMPORTS
                ):
                    findings.append(f"{source_path.relative_to(ROOT)}:{module_name}")
    assert findings == []


def test_frontend_has_no_browser_storage_console_or_external_destination() -> None:
    findings: list[str] = []
    external_url = re.compile(r"https?://|(?<!/)//[A-Za-z0-9]", re.IGNORECASE)
    for source_path in (ROOT / "frontend" / "src").rglob("*"):
        if source_path.suffix not in {".ts", ".tsx", ".css"} or ".test." in source_path.name:
            continue
        content = source_path.read_text(encoding="utf-8")
        for token in FORBIDDEN_FRONTEND_TOKENS:
            if token in content:
                findings.append(f"{source_path.relative_to(ROOT)}:{token}")
        if external_url.search(content):
            findings.append(f"{source_path.relative_to(ROOT)}:external-url")
    assert findings == []


def test_example_environment_contains_no_secret_or_external_switch() -> None:
    entries = {
        key: value
        for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
        for key, value in [line.split("=", maxsplit=1)]
    }
    assert not any(
        marker in key.upper()
        for key in entries
        for marker in ("KEY", "PASSWORD", "SECRET", "TOKEN")
    )
    assert entries["PATENTPILOT_AI_PROVIDER"] == "mock"
    assert entries["PATENTPILOT_EXTERNAL_AI_ENABLED"] == "false"
    assert entries["PATENTPILOT_OUTBOUND_NETWORK_ENABLED"] == "false"
    configured_http_values = {value for value in entries.values() if "http://" in value}
    assert configured_http_values == {
        '\'["http://127.0.0.1:5173","http://localhost:5173"]\'',
    }
    assert all("https://" not in value for value in entries.values())


def test_gitignore_covers_secrets_databases_and_generated_documents() -> None:
    rules = set((ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
    required = {
        ".env",
        ".env.*",
        "!.env.example",
        "*.db",
        "*.db-wal",
        "*.db-shm",
        "*.sqlite",
        "*.sqlite3",
        "artifacts/",
        "local-data/",
        "outputs/",
        "*.docx",
        "*.log",
    }
    assert required <= rules
