# 0001 — Zendesk account, authentication and tunnel

Status: **accepted** 2026-12-16. Verification date for all sources: 2026-12-16.

## Context

The live demo (M6) needs a Zendesk account, API access, and a public URL Zendesk can call. `CLAUDE.md` sets a $0 budget.

## Decision

1. **Account:** a standard Zendesk Suite trial, started only when M6 begins. Cost $0, 14 days, one extension can be requested.
2. **API authentication:** OAuth `client_credentials` with a confidential client. Not API tokens.
3. **Tunnel:** ngrok free plan, used only during M6. Cost $0.

Until M6, a local Zendesk stub stands in for the real API.

## Findings

Read on the page:

- Accounts created on or after 2026-07-28 cannot create or use API tokens. All accounts are blocked from creating new ones from 2026-10-27. [Announcement](https://support.zendesk.com/hc/en-us/articles/10851263566234-Announcing-the-removal-of-API-tokens-as-an-authentication-method-for-API-requests)
- A token is requested with `POST https://{subdomain}.zendesk.com/oauth/tokens`. `expires_in` is 300 to 172,800 seconds, default 1,800 for clients created from 2026-04-30. No refresh token is returned, so the worker requests a new one when needed. [Grant type tokens](https://developer.zendesk.com/api-reference/ticketing/oauth/grant_type_tokens/)
- Trial accounts are limited to 10 webhooks. [Webhooks API](https://developer.zendesk.com/api-reference/webhooks/webhooks-api/webhooks/)

From search summaries, not yet read on the page:

- Trial webhooks are limited to 60 invocations a minute.
- The trial is 14 days of Suite Professional with no card. [Free trial](https://www.zendesk.com/free-trial/)
- ngrok free gives one fixed dev domain, 1 GB transfer and 20,000 requests a month. [Limits](https://ngrok.com/docs/pricing-limits/free-plan-limits)

Assumption, unverified: triggers, webhooks and OAuth clients are all available during a trial. Check this first when the trial starts.

## Alternatives considered

- **Sponsored test account:** does not expire, but is aimed at Marketplace developer partners.
- **Zendesk for Startups:** longer access, but this project is not a startup.
- **Cloudflare quick tunnel:** needs no account, but the URL changes on every restart, so the webhook would need updating. It is the fallback. [Docs](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

## Consequences

- M6 has a fixed window, so it needs the local stub to be solid and a recorded walkthrough.
- The secrets become an OAuth client ID and secret, plus the webhook signing secret.
