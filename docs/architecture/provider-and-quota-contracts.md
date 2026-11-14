# Provider and quota contracts

S2-03 establishes an offline, replaceable boundary for provider reads. The application passes a `ProviderRequest` containing the operation, access level, and already-validated parameters. A provider adapter returns `ProviderResponse` records in an application-owned representation, or raises a normalized `ProviderFailure`. Raw Google response payloads do not cross this boundary.

## Preflight ordering

`PreflightedReadExecutor` always performs the following sequence.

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

## Evidence and requirements

This design implements FR-6.1, FR-6.2, FR-6.6, NFR-REL-1, SE-6, TQ-2, and TQ-6. [[YouTube quota planning]] requires configurable preflight and a counting fake that proves zero calls on refusal. [[YouTube video metadata retrieval]] supports bounded, minimal provider requests. [[YouTube search and candidate discovery]] supports quota-sensitive candidate discovery behind a provider boundary. [[MCP architecture and trust boundaries]] supports separating transport from provider and domain logic.
