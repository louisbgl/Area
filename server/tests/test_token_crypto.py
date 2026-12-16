import base64

import pytest
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.engine import Dialect

from area_server.connections.crypto import EncryptedToken, token_cipher


def test_ciphertext_is_randomized_and_round_trips() -> None:
    column = EncryptedToken()
    first = column.process_bind_param("secret", Dialect())
    assert first != column.process_bind_param("secret", Dialect())
    assert first is not None and "secret" not in first
    assert column.process_result_value(first, Dialect()) == "secret"
    assert column.process_bind_param(None, Dialect()) is None
    assert column.process_result_value(None, Dialect()) is None


@pytest.mark.parametrize("keys", [None, "", "bad-key"])
def test_missing_or_invalid_key_is_refused(
    monkeypatch: pytest.MonkeyPatch, keys: str | None
) -> None:
    if keys is None:
        monkeypatch.delenv("TOKEN_ENCRYPTION_KEYS")
    else:
        monkeypatch.setenv("TOKEN_ENCRYPTION_KEYS", keys)
    with pytest.raises(ValueError, match="TOKEN_ENCRYPTION_KEYS"):
        token_cipher()


def test_one_changed_byte_plaintext_and_wrong_keys_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    encrypted = token_cipher().encrypt(b"secret")
    changed = bytearray(base64.urlsafe_b64decode(encrypted))
    changed[30] ^= 1
    column = EncryptedToken()
    for value in (base64.urlsafe_b64encode(changed).decode(), "plaintext-token"):
        with pytest.raises(ValueError, match="failed authentication"):
            column.process_result_value(value, Dialect())
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    with pytest.raises(ValueError, match="failed authentication"):
        column.process_result_value(encrypted.decode(), Dialect())


def test_rotation_reads_old_tokens_but_writes_with_new_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old_key, new_key = Fernet.generate_key(), Fernet.generate_key()
    old, new = Fernet(old_key), Fernet(new_key)
    encrypted = old.encrypt(b"secret")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEYS", f"{new_key.decode()},{old_key.decode()}")
    cipher = token_cipher()
    assert cipher.decrypt(encrypted) == b"secret"
    assert new.decrypt(cipher.encrypt(b"secret")) == b"secret"
    rotated = cipher.rotate(encrypted)
    assert new.decrypt(rotated) == b"secret"
    with pytest.raises(InvalidToken):
        old.decrypt(rotated)
