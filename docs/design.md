# Project Submission 2 · Design

The YouTube Video Intelligence MCP Server runs locally over stdio. An MCP host handles conversation and presents results. The server validates requests, coordinates bounded YouTube Data API v3 calls, ranks metadata locally, computes engagement aggregates, and plans or writes confirmed playlists. The credential adapter binds authorized operations to a verified Google account. [Approved SRS](../output/documents/YouTube_Video_Intelligence_MCP_SRS.docx)

## System architecture

![System architecture and trust boundaries](images/system-architecture.svg)

| Boundary | Responsibility | Design record |
| --- | --- | --- |
| MCP host and stdio transport | Present user choices and send typed tool calls. The server maps failures to stable errors and exposes read-only quota and proposal resources. | [MCP boundary](architecture/mcp-server-boundary.md) · [Tool and resource contract](architecture/mcp-tool-resource-contract.md) |
| Application and domain | Validate constraints, preflight entire provider workflows, rank candidates deterministically, aggregate metadata and enforce exact playlist confirmation. | [Domain contracts](architecture/domain-contracts-and-errors.md) · [Planner](architecture/playlist-constraint-planner.md) · [Engagement](architecture/offline-engagement-analysis.md) |
| Provider and credential adapters | Use official Google endpoints, project only bounded metadata, obtain OAuth credentials from the OS store and bind authorized requests to the active session. | [Provider contracts and sequence](architecture/provider-and-quota-contracts.md) · [OAuth storage](architecture/secure-oauth-store.md) |
| Local persistence | Store public cache entries, quota reservations and proposal outcomes in SQLite. Native credential storage owns all OAuth token records. | [SQLite data model](architecture/persistence-data-model.md) · [Cache and quota design](architecture/public-read-cache-quota-diagnostics.md) |

## UML sequence · Confirming a playlist

```mermaid
sequenceDiagram
    actor User
    participant Host as MCP host
    participant MCP as MCP server
    participant Store as SQLite
    participant Quota as Quota coordinator
    participant YT as YouTube adapter

    User->>Host: Request playlist plan
    Host->>MCP: plan_playlist(constraints)
    MCP->>Store: Persist pending proposal
    MCP-->>Host: Ordered items, hash, expiry and estimate
    Host-->>User: Display exact proposal and ask for confirmation
    alt User confirms that proposal
        User->>Host: Explicit approval
        Host->>MCP: create_playlist(proposal ID, hash, true)
        MCP->>MCP: Verify owner, hash, expiry, scope and state
        MCP->>Quota: Reserve playlist create and all ordered inserts
        MCP->>Store: Claim pending proposal atomically
        MCP->>YT: Create playlist once
        loop Each approved item in order until first failure
            MCP->>YT: Insert next item
            MCP->>Store: Record known outcome
        end
        MCP-->>Host: Result or structured recovery guidance
    else User declines
        User->>Host: Decline
        Host-->>User: End the workflow
    end
```

The [write design](architecture/playlist-confirmation-and-write-design.md) describes terminal failure states and replay behavior. The [persistence model](architecture/persistence-data-model.md) documents the local records and transactions.

## UML class diagram · Local state contracts

```mermaid
classDiagram
    class PlaylistProposal {
        proposal_id
        owner_context
        ordered_video_ids
        content_hash
        expires_at
        status
    }
    class CacheEntry {
        source
        canonical_entity_id
        representation_version
        expires_at
    }
    class QuotaLedgerEntry {
        window_key
        operation
        estimated_units
        consumed_units
    }
    class SqliteStore
    SqliteStore ..> PlaylistProposal : persists and claims
    SqliteStore ..> CacheEntry : reads and writes
    SqliteStore ..> QuotaLedgerEntry : reserves and settles
```

## Design submission files

- [Architecture decision records](adr/README.md) with distilled notes from the project vault.
- [brain-refine](../skills/brain/brain-refine/SKILL.md), [brain-query](../skills/brain/brain-query/SKILL.md) and [local-check](../skills/local-check/SKILL.md).
- [Obsidian vault index](../brain/index.md), [activity log](../brain/log.md), [distilled research notes](../brain/resources/Research%20index.md) and [Stage 2 review note](../brain/projects/Stage%202%20Design%20Review.md).
