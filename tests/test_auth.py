"""
Tests for the Auth0 wiring and the encrypted OAuth token store in server.py.

No real Auth0: a local OIDC discovery document stands in for the tenant, so the
real FastMCP Auth0Provider is constructed with SOMA's arguments (catching any
signature drift in a FastMCP upgrade) without network access.
"""

import hashlib
import json
import logging
import os
import shutil
import stat as stat_module
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastmcp.server.auth.providers.auth0 import Auth0Provider

from soma_mcp import server
from soma_mcp.config import TOKEN_STORE_DIRNAME, ConfigurationError, TokenStorage

SECRET = "client-secret-that-must-never-be-echoed"


def _storage(tmp_path: Path, key: bytes | None = None) -> TokenStorage:
    return TokenStorage(directory=Path(tmp_path) / TOKEN_STORE_DIRNAME,
                        jwt_signing_key="a-long-test-signing-key",
                        encryption_key=(key or Fernet.generate_key()).decode())


def test_no_auth_configured_builds_an_unauthenticated_server():
    assert server.build_server().auth is None


def test_partial_auth_refuses_to_build(monkeypatch):
    monkeypatch.setenv("AUTH0_CONFIG_URL", "https://tenant.example/.well-known/openid-configuration")
    monkeypatch.setenv("AUTH0_CLIENT_SECRET", SECRET)
    with pytest.raises(ConfigurationError) as exc:
        server.build_server()
    assert SECRET not in str(exc.value)


def test_complete_auth_constructs_auth0_provider(auth_env):
    mcp = server.build_server()
    assert isinstance(mcp.auth, Auth0Provider)


def test_persistent_storage_uses_encrypted_filetree_on_the_data_volume(
        auth_env, monkeypatch, tmp_path):
    monkeypatch.setenv("MCP_JWT_SIGNING_KEY", "a-long-test-signing-key")
    monkeypatch.setenv("MCP_STORAGE_ENCRYPTION_KEY", Fernet.generate_key().decode())
    mcp = server.build_server()
    assert isinstance(mcp.auth, Auth0Provider)
    assert (Path(tmp_path) / TOKEN_STORE_DIRNAME).is_dir()


def test_invalid_encryption_key_fails_clearly_without_echoing_it(auth_env, monkeypatch):
    monkeypatch.setenv("MCP_JWT_SIGNING_KEY", "a-long-test-signing-key")
    monkeypatch.setenv("MCP_STORAGE_ENCRYPTION_KEY", "not-a-fernet-key")
    with pytest.raises(ConfigurationError, match="MCP_STORAGE_ENCRYPTION_KEY") as exc:
        server.build_server()
    assert "not-a-fernet-key" not in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_legacy_diskstore_directory_is_reported_not_read(auth_env, monkeypatch, tmp_path, caplog):
    legacy = Path(tmp_path) / "mcp_tokens"
    legacy.mkdir()
    (legacy / "cache.db").write_bytes(b"pickle data that must never be loaded")
    monkeypatch.setenv("MCP_JWT_SIGNING_KEY", "a-long-test-signing-key")
    monkeypatch.setenv("MCP_STORAGE_ENCRYPTION_KEY", Fernet.generate_key().decode())
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        server.build_server()
    assert "pre-0.2 DiskStore" in caplog.text
    assert (legacy / "cache.db").read_bytes().startswith(b"pickle data")


@pytest.mark.anyio
async def test_token_store_is_encrypted_at_rest_and_survives_restart(tmp_path):
    key = Fernet.generate_key()
    store = server._token_storage(_storage(tmp_path, key))
    await store.put(key="https://claude.ai/oauth/client-metadata", collection="clients",
                    value={"refresh_token": "plaintext-refresh-token"})

    root = Path(tmp_path) / TOKEN_STORE_DIRNAME
    files = [p for p in root.rglob("*") if p.is_file()]
    assert files, "nothing was persisted"
    for path in files:
        assert b"plaintext-refresh-token" not in path.read_bytes()
    # The URL-shaped key became one sanitized file name directly inside its
    # collection directory: no "://", no extra path segments, no traversal.
    [entry] = [p.relative_to(root) for p in files if p.parent != root]
    assert entry.parts[0] == "clients" and len(entry.parts) == 2
    assert "://" not in str(entry) and ".." not in entry.parts

    restarted = server._token_storage(_storage(tmp_path, key))
    value = await restarted.get(key="https://claude.ai/oauth/client-metadata",
                                collection="clients")
    assert value == {"refresh_token": "plaintext-refresh-token"}


@pytest.mark.anyio
async def test_token_store_file_names_are_pinned(tmp_path):
    """A py-key-value-aio release that renames these files makes every stored token unfindable."""
    store = server._token_storage(_storage(tmp_path))
    await store.put(key="https://claude.ai/oauth/mcp-oauth-client-metadata",
                    collection="mcp-oauth-proxy-clients", value={"client": "c"})
    await store.put(key=hashlib.sha256(b"refresh-token").hexdigest(),
                    collection="mcp-refresh-tokens", value={"refresh": "r"})

    root = Path(tmp_path) / TOKEN_STORE_DIRNAME
    on_disk = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    assert on_disk == [
        "S_mcp_oauth_proxy_clients-4db71f6a-info.json",
        "S_mcp_oauth_proxy_clients-4db71f6a/"
        "S_https_claude_ai_oauth_mcp_oauth_client_metadata-87035c02.json",
        "S_mcp_refresh_tokens-9a3839fb-info.json",
        "S_mcp_refresh_tokens-9a3839fb/"
        "0eb17643d4e9261163783a420859c92c7d212fa9624106a12b510afbec266120.json",
    ]


@pytest.mark.anyio
async def test_wrong_key_reads_as_missing_never_as_plaintext(tmp_path):
    first = server._token_storage(_storage(tmp_path))
    await first.put(key="client", collection="clients", value={"token": "t"})
    rotated = server._token_storage(_storage(tmp_path))  # a different random key
    assert await rotated.get(key="client", collection="clients") is None


def test_existing_store_directory_is_restricted_to_the_service_user(tmp_path):
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir(mode=0o755)
    directory.chmod(0o755)
    server._token_storage(_storage(tmp_path))
    assert directory.stat().st_mode & 0o777 == 0o700


def test_single_user_with_auth0_warns_about_open_access(auth_env, monkeypatch, caplog):
    monkeypatch.setenv("MCP_SINGLE_USER", "1")
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        server.build_server()
    assert "every account that can sign in" in caplog.text


def _not_owner(self, mode):
    raise PermissionError("operation not permitted")


def _owned_by_root(monkeypatch, directory: Path) -> None:
    """Make `directory` report st_uid 0, as a root-owned volume would."""
    real_stat = Path.stat

    def stat(self, *args, **kwargs):
        result = real_stat(self, *args, **kwargs)
        if self != directory:
            return result
        fields = list(result)
        fields[stat_module.ST_UID] = 0
        return os.stat_result(fields)

    monkeypatch.setattr(Path, "stat", stat)


@pytest.mark.parametrize("service_uid", [4242, 0])
def test_store_directory_owned_by_another_account_refuses(tmp_path, monkeypatch, service_uid):
    # chmod stays real: an owner that is neither the service user nor root can
    # make the directory writable again, so a successful chmod is not enough.
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o750)
    if directory.stat().st_uid == 0:  # running as root: hand the directory to someone else
        os.chown(directory, 4243, -1)
    monkeypatch.setattr(os, "geteuid", lambda: service_uid, raising=False)
    with pytest.raises(ConfigurationError, match="owned by another account"):
        server._token_storage(_storage(tmp_path))
    assert directory.stat().st_mode & 0o777 == 0o750


def test_store_directory_owned_by_root_and_private_continues(tmp_path, monkeypatch, caplog):
    # Writable by the service user all the same (an ACL, for example): the
    # test runner owns the real directory, so os.access says yes.
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o750)
    _owned_by_root(monkeypatch, directory)
    monkeypatch.setattr(os, "geteuid", lambda: 4242, raising=False)
    monkeypatch.setattr(Path, "chmod", _not_owner)
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        server._token_storage(_storage(tmp_path))
    assert "writable by this user and not by group or others, continuing" in caplog.text


def test_store_directory_owned_by_root_and_not_writable_refuses(tmp_path, monkeypatch):
    # The usual root-owned 0700/0750 volume under a non-root service: private,
    # but the service user cannot create a single entry in it.
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o750)
    _owned_by_root(monkeypatch, directory)
    monkeypatch.setattr(os, "geteuid", lambda: 4242, raising=False)
    monkeypatch.setattr(Path, "chmod", _not_owner)
    monkeypatch.setattr(os, "access", lambda path, mode, **kwargs: False)
    with pytest.raises(ConfigurationError, match="not writable by the service user"):
        server._token_storage(_storage(tmp_path))


def test_store_directory_not_writable_refuses_even_when_chmod_works(tmp_path, monkeypatch):
    # CAP_FOWNER without CAP_DAC_OVERRIDE: the service can chmod a root-owned
    # directory to 0700 and still not create a single entry in it.
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    _owned_by_root(monkeypatch, directory)
    monkeypatch.setattr(os, "geteuid", lambda: 4242, raising=False)
    monkeypatch.setattr(os, "access", lambda path, mode, **kwargs: False)
    with pytest.raises(ConfigurationError, match="not writable by the service user"):
        server._token_storage(_storage(tmp_path))
    assert directory.stat().st_mode & 0o777 == 0o700  # chmod itself succeeded


def test_store_directory_owned_by_root_and_group_writable_refuses(tmp_path, monkeypatch):
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o775)
    _owned_by_root(monkeypatch, directory)
    monkeypatch.setattr(os, "geteuid", lambda: 4242, raising=False)
    monkeypatch.setattr(Path, "chmod", _not_owner)
    with pytest.raises(ConfigurationError, match="writable by group or others"):
        server._token_storage(_storage(tmp_path))


def test_store_directory_writable_by_others_that_cannot_be_fixed_refuses(tmp_path, monkeypatch):
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o777)
    monkeypatch.setattr(Path, "chmod", _not_owner)
    with pytest.raises(ConfigurationError, match="writable by group or others"):
        server._token_storage(_storage(tmp_path))


def test_store_directory_not_ours_but_private_continues(tmp_path, monkeypatch, caplog):
    directory = Path(tmp_path) / TOKEN_STORE_DIRNAME
    directory.mkdir()
    directory.chmod(0o750)
    monkeypatch.setattr(Path, "chmod", _not_owner)
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        server._token_storage(_storage(tmp_path))
    assert "writable by this user and not by group or others, continuing" in caplog.text


COLLECTION = "mcp-refresh-tokens"
INFO_NAME = "S_mcp_refresh_tokens-9a3839fb-info.json"


def _snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    return {p.relative_to(root).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}


@pytest.mark.anyio
async def test_token_store_survives_moving_the_data_directory(tmp_path, caplog):
    key = Fernet.generate_key()
    old = tmp_path / "a"
    new = tmp_path / "b"
    store = server._token_storage(_storage(old, key))
    await store.put(key="k", collection=COLLECTION, value={"refresh": "r"})

    new.mkdir()
    new_root = new / TOKEN_STORE_DIRNAME
    shutil.move(old / TOKEN_STORE_DIRNAME, new_root)
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        moved = server._token_storage(_storage(new, key))
    assert await moved.get(key="k", collection=COLLECTION) == {"refresh": "r"}
    recorded = json.loads((new_root / INFO_NAME).read_text())["directory"]
    assert Path(recorded) == new_root.resolve() / INFO_NAME.removesuffix("-info.json")
    assert "outdated OAuth collection info" in caplog.text


@pytest.mark.anyio
async def test_unmoved_token_store_is_left_untouched(tmp_path, caplog):
    key = Fernet.generate_key()
    store = server._token_storage(_storage(tmp_path, key))
    await store.put(key="k", collection=COLLECTION, value={"refresh": "r"})
    root = tmp_path / TOKEN_STORE_DIRNAME
    before = _snapshot(root)
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        again = server._token_storage(_storage(tmp_path, key))
    assert await again.get(key="k", collection=COLLECTION) == {"refresh": "r"}
    assert _snapshot(root) == before
    assert "outdated" not in caplog.text


@pytest.mark.anyio
async def test_token_store_behind_a_symlink_is_left_untouched(tmp_path, caplog):
    key = Fernet.generate_key()
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    store = server._token_storage(_storage(tmp_path / "link", key))
    await store.put(key="k", collection=COLLECTION, value={"refresh": "r"})
    root = tmp_path / "real" / TOKEN_STORE_DIRNAME
    before = _snapshot(root)
    with caplog.at_level(logging.WARNING, logger="soma_mcp"):
        again = server._token_storage(_storage(tmp_path / "link", key))
    assert await again.get(key="k", collection=COLLECTION) == {"refresh": "r"}
    assert _snapshot(root) == before
    assert "outdated" not in caplog.text


@pytest.mark.anyio
async def test_info_file_pointing_outside_the_store_is_replaced(tmp_path):
    key = Fernet.generate_key()
    store = server._token_storage(_storage(tmp_path, key))
    await store.put(key="k", collection=COLLECTION, value={"refresh": "r"})
    root = tmp_path / TOKEN_STORE_DIRNAME
    info = root / INFO_NAME
    data = json.loads(info.read_text())
    data["directory"] = str(tmp_path / "elsewhere" / "collection")
    info.write_text(json.dumps(data))

    fresh = server._token_storage(_storage(tmp_path, key))
    await fresh.put(key="k2", collection=COLLECTION, value={"refresh": "r2"})
    assert await fresh.get(key="k", collection=COLLECTION) == {"refresh": "r"}
    assert Path(json.loads(info.read_text())["directory"]) == \
        root.resolve() / INFO_NAME.removesuffix("-info.json")


def test_unreadable_info_file_is_left_in_place(tmp_path):
    root = tmp_path / TOKEN_STORE_DIRNAME
    root.mkdir(mode=0o700)
    broken = root / "broken-info.json"
    broken.write_text("{not json")
    no_dir = root / "nodir-info.json"
    no_dir.write_text(json.dumps({"directory": 5}))
    server._drop_relocated_collection_info(root)
    assert broken.read_text() == "{not json" and no_dir.exists()
