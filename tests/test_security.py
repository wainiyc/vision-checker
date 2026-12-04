from __future__ import annotations

import pytest

from visioncheck.security import (
    Vault,
    VaultError,
    format_code,
    normalize_code,
    unwrap_secret,
    wrap_secret,
)


@pytest.fixture()
def vault(tmp_path):
    return Vault(tmp_path)


def test_wrap_roundtrip():
    secret = b"0123456789abcdef" * 4
    blob = wrap_secret(secret, "password")
    assert unwrap_secret(blob, "password") == secret
    assert unwrap_secret(blob, "wrong") is None


def test_create_and_unlock(vault):
    key, code = vault.create("password123")
    assert len(key) == 64
    assert len(normalize_code(code)) == 24
    assert vault.unlock("password123") == key
    with pytest.raises(VaultError):
        vault.unlock("wrong-password")


def test_recovery_code_unlock(vault):
    key, code = vault.create("password123")
    assert vault.unlock_with_recovery(code) == key
    assert vault.unlock_with_recovery(format_code(code)) == key
    with pytest.raises(VaultError):
        vault.unlock_with_recovery("0000-0000-0000-0000-0000-0000")


def test_change_password_keeps_recovery(vault):
    key, code = vault.create("old-password")
    vault.change_password("old-password", "new-password")
    assert vault.unlock("new-password") == key
    with pytest.raises(VaultError):
        vault.unlock("old-password")
    assert vault.unlock_with_recovery(code) == key


def test_reset_password_by_recovery(vault):
    key, code = vault.create("old-password")
    returned = vault.reset_password(code, "brand-new-pw")
    assert returned == key
    assert vault.unlock("brand-new-pw") == key


def test_regenerate_recovery_invalidates_old(vault):
    key, old_code = vault.create("password123")
    new_code = vault.regenerate_recovery("password123")
    assert new_code != old_code
    with pytest.raises(VaultError):
        vault.unlock_with_recovery(old_code)
    assert vault.unlock_with_recovery(new_code) == key


def test_missing_vault_raises(tmp_path):
    with pytest.raises(VaultError):
        Vault(tmp_path).unlock("anything")
