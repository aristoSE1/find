# MCP server boundary

This design makes the local stdio server a protocol adapter over deterministic application services. It implements the Stage 2 portion of SE-2 and is governed by ADR-0001.

```mermaid
flowchart LR
    H[MCP host] --> T[stdio transport]
    T --> V[command validation and error mapping]
    V --> A[application services]
    A --> Q[quota policy]
    A --> R[ranker]
    A --> P[provider protocol]
    A --> S[repository protocols]
    P --> G[official Google adapter]
    S --> D[SQLite adapter]
```

## Transport contract

The stdio entry point is `youtube_intelligence_mcp.transport.stdio:main`. It registers the tool and resource names in ADR-0001 and runs the SDK's stdio coroutine on an explicit Trio backend. Tool annotations generate the protocol schema. The complete S2-07 contract is recorded in [MCP tool and resource contract](mcp-tool-resource-contract.md). Domain command construction performs every SRS-required semantic check. The resource URI `youtube://proposals/{id}` reads the exact persisted proposal view. Resource reads cannot consume or modify a proposal.

The `find_similar_videos` input schema accepts one `video_reference` value. The value may be a canonical 11-character YouTube video ID, an HTTPS `youtube.com/watch?v=...` URL, an HTTPS `youtube.com/shorts/...` URL, or an HTTPS `youtu.be/...` URL. Domain parsing returns one immutable canonical video ID before any provider request. Unsupported schemes and hosts, userinfo, malformed paths, whitespace, missing IDs, and ambiguous query values return `validation_error` with field and recovery guidance. The current Stage 3 service seam validates this value before quota preflight and provider execution. The integrated service hydrates and ranks bounded candidates locally; see the video similarity baseline.

Every tool result includes only its documented structured result. Each failure produces the stable `DomainError` payload with `code`, `message`, `recovery`, and safe field details. The adapter assigns a correlation identifier and records redacted diagnostics.

## Service and provider boundary

Application services own workflow order. They ask `QuotaPolicy` for a preflight estimate before any provider operation. They request data through `YouTubeProvider` and map it to domain values. They use `Ranker` for deterministic local scoring, `Clock` for expiry checks, and repository protocols for cache, quota, and proposal state. Adapter implementations have no route back into transport handlers.

`create_playlist` is a service that verifies an unexpired, immutable, single-use proposal and a matching explicit confirmation before its first write. Proposal state changes use repository transactions. The official Google adapter receives validated commands and returns mapped outcomes.

## Test boundary

The test composition root supplies fakes for every external protocol. A fake provider records each attempted operation, supports fixture data and named failures, and does not make network calls. Integration tests assert handler schema behavior, domain-error mapping, resource content, correlation identifiers, and call order. System tests exercise the registered MCP capabilities. A quota-refusal case asserts zero fake-provider calls.

## Related designs

SQLite schema/migrations, protected OAuth and durable quota accounting are documented in their architecture records and ADR-0003/0004/0005. Streamable HTTP remains future scope; the first release uses local stdio.
