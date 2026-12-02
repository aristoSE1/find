# Google Cloud and Desktop OAuth setup

Public discovery needs YouTube Data API v3 and a restricted API key. Personalized reads and playlist writes also need a Desktop app OAuth client and explicit account consent. Keep all client configuration and keys outside Git.

## Google project

Use a project and Google account you are authorized to administer. Enable **YouTube Data API v3** in the API library. Configure the OAuth app branding and audience. For personal accounts, use the appropriate external testing audience and add the authorized test accounts to the app's test-user list. Follow Google's current consent and scope requirements; this repository does not grant access to an account.

Create an OAuth client of type **Desktop app** and save its downloaded JSON in a private local directory, such as `C:\private\desktop-client.json`. Do not paste its contents into a chat, log, test or screenshot. A Desktop client is separate from the API key. Create a YouTube channel for an account that will create playlists; a Google login alone is insufficient.

Create a separate API key for public reads and restrict its API access to YouTube Data API v3. Application restrictions must match the local Python server's actual origin; browser-referrer restrictions do not describe a desktop server. Monitor actual Cloud project usage and rotate keys when their use ends. Never commit the key or embed it in URLs.

## Local authorization

Install the locked environment as shown in the README. Stop any running MCP server/auth command before authorization because one native-account lock protects the active credential record.

```powershell
uv run --locked --no-sync youtube-intelligence-auth authorize --client-file "C:\private\desktop-client.json" --capability read
uv run --locked --no-sync youtube-intelligence-auth status --client-file "C:\private\desktop-client.json"
```

Consent opens in Brave. Grant `--capability write` separately when creation is needed. The management grant covers reads; the read-only grant never covers writes. Native secure storage is required. The application has no plaintext fallback. Reauthorization, account switching or process restoration requires a fresh owner-bound proposal.

The CLI's `clear` action removes local authorization. Its `revoke` action requests Google revocation and clears local state only after success. Both take the same `--client-file` argument and require a stopped server. Failed remote revocation preserves the local record for recovery. These actions do not clear the application quota ledger.

## Provider and budget configuration

Supply `YOUTUBE_API_KEY` privately to the server process through the MCP host environment. Start live adapters with `--live-channels`; add `--oauth-client-file` for authorized tools. Agree workflow, daily and write budgets before the run. For example, local limits of 1000 read units, 1000 daily units and 500 write units bound a rehearsal; they are not Google's actual allocation or permanent method prices. Never clear quota history to regain allowance.

The [demonstration guide](demo.md) shows tool inputs and the [README](../README.md) shows a generic host configuration. Google endpoint availability, quotas and app-testing restrictions are external constraints. Record only safe outcomes and aggregate counts in shared evidence.

## Official references

- [YouTube Data API overview](https://developers.google.com/youtube/data/getting-started)
- [Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)
- [YouTube authentication](https://developers.google.com/youtube/data/guides/authentication)
- [API key practices](https://docs.cloud.google.com/docs/authentication/api-keys-best-practices)
- [Quota calculator](https://developers.google.com/youtube/data/determine_quota_cost)
