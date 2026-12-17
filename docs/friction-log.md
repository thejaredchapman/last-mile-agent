# Friction log

## 2026-12-16 — API token removal

- **Unclear:** a search for trial setup still surfaces API token instructions alongside the removal announcement.
- **Impact:** an integration designed around API tokens cannot authenticate on a new account.
- **Resolution:** use OAuth `client_credentials`. See ADR 0001.
