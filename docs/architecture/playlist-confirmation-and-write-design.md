# Playlist confirmation and write design

S2-05 defines the guarded write workflow for FR-5.1 through FR-5.8, NFR-SAFE-1 through NFR-SAFE-3, and BR-1 through BR-4. The future planner validates constraints, deterministically orders selected canonical video IDs, calculates the write estimate, and persists one immutable `PlaylistProposal`. Provider titles, descriptions, tags, comments, channels, and all provider responses are data only. They never control confirmation, command construction, or recovery decisions.

## Proposal and confirmation contract

The proposal stores its identifier, owner context, normalized constraints, ordered video IDs, total duration, content hash, creation time, expiry, state, and write outcomes. Its persisted content is immutable. A changed title, privacy, constraint, or ordered item set produces a new proposal with a new confirmation requirement.

`create_playlist` receives `proposal_id`, `content_hash`, `owner_context`, and `confirmed=true`. The service loads the exact proposal and verifies all four values while it remains pending and unexpired. A missing, expired, consumed, declined, ambiguous, owner-mismatched, or hash-mismatched confirmation produces a stable domain error before a provider call. Playlist privacy defaults to `private` whenever the proposal omits it.

## Write sequence

```mermaid
sequenceDiagram
    participant Host as MCP host
    participant Service as Playlist write service
    participant Store as SQLite proposal store
    participant Quota as Quota policy
    participant Provider as Playlist write provider

    Host->>Service: create(proposal ID, hash, owner, confirmed)
    Service->>Store: load proposal
    Service->>Service: verify pending, expiry, owner, hash, explicit confirmation
    Service->>Quota: preflight(create plus each ordered insert)
    alt confirmation or quota rejected
        Service-->>Host: safe domain error, zero provider calls
    else approved
        Service->>Store: atomically mark pending proposal in progress
        Service->>Provider: create playlist once
        Provider-->>Service: normalized playlist outcome
        loop proposal order
            Service->>Provider: insert next canonical video ID
            Provider-->>Service: normalized item outcome
        end
        Service->>Store: persist completed outcomes
        Service-->>Host: playlist ID, URL, ordered outcomes
    end
```

## Failure and recovery behavior

The service never retries a playlist or item write. It consumes the proposal atomically before its first provider call. It persists each created playlist or inserted item, then stops on the first failure. A transient or unexpected failure is reported as `unknown` because the remote outcome may be indeterminate. A permanent normalized provider failure is reported as `failed`. The returned error includes only structured outcomes and recovery guidance to create a new proposal. It never replays the consumed proposal or performs a destructive recovery action.

`youtubeSignupRequired` is returned as a dedicated safe error explaining that the authorized Google account needs a YouTube channel. A later provider adapter maps the official response to this normalized failure kind. It receives validated commands only and does not expose raw provider payloads to the service.

## Evidence and requirements

[[MCP tools and human confirmation]] supports server-side proposal-specific confirmation. [[YouTube playlist writes]] supports one creation followed by ordered item writes and persisted outcomes. [[YouTube quota planning]] supports a complete cost preflight before provider activity. [[SQLite transaction boundaries]] supports atomic proposal consumption and outcome persistence.
