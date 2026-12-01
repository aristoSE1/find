# FR-6.4: OS credential vault implementation

`credentials/secure_store.py` implements the secure-storage boundary described by
[ADR-0003](../adr/0003-oauth-credential-and-trusted-identity-boundary.md).
The ADR's OAuth refinement and complete live composition still require review;
this component alone does not authorize real sign-in or prove OAuth completion.

`OSKeyringCredentialStore` uses direct Windows Credential Manager operations
through pywin32 (one `CredWrite` per replacement, no keyring shadow backup).
The pywin32 input contract takes `CredentialBlob` as Unicode text and performs
the UTF-16 conversion itself; passing pre-encoded bytes raises `TypeError` before
any native write. `CredRead` byte results are decoded as UTF-16LE. The Windows
mock enforces that input type and models the returned bytes, preserving the
single-write replacement and owner isolation tests. See the
[pywin32 implementation](https://github.com/mhammond/pywin32/blob/main/win32/src/win32credmodule.cpp).
On macOS and Linux it explicitly selects Keychain or Secret Service through the maintained
[keyring package](https://keyring.readthedocs.io/en/stable/). It does not consult
the configurable third-party backend selector, use a chainer, or fall back to a
plaintext file. An unavailable/locked/unsupported vault produces a fixed safe
error. Headless Linux needs an available Secret Service; otherwise sign-in must
fail closed. CI uses an injected in-memory synthetic backend.

Each opaque owner has its own service target and one versioned JSON value containing the verified subject,
access and refresh tokens, aware UTC expiry, and granted YouTube scopes. The whole
record is replaced in one native vault write, avoiding torn subject/token pairs.
No record is placed in SQLite, the repository, diagnostic logs, or MCP results.
Record representations omit all fields. Unknown schemas, corrupt values,
unrecognized scopes and malformed records fail closed without deleting evidence.
Backend exception text is suppressed. Limits are local validation bounds; a
native backend may impose a smaller record limit and fail safely.

`locked()` serializes load/refresh/save and clear transitions across store
instances **in this process**. It is not a cross-process lock or compare-and-swap
mechanism. The OAuth session composition must enforce one active writer and
verified subject/owner binding before using this store. It must preserve the old
refresh token if Google omits a replacement, and never update the stored record
after failed exchange or identity verification. Account switching and revocation
must invalidate the bound session as well as changing/deleting its record.

`tests/test_secure_store.py` verifies owner isolation, reopen, replacement,
clearing, corruption, safe failures and explicit native-backend selection without
using a real credential vault. See [[Security and privacy]] and
[[Google OAuth for installed applications]].
