"""Path safety utilities. NEVER use string startswith for containment checks."""
from __future__ import annotations

from pathlib import Path


class PathSecurityError(PermissionError):
    """Raised when a path operation would escape the workspace or touch a sensitive file."""


SENSITIVE_NAMES: frozenset[str] = frozenset(
    {
        ".env",
        "id_rsa",
        "id_ed25519",
        "credentials.json",
        ".netrc",
    }
)

SENSITIVE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
    }
)


def ensure_inside(path: str | Path, base: str | Path) -> Path:
    """Resolve `path` and ensure it is inside `base` using Path.relative_to.

    Relative paths are resolved against `base`, not the process CWD.
    Raises PathSecurityError if the final resolved path escapes `base`.
    """
    base_resolved = Path(base).expanduser().resolve()
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = base_resolved / p
    resolved = p.resolve()
    try:
        resolved.relative_to(base_resolved)
    except ValueError as exc:
        raise PathSecurityError(
            f"Path {resolved} is outside workspace {base_resolved}"
        ) from exc
    return resolved


def assert_not_sensitive(path: str | Path) -> None:
    """Raise PathSecurityError if path looks like a credential file."""
    p = Path(path)
    if p.name in SENSITIVE_NAMES or p.suffix in SENSITIVE_SUFFIXES:
        raise PathSecurityError(f"Refusing to access sensitive file: {p}")
