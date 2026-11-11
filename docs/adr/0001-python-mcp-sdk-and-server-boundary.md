# ADR-0001: Python MCP SDK and server boundary

- Status: Accepted
- Date: 2026-11-11
- Requirements: FR-5.4, FR-5.5, FR-6.1, FR-6.5, NFR-SEC-3, NFR-MAINT-1, NFR-TEST-1, NFR-USE-1, SE-2, SE-3, SE-6, TQ-1, TQ-2, TQ-3, TQ-4, TQ-6

## Context

The first release needs a local stdio MCP server whose external contract remains stable while provider, persistence, scoring, clock, and later transport implementations evolve. The SRS requires typed tools and resources, schema validation, stable domain errors, and offline tests. The host owns conversational presentation and user consent. The server owns product validation and confirmation enforcement.

## Decision

Use the official `mcp` Python SDK major version 2. Add it when the transport implementation starts with the dependency range `mcp[cli]>=2,<3`. Review releases before widening the upper bound. The project requires Python 3.11 or later, which satisfies the SDK's published Python requirement. Pinning the exact resolved version belongs in the package lock or deployment environment once one is adopted.

Expose a composition root at `youtube_intelligence_mcp.transport.stdio:main`. It creates the SDK server and registers the six SRS tools plus the two read-only resources. The release entry point runs the server over stdio. The future HTTP transport creates a separate adapter around the same application service composition root and does not register alternate domain handlers.

Register these tools through SDK decorators or the equivalent explicit SDK registration API:

| Capability | Handler service | Write risk |
| --- | --- | --- |
| `find_similar_videos` | video discovery | none |
| `find_similar_channels` | channel discovery | none |
| `recommend_videos` | recommendation | none |
| `analyze_engagement` | engagement analysis | none |
| `plan_playlist` | playlist planning | none |
| `create_playlist` | playlist creation | high |

Register `youtube://quota/status` and `youtube://proposals/{id}` as read-only resources. Resource views contain bounded, structured domain data and no credentials, raw provider payloads, or unnecessary library data.

Use type annotations and SDK-generated JSON Schema for protocol-level shape validation. Each handler then constructs an explicit domain command that validates canonical identifiers, URLs, enumerations, lengths, numeric bounds, date ranges, and cross-field constraints. Provider responses are mapped into internal values before domain logic uses them. No handler accepts a provider payload as a domain input.

Define a `DomainError` value with a stable `code`, a safe plain-language `message`, an actionable `recovery`, and optional non-sensitive field details. Map known errors at the transport boundary to an SDK tool error with this structured payload. Keep protocol errors for malformed MCP messages. Unexpected exceptions receive a correlation identifier, a generic internal-error response, and redacted local diagnostics. The initial domain code catalog is `validation_error`, `not_found`, `unavailable`, `authorization_required`, `permission_denied`, `quota_exceeded`, `rate_limited`, `proposal_missing`, `proposal_expired`, `proposal_consumed`, `confirmation_mismatch`, `partial_write`, and `internal_error`.

Application services depend on protocols owned by the domain layer. The `YouTubeProvider` protocol exposes only operations required by use cases, such as resolving canonical references, fetching metadata, discovering candidates, reading authorised library signals, and creating playlists or playlist items. Separate protocols cover `QuotaPolicy`, `CacheRepository`, `ProposalRepository`, `CredentialStore`, `Clock`, and `Ranker`. The Google adapter implements `YouTubeProvider` later. The transport never calls Google or SQLite directly.

Tests use a deterministic `FakeYouTubeProvider` plus fake clock, repositories, credential store, and ranker. The fake records calls and can return fixtures or named failures. Unit tests call services directly. MCP integration and system tests invoke the registered handlers over an in-memory SDK transport or equivalent test transport. A counting fake proves quota refusal triggers zero provider calls. No CI test uses Google services.

## Consequences

The SDK supplies capability negotiation, stdio JSON-RPC handling, tool/resource registration, and JSON Schema generation. The application maintains its own domain command validation and error mapping so host behavior and SDK changes do not define product semantics. A major SDK upgrade requires an ADR update, contract-test run, and review of tool/resource schema output and error mapping.

The transport package becomes a thin adapter. Domain and application packages remain usable from tests and a later Streamable HTTP adapter. Provider calls, OAuth configuration, persistence implementation, and product feature implementation are deferred to their scoped Stage 2 and Stage 3 tasks.

## Evidence

- [[MCP architecture and trust boundaries]] supports keeping host consent and presentation separate from focused server capabilities.
- [[MCP resources and stable URIs]] supports stable, read-only quota and proposal resources.
- [[MCP tools and human confirmation]] supports narrow `create_playlist` input and server-side confirmation enforcement.
- [[YouTube quota planning]] supports preflight before provider activity and a counting fake for zero-call verification.
- [Official MCP Python SDK documentation](https://py.sdk.modelcontextprotocol.io/) identifies v2 as the current stable line, supports Python 3.11 or later, and documents tools, resources, schema generation, and standard transports.
