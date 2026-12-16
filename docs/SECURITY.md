# SEC-CRYPTO: third-party tokens at rest

Issue: [#50](https://github.com/louisbgl/Area/issues/50).

## Protection and limits

Only `connections.access_token` and `connections.refresh_token` are covered. These
credentials let workflows call the provider with the user's granted permissions.
They must remain recoverable, unlike Area's own session tokens, which stay hashed.

The `cryptography` library's Fernet combines AES-128-CBC with HMAC-SHA256 and random
IVs. It authenticates ciphertext before returning plaintext. `EncryptedToken`, a
SQLAlchemy column type, encrypts bound values and decrypts results. This covers
initial connections, upserts on reconnection, refresh updates and runner reads.
`NULL` refresh tokens stay `NULL`; plaintext, tampered values and wrong keys fail
closed before a provider call. There is no plaintext fallback.

A database-only dump contains ciphertext. The running server still needs plaintext
in memory to call providers. Compromise of the server or the encryption keys defeats
this protection. Fernet does not prevent deletion, replay, or swapping valid encrypted
values between rows. Old plaintext backups remain sensitive.

## Keys, deployment and rotation

See [the setup and rotation commands](../CONTRIBUTING.md#oauth-token-encryption).
`TOKEN_ENCRYPTION_KEYS` is injected separately from the database, using ignored `.env`
in development and a secret store in deployment. No real key is checked in. Missing
or malformed keys stop server startup and the encryption migration.

Migration `47c12b9c0d13` encrypts existing plaintext values in a transaction without
changing the column types. Stop old server instances before migration; old versions
cannot read ciphertext. Downgrade is deliberately refused to avoid writing plaintext
back into the database. Keep protected backups and their required keys separately.

Multiple comma-separated keys allow a controlled rotation: the first encrypts new
writes; all configured keys can read. The rotation command locks existing rows and
re-encrypts both columns in one transaction. Invalid data aborts the transaction.
Retire the old key only after rotation and after accounting for older backups.

## Reproducible evidence

Run from `server/`, with Docker available:

```sh
uv run pytest -q tests/test_token_crypto.py tests/test_connections.py tests/test_migrations.py
```

Tests use ephemeral keys, an isolated PostgreSQL container and fake provider tokens;
no real account credentials are needed.

| Requirement | Evidence |
| --- | --- |
| Before/after database snapshot | `test_existing_plaintext_tokens_are_encrypted_and_rotated` creates the pre-encryption schema and stores `legacy-access` / `legacy-refresh`. A raw `SELECT access_token, refresh_token FROM connections` returns those strings before migration. After upgrade, the same raw query returns different encrypted strings; decrypting each reproduces the original value. |
| Alter one byte | `test_tampered_stored_tokens_are_refused_before_provider_call` flips one byte of the decoded stored ciphertext, for each token column. Disconnect fails authentication and no provider request is made. |
| Reject wrong key / plaintext | `test_one_changed_byte_plaintext_and_wrong_keys_are_refused` verifies all three rejection cases. |
| No fixed ciphertext | `test_ciphertext_is_randomized_and_round_trips` encrypts the same token twice and checks the results differ and decrypt correctly. |
| Existing data after rotation | The migration/rotation test rewrites existing tokens, removes the old key, verifies both values can be read with only the new key, and checks the old key can no longer decrypt. |
| No tokens in logs | `test_full_token_lifecycle_does_not_log_secrets` captures DEBUG logs through connection, refresh, listing and revocation and asserts the fake access tokens, refresh tokens and client secret are absent. |

SQLAlchemy's production and migration engines hide bound parameters in database
exceptions. Provider errors log status/type information rather than response bodies
or authorization headers. Do not enable HTTP wire logging or print token-bearing
objects in deployments: the log test covers the implemented lifecycle, not arbitrary
external logging instrumentation.
