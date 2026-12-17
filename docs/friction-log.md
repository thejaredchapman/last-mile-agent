# Friction log

## 2026-12-16 — API token removal

- **Unclear:** a search for trial setup still surfaces API token instructions alongside the removal announcement.
- **Impact:** an integration designed around API tokens cannot authenticate on a new account.
- **Resolution:** use OAuth `client_credentials`. See ADR 0001.

## 2026-12-17 — Webhook signature timestamp and tag updates

- **Unclear:** the signature verification page does not state the timestamp header's format, and it
  was not clear whether a single-ticket update accepts `additional_tags`.
- **Impact:** a replay-window check has to guess the format, and tag changes risk overwriting others.
- **Resolution:** assume ISO 8601 (a wrong guess rejects every delivery, so it will show at once) and
  send the full tag list with `safe_update`. Both to be confirmed at M6.
