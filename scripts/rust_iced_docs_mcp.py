#!/usr/bin/env python3
"""Plugin-local MCP server for official Rust docs, Iced docs, and crate discovery."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import gzip
import html
from html.parser import HTMLParser
import json
from functools import lru_cache
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tomllib
from typing import Any
from urllib.parse import urljoin
from urllib.error import URLError
from urllib.request import Request, urlopen


PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {
    "name": "rust-iced-docs",
    "version": "0.1.0",
}
USER_AGENT = "iced-rust-desktop-mcp/0.1"
DEFAULT_TIMEOUT_SECONDS = 20
MAX_TEXT_CHARS = 4000
SSL_CERTIFICATE_CANDIDATES = (
    "/etc/ssl/cert.pem",
    "/private/etc/ssl/cert.pem",
    "/opt/homebrew/etc/openssl@3/cert.pem",
    "/usr/local/etc/openssl@3/cert.pem",
    "/etc/ssl/certs/ca-certificates.crt",
)
DOC_LOOKUP_TOOLS = frozenset(
    {
        "resolve_workspace_context",
        "search_crates",
        "get_crate_metadata",
        "search_iced_items",
        "search_crate_items",
        "search_rust_docs",
        "lookup_error_code",
        "fetch_official_doc_page",
    }
)

MD_BOOK_SOURCES = {
    "cargo": {
        "label": "Cargo Book",
        "base_url": "https://doc.rust-lang.org/cargo/guide/",
        "index_url": "https://doc.rust-lang.org/cargo/guide/",
    },
    "clippy": {
        "label": "Clippy Docs (nightly)",
        "base_url": "https://doc.rust-lang.org/nightly/clippy/",
        "index_url": "https://doc.rust-lang.org/nightly/clippy/",
    },
    "reference": {
        "label": "Rust Reference",
        "base_url": "https://doc.rust-lang.org/reference/",
        "index_url": "https://doc.rust-lang.org/reference/index.html",
    },
    "rustc": {
        "label": "rustc Book",
        "base_url": "https://doc.rust-lang.org/rustc/",
        "index_url": "https://doc.rust-lang.org/rustc/index.html",
    },
}

ALLOWED_FETCH_PREFIXES = (
    "https://doc.rust-lang.org/std/",
    "https://doc.rust-lang.org/cargo/guide/",
    "https://doc.rust-lang.org/nightly/clippy/",
    "https://doc.rust-lang.org/rustc/",
    "https://doc.rust-lang.org/error_codes/",
    "https://doc.rust-lang.org/reference/",
    "https://github.com/rust-lang/reference",
    "https://docs.rs/",
    "https://docs.rs/iced/",
    "https://docs.rs/crate/iced/",
    "https://crates.io/api/v1/crates/",
    "https://crates.io/crates/",
    "https://crates.io/search",
)


TOOLS = [
    {
        "name": "resolve_workspace_context",
        "description": (
            "Inspect a Rust workspace and resolve edition, UI stack hints, and the "
            "current Iced version to use for docs lookups."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace_path": {
                    "type": "string",
                    "description": "Workspace root or subdirectory. Defaults to the current working directory.",
                }
            },
        },
    },
    {
        "name": "search_crates",
        "description": (
            "Search crates.io via `cargo search` to discover crates that fit a capability. "
            "When `workspace_path` is provided, direct workspace dependencies are preferred."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25},
                "workspace_path": {
                    "type": "string",
                    "description": "Optional Rust workspace root used to prefer direct dependencies already in use.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_crate_metadata",
        "description": (
            "Fetch crates.io metadata for a crate and an optional version, including docs, repository, "
            "downloads, keywords, categories, and workspace presence."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "crate": {"type": "string"},
                "version": {"type": "string"},
                "workspace_path": {"type": "string"},
            },
            "required": ["crate"],
        },
    },
    {
        "name": "search_iced_items",
        "description": (
            "Search the version-pinned `docs.rs` all-items page for the Iced crate. "
            "If `version` is omitted, the workspace lockfile is used when available."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "version": {
                    "type": "string",
                    "description": "Iced version like `0.14.0` or `latest`.",
                },
                "workspace_path": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_crate_items",
        "description": (
            "Search a crate's public API using docs.rs rustdoc JSON. If `version` is omitted, "
            "the workspace lockfile version is preferred and `latest` is the fallback."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "crate": {"type": "string"},
                "query": {"type": "string"},
                "version": {
                    "type": "string",
                    "description": "Exact crate version like `0.7.6` or `latest`.",
                },
                "workspace_path": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["crate", "query"],
        },
    },
    {
        "name": "search_rust_docs",
        "description": (
            "Search the approved official Rust sources: std, Cargo Book, Clippy docs, "
            "rustc Book, Rust Reference, and the error index."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "source": {
                    "type": "string",
                    "enum": ["all", "std", "cargo", "clippy", "rustc", "reference", "error-index"],
                },
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
        },
    },
    {
        "name": "lookup_error_code",
        "description": "Fetch an official Rust compiler error explanation by code, like `E0382`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
            },
            "required": ["code"],
        },
    },
    {
        "name": "fetch_official_doc_page",
        "description": (
            "Fetch and summarize an approved official Rust or Iced documentation page. "
            "This is useful after a search result returns an exact URL."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "max_chars": {
                    "type": "integer",
                    "minimum": 500,
                    "maximum": 12000,
                },
            },
            "required": ["url"],
        },
    },
]


class ToolError(RuntimeError):
    """Raised when a tool call cannot be completed."""


class HtmlTextExtractor(HTMLParser):
    """Convert HTML into a lightweight plain-text summary."""

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"p", "li", "br", "h1", "h2", "h3", "h4", "h5", "pre", "tr"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self._parts.append(text)

    def text(self) -> str:
        joined = " ".join(self._parts)
        joined = re.sub(r"\s*\n\s*", "\n", joined)
        joined = re.sub(r"[ \t\r\f\v]+", " ", joined)
        joined = re.sub(r"\n{3,}", "\n\n", joined)
        return joined.strip()


def current_workdir() -> Path:
    """Return the current process workdir."""

    return Path.cwd()


def workspace_root(candidate: str | None) -> Path:
    """Resolve a workspace path and normalize it to a real directory."""

    base = Path(candidate).expanduser() if candidate else current_workdir()
    resolved = base.resolve()
    if resolved.is_file():
        return resolved.parent
    return resolved


def plugin_root(workspace_path: str | None) -> Path:
    """Resolve the plugin root for either a standalone repo or a nested install."""

    script_root = Path(__file__).resolve().parent.parent
    workspace = workspace_root(workspace_path)
    candidates = (
        workspace,
        workspace / "plugins" / "iced-rust-desktop",
        script_root,
    )

    for candidate in candidates:
        if (candidate / ".codex-plugin" / "plugin.json").is_file() and (
            candidate / "scripts" / "rust_iced_docs_mcp.py"
        ).is_file():
            return candidate

    return script_root


def docs_audit_log_path(workspace_path: str | None) -> Path:
    """Return the repo-local audit log used by the docs guard hook."""

    return plugin_root(workspace_path) / "state" / "rust-iced-docs-lookups.jsonl"


def summarized_arguments(arguments: dict[str, Any]) -> dict[str, Any]:
    """Keep only small, high-signal tool arguments in the audit log."""

    allowed_keys = {"workspace_path", "query", "crate", "version", "source", "code", "url"}
    summary: dict[str, Any] = {}
    for key in allowed_keys:
        value = arguments.get(key)
        if value is None:
            continue
        if isinstance(value, str):
            summary[key] = value[:400]
        elif isinstance(value, (int, float, bool)):
            summary[key] = value
    return summary


def lookup_targets(tool_name: str, arguments: dict[str, Any]) -> list[str]:
    """Normalize a tool call into one or more target identifiers for enforcement."""

    if tool_name in {"search_crate_items", "get_crate_metadata"}:
        crate_name = str(arguments.get("crate", "")).strip()
        return [f"crate:{crate_name}"] if crate_name else []

    if tool_name == "search_iced_items":
        return ["crate:iced"]

    if tool_name == "search_rust_docs":
        source = str(arguments.get("source", "all")).strip() or "all"
        if source == "all":
            return [
                "rust:std",
                "rust:cargo",
                "rust:clippy",
                "rust:rustc",
                "rust:reference",
                "rust:error-index",
            ]
        return [f"rust:{source}"]

    if tool_name == "lookup_error_code":
        return ["rust:error-index"]

    if tool_name == "fetch_official_doc_page":
        url = str(arguments.get("url", "")).strip()
        if not url:
            return []
        if match := re.search(r"https://docs\.rs/(?:crate/)?([^/]+)/", url):
            return [f"crate:{match.group(1)}"]
        if "doc.rust-lang.org/std/" in url:
            return ["rust:std"]
        if "doc.rust-lang.org/cargo/guide/" in url:
            return ["rust:cargo"]
        if "doc.rust-lang.org/nightly/clippy/" in url:
            return ["rust:clippy"]
        if "doc.rust-lang.org/rustc/" in url:
            return ["rust:rustc"]
        if "doc.rust-lang.org/reference/" in url or "github.com/rust-lang/reference" in url:
            return ["rust:reference"]
        if "doc.rust-lang.org/error_codes/" in url:
            return ["rust:error-index"]
        return []

    if tool_name == "resolve_workspace_context":
        return ["workspace"]

    if tool_name == "search_crates":
        query = str(arguments.get("query", "")).strip()
        return [f"discovery:{query}"] if query else ["discovery:crates"]

    return []


def record_doc_lookup(tool_name: str, arguments: dict[str, Any]) -> None:
    """Append a successful docs lookup to the repo-local audit log."""

    if tool_name not in DOC_LOOKUP_TOOLS:
        return

    log_path = docs_audit_log_path(arguments.get("workspace_path"))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tool": tool_name,
        "arguments": summarized_arguments(arguments),
        "targets": lookup_targets(tool_name, arguments),
    }
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=True))
        handle.write("\n")


def send_message(payload: dict[str, Any]) -> None:
    """Write a JSON-RPC payload with MCP framing."""

    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    sys.stdout.buffer.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii"))
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def read_message() -> dict[str, Any] | None:
    """Read a single framed MCP message from stdin."""

    headers: dict[str, str] = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        stripped = line.strip()
        if not stripped:
            break
        key, _, value = line.decode("utf-8").partition(":")
        headers[key.lower()] = value.strip()

    content_length = int(headers.get("content-length", "0"))
    if content_length <= 0:
        return None

    body = sys.stdin.buffer.read(content_length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def send_response(request_id: Any, result: dict[str, Any]) -> None:
    """Send a JSON-RPC success response."""

    send_message({"jsonrpc": "2.0", "id": request_id, "result": result})


def send_error(request_id: Any, code: int, message: str) -> None:
    """Send a JSON-RPC error response."""

    send_message(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": code,
                "message": message,
            },
        }
    )


def tool_text_result(text: str, *, is_error: bool = False) -> dict[str, Any]:
    """Wrap text in MCP tool-call content."""

    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def normalize_limit(raw_limit: Any, *, default: int, maximum: int) -> int:
    """Normalize a limit argument and clamp it to a safe range."""

    if raw_limit is None:
        return default
    limit = int(raw_limit)
    if limit < 1:
        raise ToolError("limit must be at least 1")
    return min(limit, maximum)


def ensure_allowed_url(url: str) -> None:
    """Reject URLs outside the approved documentation set."""

    if not any(url.startswith(prefix) for prefix in ALLOWED_FETCH_PREFIXES):
        raise ToolError(f"url is outside the approved documentation set: {url}")


@lru_cache(maxsize=128)
def ssl_context() -> ssl.SSLContext:
    """Build an SSL context that prefers certifi when available."""

    try:
        import certifi  # type: ignore
    except ImportError:
        pass
    else:
        return ssl.create_default_context(cafile=certifi.where())

    for candidate in SSL_CERTIFICATE_CANDIDATES:
        if Path(candidate).is_file():
            return ssl.create_default_context(cafile=candidate)

    return ssl.create_default_context()


@lru_cache(maxsize=128)
def fetch_text(url: str) -> str:
    """Fetch a URL with a stable user agent and UTF-8 decoding."""

    ensure_allowed_url(url)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=DEFAULT_TIMEOUT_SECONDS, context=ssl_context()) as response:
            raw = response.read()
            charset = response.headers.get_content_charset() or "utf-8"
    except URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise ToolError(f"failed to fetch {url}: {reason}") from exc
    return raw.decode(charset, errors="replace")


@lru_cache(maxsize=128)
def fetch_json(url: str) -> dict[str, Any]:
    """Fetch a JSON payload from an approved URL."""

    payload = fetch_text(url)
    return json.loads(payload)


def strip_html_text(raw_html: str, *, max_chars: int) -> str:
    """Convert raw HTML into a compact text summary."""

    cleaned = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw_html)
    parser = HtmlTextExtractor()
    parser.feed(cleaned)
    text = html.unescape(parser.text())
    return text[:max_chars].strip()


def parse_dependency_version(value: Any) -> str | None:
    """Convert a dependency table value into a readable version-like string."""

    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if isinstance(value.get("version"), str):
            return value["version"]
        if value.get("workspace") is True:
            return "workspace"
        if isinstance(value.get("git"), str):
            return f"git:{value['git']}"
    return None


def flatten_direct_dependencies(cargo_toml: dict[str, Any]) -> dict[str, str]:
    """Collect direct dependency specs from the main Cargo.toml sections."""

    flattened: dict[str, str] = {}
    for section in ("dependencies", "dev-dependencies", "build-dependencies"):
        values = cargo_toml.get(section)
        if not isinstance(values, dict):
            continue
        for name, spec in values.items():
            version = parse_dependency_version(spec)
            if version:
                flattened[str(name)] = version
    return flattened


def parse_lock_versions(lock_path: Path) -> dict[str, str]:
    """Collect exact versions from Cargo.lock."""

    if not lock_path.exists():
        return {}
    payload = tomllib.loads(lock_path.read_text())
    packages = payload.get("package")
    if not isinstance(packages, list):
        return {}

    versions: dict[str, str] = {}
    for package in packages:
        if not isinstance(package, dict):
            continue
        name = package.get("name")
        version = package.get("version")
        if isinstance(name, str) and isinstance(version, str):
            versions[name] = version
    return versions


def load_workspace_metadata(root: Path) -> tuple[dict[str, Any], dict[str, str], dict[str, str]]:
    """Load Cargo.toml and Cargo.lock metadata for a workspace root."""

    cargo_toml_path = root / "Cargo.toml"
    if not cargo_toml_path.exists():
        raise ToolError(f"no Cargo.toml found at {cargo_toml_path}")

    cargo_toml = tomllib.loads(cargo_toml_path.read_text())
    direct_dependencies = flatten_direct_dependencies(cargo_toml)
    lock_versions = parse_lock_versions(root / "Cargo.lock")
    return cargo_toml, direct_dependencies, lock_versions


def resolve_crate_docs_version(
    crate_name: str,
    requested_version: str | None,
    workspace_path: str | None,
) -> str:
    """Resolve the version segment to use in docs.rs URLs."""

    if requested_version:
        return requested_version

    root = workspace_root(workspace_path)
    lock_versions = parse_lock_versions(root / "Cargo.lock")
    exact = lock_versions.get(crate_name)
    if exact and re.fullmatch(r"\d+\.\d+\.\d+", exact):
        return exact
    return "latest"


@lru_cache(maxsize=128)
def fetch_crate_metadata_payload(crate_name: str) -> dict[str, Any]:
    """Fetch crates.io metadata for a crate."""

    return fetch_json(f"https://crates.io/api/v1/crates/{crate_name}")


@lru_cache(maxsize=128)
def fetch_crate_version_payload(crate_name: str, version: str) -> dict[str, Any]:
    """Fetch crates.io metadata for a specific crate version."""

    return fetch_json(f"https://crates.io/api/v1/crates/{crate_name}/{version}")


def workspace_presence(
    crate_name: str,
    workspace_path: str | None,
) -> tuple[bool, bool, str | None]:
    """Return whether a crate is a direct or resolved workspace dependency."""

    if not workspace_path:
        return False, False, None

    root = workspace_root(workspace_path)
    _, direct_dependencies, lock_versions = load_workspace_metadata(root)
    is_direct = crate_name in direct_dependencies
    resolved_version = lock_versions.get(crate_name)
    return is_direct, crate_name in lock_versions, resolved_version


def resolve_workspace_context(arguments: dict[str, Any]) -> str:
    """Inspect a Rust workspace and return the useful docs context."""

    root = workspace_root(arguments.get("workspace_path"))
    cargo_toml, direct_dependencies, lock_versions = load_workspace_metadata(root)
    package = cargo_toml.get("package", {})

    iced_version = lock_versions.get("iced")
    if not iced_version:
        iced_version = direct_dependencies.get("iced")

    ui_stack = [
        name
        for name in ("iced", "egui", "eframe", "slint", "dioxus", "tauri", "gtk4")
        if name in direct_dependencies or name in lock_versions
    ]

    resolved = {
        "workspace_root": str(root),
        "package_name": package.get("name"),
        "edition": package.get("edition"),
        "rust_version": package.get("rust-version"),
        "ui_stack": ui_stack,
        "direct_dependencies": {
            name: direct_dependencies[name]
            for name in sorted(direct_dependencies)
            if name in {"iced", "egui", "eframe", "palette", "tokio", "wgpu"}
        },
        "resolved_versions": {
            name: lock_versions[name]
            for name in sorted(lock_versions)
            if name in {"iced", "egui", "eframe", "palette", "tokio", "wgpu"}
        },
        "preferred_iced_docs": (
            f"https://docs.rs/iced/{iced_version}/iced/all.html"
            if iced_version and re.fullmatch(r"\d+\.\d+\.\d+", iced_version)
            else "https://docs.rs/iced/latest/iced/all.html"
        ),
    }
    return json.dumps(resolved, indent=2)


def cargo_search_rows(query: str, fetch_limit: int) -> list[dict[str, str]]:
    """Run `cargo search` and parse structured rows."""

    result = subprocess.run(
        ["cargo", "search", query, "--limit", str(fetch_limit)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip() or "cargo search failed"
        raise ToolError(stderr)

    rows: list[dict[str, str]] = []
    pattern = re.compile(r'^([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"(?:\s*#\s*(.*))?$')
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("note:"):
            continue
        match = pattern.match(line)
        if not match:
            continue
        crate_name, version, description = match.groups()
        rows.append(
            {
                "crate_name": crate_name,
                "version": version,
                "description": description or "",
            }
        )
    return rows


def crate_docs_url(crate_name: str, version: str | None) -> str:
    """Build a reasonable docs.rs root URL for a crate."""

    version_segment = version or "latest"
    return f"https://docs.rs/{crate_name}/{version_segment}/{crate_name.replace('-', '_')}/"


def workspace_candidate_rows(query: str, workspace_path: str) -> list[dict[str, Any]]:
    """Build crate-discovery candidates from direct workspace dependencies."""

    root = workspace_root(workspace_path)
    _, direct_dependencies, lock_versions = load_workspace_metadata(root)
    lowered = query.lower()
    rows: list[dict[str, Any]] = []
    for crate_name in sorted(direct_dependencies):
        try:
            payload = fetch_crate_metadata_payload(crate_name)
        except Exception:
            continue
        crate_info = payload.get("crate", {})
        categories = [entry.get("id", "") for entry in payload.get("categories", []) if isinstance(entry, dict)]
        keywords = [entry.get("keyword", "") for entry in payload.get("keywords", []) if isinstance(entry, dict)]
        haystack = " ".join(
            [
                crate_name,
                str(crate_info.get("description", "")),
                " ".join(categories),
                " ".join(keywords),
            ]
        ).lower()
        if lowered not in haystack:
            continue
        resolved_version = lock_versions.get(crate_name) or direct_dependencies.get(crate_name)
        rows.append(
            {
                "crate_name": crate_name,
                "version": resolved_version or crate_info.get("max_stable_version") or crate_info.get("default_version"),
                "description": str(crate_info.get("description", "")),
                "workspace_direct": True,
                "workspace_resolved": crate_name in lock_versions,
            }
        )
    return rows


def score_crate_search_result(
    query: str,
    crate_name: str,
    description: str,
    *,
    workspace_direct: bool,
    workspace_resolved: bool,
) -> int:
    """Score a crate-discovery result with workspace preference."""

    lowered = query.lower()
    name_lower = crate_name.lower()
    description_lower = description.lower()
    score = 0
    if name_lower == lowered:
        score += 100
    elif name_lower.startswith(lowered):
        score += 70
    elif lowered in name_lower:
        score += 45
    if lowered in description_lower:
        score += 10
    if workspace_direct:
        score += 40
    elif workspace_resolved:
        score += 20
    return score


def run_cargo_search(query: str, limit: int, workspace_path: str | None) -> str:
    """Run `cargo search`, preferring direct workspace dependencies when available."""

    fetch_limit = min(max(limit * 4, limit), 50)
    raw_rows = cargo_search_rows(query, fetch_limit)
    combined: dict[str, dict[str, Any]] = {}

    for row in raw_rows:
        crate_name = row["crate_name"]
        direct, resolved, resolved_version = workspace_presence(crate_name, workspace_path)
        combined[crate_name] = {
            "crate_name": crate_name,
            "version": resolved_version or row["version"],
            "description": row["description"],
            "workspace_direct": direct,
            "workspace_resolved": resolved,
        }

    if workspace_path:
        for row in workspace_candidate_rows(query, workspace_path):
            combined.setdefault(row["crate_name"], row)

    ranked = []
    for row in combined.values():
        score = score_crate_search_result(
            query,
            row["crate_name"],
            row["description"],
            workspace_direct=bool(row.get("workspace_direct")),
            workspace_resolved=bool(row.get("workspace_resolved")),
        )
        ranked.append(
            (
                1 if row.get("workspace_direct") else 0,
                1 if row.get("workspace_resolved") else 0,
                score,
                row["crate_name"],
                row,
            )
        )

    ranked.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
    trimmed = [row for _, _, _, _, row in ranked[:limit]]

    if not trimmed:
        return f"No crates matched `{query}`."

    lines = []
    for row in trimmed:
        crate_name = row["crate_name"]
        version = row.get("version")
        description = row.get("description", "")
        flags = []
        if row.get("workspace_direct"):
            flags.append("workspace-direct")
        elif row.get("workspace_resolved"):
            flags.append("workspace-transitive")
        flag_text = f" [{', '.join(flags)}]" if flags else ""
        details = f" - {description}" if description else ""
        lines.append(
            f"- `{crate_name}` {version or 'latest'}{flag_text}{details}\n"
            f"  https://crates.io/crates/{crate_name}\n"
            f"  {crate_docs_url(crate_name, version)}"
        )

    return "\n".join(lines)


def normalize_iced_version(version: str | None, workspace_path: str | None) -> str:
    """Choose the docs.rs Iced version segment to query."""

    if version:
        return version

    return resolve_crate_docs_version("iced", None, workspace_path)


@lru_cache(maxsize=16)
def parse_rustdoc_all_items(url: str) -> list[dict[str, str]]:
    """Parse a rustdoc all-items page into item names and URLs."""

    page = fetch_text(url)
    matches = re.finditer(r'<li><a href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for match in matches:
        href, label_html = match.groups()
        label = strip_html_text(label_html, max_chars=300)
        absolute_url = urljoin(url, href)
        key = f"{label}|{absolute_url}"
        if not label or key in seen:
            continue
        seen.add(key)
        results.append({"title": label, "url": absolute_url})
    return results


@lru_cache(maxsize=32)
def fetch_rustdoc_json(crate_name: str, version: str) -> dict[str, Any]:
    """Fetch and decode a docs.rs rustdoc JSON payload."""

    encoded_crate = crate_name
    json_url = f"https://docs.rs/crate/{encoded_crate}/{version}/json.gz"
    request = Request(json_url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=DEFAULT_TIMEOUT_SECONDS, context=ssl_context()) as response:
            raw = response.read()
    except URLError as error:
        raise ToolError(f"failed to fetch rustdoc JSON: {json_url}: {error.reason}") from error
    return json.loads(gzip.decompress(raw).decode("utf-8"))


def docs_rs_root_module(crate_json: dict[str, Any], crate_name: str) -> str:
    """Return the root module name used in docs.rs paths."""

    root_id = str(crate_json["root"])
    root_item = crate_json["index"].get(root_id)
    if isinstance(root_item, dict) and isinstance(root_item.get("name"), str):
        return root_item["name"]
    return crate_name.replace("-", "_")


def rustdoc_item_url(
    crate_name: str,
    version: str,
    root_module: str,
    kind: str,
    path: list[str],
) -> str:
    """Build a docs.rs URL for a rustdoc item path."""

    if not path:
        return f"https://docs.rs/{crate_name}/{version}/{root_module}/"

    if kind == "module":
        module_path = "/".join(path[1:]) if len(path) > 1 else ""
        suffix = f"{module_path}/index.html" if module_path else "index.html"
        return f"https://docs.rs/{crate_name}/{version}/{root_module}/{suffix}"

    if kind == "variant" and len(path) >= 2:
        parent_path = path[:-1]
        enum_name = parent_path[-1]
        module_path = "/".join(parent_path[1:-1])
        base = f"https://docs.rs/{crate_name}/{version}/{root_module}/"
        if module_path:
            base += f"{module_path}/"
        return f"{base}enum.{enum_name}.html#variant.{path[-1]}"

    if kind == "trait_alias":
        file_prefix = "traitalias"
    elif kind == "type_alias":
        file_prefix = "type"
    else:
        file_prefix = {
            "struct": "struct",
            "enum": "enum",
            "trait": "trait",
            "function": "fn",
            "constant": "constant",
            "static": "static",
            "macro": "macro",
            "derive": "derive",
            "union": "union",
            "primitive": "primitive",
        }.get(kind, kind)

    item_name = path[-1]
    module_path = "/".join(path[1:-1])
    base = f"https://docs.rs/{crate_name}/{version}/{root_module}/"
    if module_path:
        base += f"{module_path}/"
    return f"{base}{file_prefix}.{item_name}.html"


def search_iced_items(arguments: dict[str, Any]) -> str:
    """Search the pinned Iced all-items page."""

    query = str(arguments.get("query", "")).strip()
    if not query:
        raise ToolError("query is required")

    limit = normalize_limit(arguments.get("limit"), default=12, maximum=50)
    version = normalize_iced_version(arguments.get("version"), arguments.get("workspace_path"))
    all_items_url = f"https://docs.rs/iced/{version}/iced/all.html"

    matches = []
    lowered = query.lower()
    for item in parse_rustdoc_all_items(all_items_url):
        title = item["title"]
        if lowered not in title.lower():
            continue
        score = 3 if title.lower() == lowered else 2 if title.lower().startswith(lowered) else 1
        matches.append((score, title, item["url"]))

    matches.sort(key=lambda entry: (-entry[0], entry[1]))
    trimmed = matches[:limit]
    if not trimmed:
        return f"No Iced items matched `{query}` in {all_items_url}."

    lines = [f"Iced docs source: {all_items_url}"]
    for _, title, url in trimmed:
        lines.append(f"- `{title}`\n  {url}")
    return "\n".join(lines)


def search_crate_items(arguments: dict[str, Any]) -> str:
    """Search a generic crate API via docs.rs rustdoc JSON."""

    crate_name = str(arguments.get("crate", "")).strip()
    query = str(arguments.get("query", "")).strip()
    if not crate_name:
        raise ToolError("crate is required")
    if not query:
        raise ToolError("query is required")

    limit = normalize_limit(arguments.get("limit"), default=12, maximum=50)
    version = resolve_crate_docs_version(
        crate_name,
        arguments.get("version"),
        arguments.get("workspace_path"),
    )
    crate_json = fetch_rustdoc_json(crate_name, version)
    root_module = docs_rs_root_module(crate_json, crate_name)

    lowered = query.lower()
    matches = []
    for item_id, path_info in crate_json.get("paths", {}).items():
        if not isinstance(path_info, dict):
            continue
        if path_info.get("crate_id") != 0:
            continue
        path = path_info.get("path")
        kind = str(path_info.get("kind", ""))
        if not isinstance(path, list) or not path:
            continue

        joined = "::".join(path)
        leaf = str(path[-1])
        haystack = f"{joined} {kind}".lower()
        if lowered not in haystack:
            continue

        score = 0
        if leaf.lower() == lowered:
            score += 100
        elif leaf.lower().startswith(lowered):
            score += 70
        elif lowered in leaf.lower():
            score += 50
        if lowered in joined.lower():
            score += 10
        if kind.lower() == lowered:
            score += 5

        matches.append(
            {
                "score": score,
                "title": joined,
                "kind": kind,
                "url": rustdoc_item_url(crate_name, version, root_module, kind, path),
                "item_id": str(item_id),
            }
        )

    matches.sort(key=lambda item: (-int(item["score"]), item["title"]))
    trimmed = matches[:limit]
    if not trimmed:
        json_url = f"https://docs.rs/crate/{crate_name}/{version}/json.gz"
        return f"No public items in `{crate_name}` matched `{query}`. Source: {json_url}"

    lines = [f"Crate docs source: https://docs.rs/crate/{crate_name}/{version}/json.gz"]
    for item in trimmed:
        lines.append(f"- `{item['title']}` ({item['kind']})\n  {item['url']}")
    return "\n".join(lines)


def get_crate_metadata(arguments: dict[str, Any]) -> str:
    """Fetch crates.io crate metadata and optional version details."""

    crate_name = str(arguments.get("crate", "")).strip()
    if not crate_name:
        raise ToolError("crate is required")

    requested_version = arguments.get("version")
    payload = fetch_crate_metadata_payload(crate_name)
    crate_info = payload.get("crate", {})

    version = str(requested_version).strip() if requested_version else ""
    if not version:
        version = (
            str(crate_info.get("max_stable_version") or "")
            or str(crate_info.get("default_version") or "")
            or str(crate_info.get("max_version") or "")
        )

    version_payload = None
    if version:
        try:
            version_payload = fetch_crate_version_payload(crate_name, version).get("version", {})
        except Exception:
            version_payload = None

    direct, resolved, resolved_version = workspace_presence(crate_name, arguments.get("workspace_path"))
    category_ids = [entry.get("id", "") for entry in payload.get("categories", []) if isinstance(entry, dict)]
    keyword_ids = [entry.get("keyword", "") for entry in payload.get("keywords", []) if isinstance(entry, dict)]

    lines = [
        f"crate: {crate_name}",
        f"crate_url: https://crates.io/crates/{crate_name}",
        f"docs_url: {crate_info.get('documentation') or crate_docs_url(crate_name, version or None)}",
    ]
    if crate_info.get("repository"):
        lines.append(f"repository: {crate_info['repository']}")
    if crate_info.get("homepage"):
        lines.append(f"homepage: {crate_info['homepage']}")

    lines.extend(
        [
            f"description: {crate_info.get('description') or ''}",
            f"default_version: {crate_info.get('default_version') or ''}",
            f"max_stable_version: {crate_info.get('max_stable_version') or ''}",
            f"newest_version: {crate_info.get('newest_version') or ''}",
            f"downloads: {crate_info.get('downloads') or 0}",
            f"recent_downloads: {crate_info.get('recent_downloads') or 0}",
            f"categories: {', '.join(filter(None, category_ids)) or '(none)'}",
            f"keywords: {', '.join(filter(None, keyword_ids)) or '(none)'}",
            f"workspace_direct: {str(direct).lower()}",
            f"workspace_resolved: {str(resolved).lower()}",
            f"workspace_version: {resolved_version or ''}",
        ]
    )

    if version_payload:
        lines.extend(
            [
                "",
                f"version: {version_payload.get('num') or version}",
                f"version_docs: {version_payload.get('documentation') or crate_docs_url(crate_name, version)}",
                f"edition: {version_payload.get('edition') or ''}",
                f"license: {version_payload.get('license') or ''}",
                f"rust_version: {version_payload.get('rust_version') or ''}",
                f"downloads_for_version: {version_payload.get('downloads') or 0}",
                f"has_lib: {str(bool(version_payload.get('has_lib'))).lower()}",
                f"crate_size: {version_payload.get('crate_size') or 0}",
            ]
        )

        feature_names = sorted(version_payload.get("features", {}).keys())
        if feature_names:
            lines.append(f"features: {', '.join(feature_names[:20])}")

    return "\n".join(lines)


@lru_cache(maxsize=16)
def parse_mdbook_search(source_key: str) -> list[dict[str, str]]:
    """Parse an mdBook search index into searchable docs."""

    source = MD_BOOK_SOURCES[source_key]
    index_html = fetch_text(source["index_url"])
    match = re.search(r'window\.path_to_searchindex_js = "([^"]+)"', index_html)
    if not match:
        raise ToolError(f"search index path not found for {source_key}")

    search_index_url = urljoin(source["base_url"], match.group(1))
    raw_js = fetch_text(search_index_url)
    json_match = re.search(r"JSON.parse\('(.*)'\)\);?", raw_js, re.S)
    if not json_match:
        raise ToolError(f"search index payload not found for {source_key}")

    encoded_json = json_match.group(1)
    decoded_json = ast.literal_eval("'" + encoded_json + "'")
    payload = json.loads(decoded_json)
    documents = payload["index"]["documentStore"]["docs"]
    urls = payload["doc_urls"]

    parsed: list[dict[str, str]] = []
    for doc_id, document in documents.items():
        if not isinstance(document, dict):
            continue
        url = urljoin(source["base_url"], urls[int(doc_id)])
        parsed.append(
            {
                "title": str(document.get("title", "")),
                "breadcrumbs": str(document.get("breadcrumbs", "")),
                "body": str(document.get("body", "")),
                "url": url,
            }
        )
    return parsed


def search_mdbook_source(source_key: str, query: str, limit: int) -> list[dict[str, str]]:
    """Search a single mdBook source."""

    lowered = query.lower()
    matches = []
    for document in parse_mdbook_search(source_key):
        title = document["title"]
        breadcrumbs = document["breadcrumbs"]
        body = document["body"]
        haystack = f"{title}\n{breadcrumbs}\n{body}".lower()
        if lowered not in haystack:
            continue
        score = 0
        if title.lower() == lowered:
            score += 100
        elif lowered in title.lower():
            score += 70
        if lowered in breadcrumbs.lower():
            score += 20
        if lowered in body.lower():
            score += 5
        matches.append(
            {
                "score": score,
                "source": MD_BOOK_SOURCES[source_key]["label"],
                "title": title or breadcrumbs,
                "url": document["url"],
                "excerpt": body[:220].strip(),
            }
        )

    matches.sort(key=lambda item: (-int(item["score"]), item["title"]))
    return matches[:limit]


def search_std_docs(query: str, limit: int) -> list[dict[str, str]]:
    """Search the Rust standard library all-items page."""

    lowered = query.lower()
    url = "https://doc.rust-lang.org/std/all.html"
    matches = []
    for item in parse_rustdoc_all_items(url):
        title = item["title"]
        if lowered not in title.lower():
            continue
        score = 3 if title.lower() == lowered else 2 if title.lower().startswith(lowered) else 1
        matches.append(
            {
                "score": score,
                "source": "Rust Standard Library",
                "title": title,
                "url": item["url"],
                "excerpt": "",
            }
        )
    matches.sort(key=lambda item: (-int(item["score"]), item["title"]))
    return matches[:limit]


def search_error_index(query: str, limit: int) -> list[dict[str, str]]:
    """Search the compiler error index for exact error-code lookups."""

    codes = sorted(set(re.findall(r"\bE\d{4}\b", query.upper())))
    if not codes:
        return []

    results = []
    for code in codes[:limit]:
        results.append(
            {
                "score": 100,
                "source": "Rust Error Index",
                "title": code,
                "url": f"https://doc.rust-lang.org/error_codes/{code}.html",
                "excerpt": f"Official explanation for compiler error {code}.",
            }
        )
    return results


def search_rust_docs(arguments: dict[str, Any]) -> str:
    """Search the approved Rust documentation sources."""

    query = str(arguments.get("query", "")).strip()
    if not query:
        raise ToolError("query is required")

    source = str(arguments.get("source", "all"))
    limit = normalize_limit(arguments.get("limit"), default=12, maximum=50)

    searches: list[dict[str, str]] = []
    if source in {"all", "std"}:
        searches.extend(search_std_docs(query, limit))
    if source in {"all", "cargo"}:
        searches.extend(search_mdbook_source("cargo", query, limit))
    if source in {"all", "clippy"}:
        searches.extend(search_mdbook_source("clippy", query, limit))
    if source in {"all", "rustc"}:
        searches.extend(search_mdbook_source("rustc", query, limit))
    if source in {"all", "reference"}:
        searches.extend(search_mdbook_source("reference", query, limit))
    if source in {"all", "error-index"}:
        searches.extend(search_error_index(query, limit))

    if not searches:
        return f"No approved Rust docs matched `{query}`."

    searches.sort(key=lambda item: (-int(item["score"]), item["source"], item["title"]))
    trimmed = searches[:limit]
    lines = []
    for item in trimmed:
        excerpt = f"\n  {item['excerpt']}" if item["excerpt"] else ""
        lines.append(f"- [{item['source']}] `{item['title']}`\n  {item['url']}{excerpt}")
    return "\n".join(lines)


def lookup_error_code(arguments: dict[str, Any]) -> str:
    """Fetch a compiler error explanation page."""

    code = str(arguments.get("code", "")).upper().strip()
    if not re.fullmatch(r"E\d{4}", code):
        raise ToolError("code must look like E0382")

    url = f"https://doc.rust-lang.org/error_codes/{code}.html"
    summary = fetch_official_doc_page({"url": url, "max_chars": 5000})
    return f"{code}\n{url}\n\n{summary}"


def fetch_official_doc_page(arguments: dict[str, Any]) -> str:
    """Fetch and summarize an approved docs page."""

    url = str(arguments.get("url", "")).strip()
    if not url:
        raise ToolError("url is required")

    max_chars = normalize_limit(arguments.get("max_chars"), default=MAX_TEXT_CHARS, maximum=12000)
    raw_html = fetch_text(url)
    summary = strip_html_text(raw_html, max_chars=max_chars)
    return f"{url}\n\n{summary}"


def call_tool(name: str, arguments: dict[str, Any]) -> str:
    """Dispatch an MCP tool call."""

    if name == "resolve_workspace_context":
        return resolve_workspace_context(arguments)
    if name == "search_crates":
        query = str(arguments.get("query", "")).strip()
        if not query:
            raise ToolError("query is required")
        limit = normalize_limit(arguments.get("limit"), default=10, maximum=25)
        return run_cargo_search(query, limit, arguments.get("workspace_path"))
    if name == "get_crate_metadata":
        return get_crate_metadata(arguments)
    if name == "search_iced_items":
        return search_iced_items(arguments)
    if name == "search_crate_items":
        return search_crate_items(arguments)
    if name == "search_rust_docs":
        return search_rust_docs(arguments)
    if name == "lookup_error_code":
        return lookup_error_code(arguments)
    if name == "fetch_official_doc_page":
        return fetch_official_doc_page(arguments)
    raise ToolError(f"unknown tool: {name}")


def handle_request(message: dict[str, Any]) -> None:
    """Handle one incoming JSON-RPC request."""

    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params", {})

    if method == "initialize":
        send_response(
            request_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        )
        return

    if method == "notifications/initialized":
        return

    if method == "tools/list":
        send_response(request_id, {"tools": TOOLS})
        return

    if method == "tools/call":
        try:
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            if not isinstance(arguments, dict):
                raise ToolError("tool arguments must be an object")
            text = call_tool(str(tool_name), arguments)
            record_doc_lookup(str(tool_name), arguments)
            send_response(request_id, tool_text_result(text))
        except ToolError as error:
            send_response(request_id, tool_text_result(str(error), is_error=True))
        return

    if method in {"ping", "health"}:
        send_response(request_id, {"ok": True})
        return

    if request_id is not None:
        send_error(request_id, -32601, f"method not found: {method}")


def run_self_test() -> int:
    """Run a small smoke test suite for the docs helpers."""

    workspace_arguments: dict[str, str] = {}
    if (workspace_root(".") / "Cargo.toml").is_file():
        workspace_arguments["workspace_path"] = "."
        print(resolve_workspace_context(workspace_arguments))
    else:
        print("workspace context: skipped (no Cargo.toml in current directory)")
    print()
    print(run_cargo_search("gamut", 3, workspace_arguments.get("workspace_path")))
    print()
    print(get_crate_metadata({"crate": "palette", **workspace_arguments}))
    print()
    print(search_iced_items({"query": "Task", "version": "0.14.0", "limit": 3}))
    print()
    print(search_crate_items({"crate": "palette", "query": "Srgba", "limit": 3}))
    print()
    print(search_rust_docs({"query": "borrow checker", "source": "reference", "limit": 3}))
    print()
    print(lookup_error_code({"code": "E0382"})[:1000])
    return 0


def main() -> int:
    """Start the docs server or run the requested maintenance mode."""

    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        return run_self_test()

    while True:
        message = read_message()
        if message is None:
            return 0
        handle_request(message)


if __name__ == "__main__":
    raise SystemExit(main())
