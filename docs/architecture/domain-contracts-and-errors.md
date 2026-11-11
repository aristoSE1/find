# Domain contracts and errors

S2-02 supplies transport-neutral validation and result contracts for application services. MCP handlers will convert SDK arguments into these values before invoking a service. Provider adapters return normalized failure kinds that are mapped here without carrying provider response text into a tool result.

## Validation contract

`validate_text`, `validate_identifier`, `validate_https_url`, `validate_enum`, `validate_integer`, and `DateRange` validate every shared primitive before use. `PageRequest` demonstrates a bounded read request with an optional inclusive ISO 8601 date range. Each invalid input returns `validation_error` with the invalid field, accepted format, and a correction example.

Feature-specific commands will compose these primitives in later tasks. They must validate a value before it reaches a provider, repository, scoring component, or clock-dependent service.

## Result contract

`ResultEnvelope` gives services a structured result with `data`, `correlation_id`, and bounded diagnostics. Transport adapters decide how to represent the envelope through MCP without returning raw provider payloads.

`DomainError` is the single predictable failure form. Its serialized payload contains `code`, `message`, `recovery`, and safe `details`. Details redact nested keys that identify token, secret, credential, authorization, private-key, or password material.

| Provider-neutral failure | Stable code | Recovery intent |
| --- | --- | --- |
| Entity not found | `not_found` | Correct the identifier or URL. |
| Entity unavailable | `unavailable` | Choose another public entity. |
| Budget exceeded | `quota_exceeded` | Narrow the request or wait for budget. |
| Rate limited | `rate_limited` | Wait before retrying. |
| Authorization expired | `authorization_required` | Sign in again. |
| Permission denied | `permission_denied` | Grant scope or choose a permitted action. |

The catalog also reserves the proposal, confirmation, partial-write, and internal codes established by ADR-0001. They will receive feature-specific mappers when those workflows are implemented.

## Evidence and requirements

This design implements FR-6.5, NFR-SEC-3, NFR-USE-1, TQ-1, and TQ-4. [[MCP architecture and trust boundaries]] supports keeping host and provider concerns outside the domain contract. [[MCP tools and human confirmation]] supports enforcing product constraints in the server. [[YouTube quota planning]] supports stable quota refusal behavior before provider activity.
