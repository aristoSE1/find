---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://developers.google.com/identity/protocols/oauth2/native-app
requirements: [FR-3.1, FR-6.4, NFR-SEC-2]
---

# Google OAuth for installed applications

Google's installed-application flow authorises access without asking the user to expose account credentials to the application. It requires an enabled API, an OAuth client, browser consent, redirect handling, and token lifecycle management.

## Project implication

The local server should request only scopes needed for the current workflow, validate OAuth state, and place tokens behind a credential interface. Tokens and client secrets stay outside Git, logs, fixtures, and the brain. See [[Security and privacy]].

