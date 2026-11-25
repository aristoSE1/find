# Provider and quota contracts

S2-03 establishes an offline, replaceable boundary for provider reads. The application passes a `ProviderRequest` containing the operation, access level, and already-validated parameters. A provider adapter returns `ProviderResponse` records in an application-owned representation, or raises a normalized `ProviderFailure`. Raw Google response payloads do not cross this boundary.

## Preflight ordering

For a single read, `PreflightedReadExecutor` estimates the configured cost for every permitted attempt before invoking the provider. Multi-operation workflow callers must include their own retry bounds in their complete preflight. The single-read sequence is:

```mermaid
sequenceDiagram
    participant Service
    participant Quota as QuotaPolicy
    participant Retry as RetryExecutor
    participant Provider as YouTubeProvider
    Service->>Quota: preflight(operation, budget)
    alt estimate exceeds remaining budget
        Quota-->>Service: quota_exceeded
    else within budget
        Quota-->>Service: QuotaEstimate
        Service->>Retry: execute(provider read)
        Retry->>Provider: execute_read(request)
        Provider-->>Retry: normalized response or failure
        Retry-->>Service: response or final failure
    end
```

The provider cannot be called on a rejected preflight path. `FakeYouTubeProvider` records every request, so the integration test proves an over-budget workflow records zero calls.

## Configurable policy and retry

`QuotaPolicy` receives operation costs and `QuotaBudget` values from configuration or a later persistence adapter. It does not embed a Google quota policy. `RetryPolicy` receives an attempt limit and delay bounds. `RetryExecutor` receives `Clock` and jitter dependencies, retries only normalized transient failures, and immediately re-raises permanent or unknown failures. Public read requests use `ProviderAccess.PUBLIC` and carry no authorization dependency.

## S3-02 public video metadata service

`VideoMetadataService` consumes an already canonical `VideoReference` and creates a `ProviderRequest` with `ProviderOperation.VIDEO_METADATA`, `ProviderAccess.PUBLIC`, and only `{"video_id": reference.video_id}`. It receives a validated `VideoMetadataReadConfig` containing the configured operation cost and remaining budget, checks that the cost matches the injected `QuotaPolicy`, then delegates to `PreflightedReadExecutor`. A rejected preflight therefore reaches neither retry nor provider activity.

The service maps the first normalized provider record into the application-owned `VideoMetadata` projection. Unknown, malformed, or extra provider fields are ignored, and the canonical ID comes from the validated reference. Empty responses map to `not_found`; normalized provider failures map to stable domain codes; unexpected exceptions map to a safe `internal_error`. No OAuth lookup, cache, ranking, transport, or live Google call is part of this service.

## Evidence and requirements

This design implements FR-6.1, FR-6.2, FR-6.6, NFR-REL-1, SE-6, TQ-2, and TQ-6. [[YouTube quota planning]] requires configurable preflight and a counting fake that proves zero calls on refusal. [[YouTube video metadata retrieval]] supports bounded, minimal provider requests. [[YouTube search and candidate discovery]] supports quota-sensitive candidate discovery behind a provider boundary. [[MCP architecture and trust boundaries]] supports separating transport from provider and domain logic.
