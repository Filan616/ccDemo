"""Phase 1 path safety tests."""
from __future__ import annotations

from pathlib import Path

import pytest

from agent.utils.paths import PathSecurityError, assert_not_sensitive, ensure_inside


def test_ensure_inside_accepts_child(tmp_path: Path) -> None:
    base = tmp_path / "project"
    base.mkdir()
    (base / "a.txt").write_text("x")
    out = ensure_inside(base / "a.txt", base)
    assert out == (base / "a.txt").resolve()


def test_ensure_inside_rejects_sibling(tmp_path: Path) -> None:
    base = tmp_path / "project"
    sibling = tmp_path / "project_backup"
    base.mkdir()
    sibling.mkdir()
    with pytest.raises(PathSecurityError):
        ensure_inside(sibling / "x.txt", base)


def test_ensure_inside_rejects_traversal(tmp_path: Path) -> None:
    base = tmp_path / "project"
    base.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("nope")
    with pytest.raises(PathSecurityError):
        ensure_inside(base / ".." / "secret.txt", base)


def test_assert_not_sensitive_blocks_env() -> None:
    with pytest.raises(PathSecurityError):
        assert_not_sensitive(".env")


def test_assert_not_sensitive_blocks_pem() -> None:
    with pytest.raises(PathSecurityError):
        assert_not_sensitive("server.pem")


def test_assert_not_sensitive_blocks_id_rsa() -> None:
    with pytest.raises(PathSecurityError):
        assert_not_sensitive("/home/user/.ssh/id_rsa")


def test_assert_not_sensitive_allows_regular_file() -> None:
    assert_not_sensitive("readme.md")
