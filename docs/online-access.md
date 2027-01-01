# Online allowances and administration

Agent and Researcher share online admission. The default pool is **three new conversations per calendar day**, using `Asia/Shanghai` as the day boundary. A draft, an upload or a mode switch does not consume a conversation. The first accepted submission does. Agent follow-ups and retries reuse the same admission. A new Researcher report is a new conversation; its stable request ID deduplicates retries across `/jobs`, `/generate` and `/generate/stream`. Deleting a conversation does not refund it. Admission survives server restarts and uses a SQLite write transaction, so simultaneous requests cannot exceed the allowance.

The free daily allowance belongs to a browser visitor, identified by a persistent cookie. Visitors on the same network have separate daily balances. Changing networks does not reset a visitor’s balance. A separate per-IP limit controls bursts of new conversations. If it is reached, the server returns a retry interval without using a daily credit.

## Model predictions

Each browser visitor also has **20 model predictions per day** by default. Model Plaza, Agent and Researcher draw from the same prediction balance. For example, a follow-up in Agent that runs two separately metered predictions uses two prediction credits and no new conversation credit.

The [admission code](../backend/compute/admission.py) reserves prediction credits for a queued request before submission. A child tool covered by the parent prediction's reservation costs no extra credit. An idempotent retry reuses the original job. A failed enqueue releases its reservation. Some operations, such as computing descriptors, do not reserve a prediction. The number of metered requests determines the cost. A file can contain several sequences.

## File uploads

The [online upload limit](../backend/web_v2/upload_limits.py) is 10 MiB per file. In both deployments, [Researcher](../backend/web_v2/report_api.py) accepts up to 12 [supporting files](../backend/web_v2/research_materials.py) per report, in addition to the target protein. The report uses extracted text. Check the extraction details when a long document or workbook may have been truncated.

## Extra allowance

Administrators can issue an email-bound key for additional daily conversations or predictions. Each extra allowance is shared across devices. With the default base allowance and seven extra conversation slots, at most ten conversations can be started with that key in one day. The free portion still depends on the visitor’s unused base allowance. Rotation, revocation and allowance changes retain usage records. Unused slots expire at the daily reset. Keep the key private.

Open **Settings → Extra allowance (Feedback)** to check both balances. Choose **Use a key**, enter the email and quota key, then select **Save key**. **Remove saved key** disconnects this browser. Expired or revoked keys cannot start new work. Access to earlier conversations still depends on session ownership.

To request extra credits, choose **Request allowance**. Enter your contact details, extra conversations and predictions per day, and feedback. **Request by email** opens a draft in your email application. Review and send it there.

## Administrator setup

Run the bootstrap command once for the intended deployment. Compare the path shown by `--check` with the default in the example first. Substitute the effective path if you use a custom runtime directory.

The direct routes `/admin`, `/en/admin`, `/zh/admin` are deliberately absent from normal navigation. The API requires an authenticated administrator regardless of how the URL was discovered.

```bash
# From the repository root, for the default online service
.venv/bin/python scripts/serve.py --mode online --check
read -r -p "Administrator email: " admin_email
VENUS_ACCESS_DB="$PWD/runtime/online/state/access.sqlite3" \
  .venv/bin/python -m scripts.admin_access bootstrap --email "$admin_email"
```

Use your own administrator email and the path printed for `VENUS_ACCESS_DB`. The bootstrap command prompts for a password and leaves an existing administrator unchanged. No default password is embedded in code. Passwords use salted scrypt; random quota keys and opaque administrator session tokens are stored as hashes. Administrator cookies are HttpOnly, SameSite=Strict, and Secure under HTTPS; sessions expire after eight hours. Password changes and account disable/delete revoke existing sessions. Login attempts are throttled by IP and account. Mutating management endpoints require same-origin requests plus a non-simple application header. Administrators can create/edit/disable/delete other administrators; deleting or disabling the signed-in administrator or the last active administrator is rejected. Key deletion is revocation: a disabled record is retained to preserve usage and operational history. Reissuing a key invalidates the previous key immediately.

The [service launcher](../scripts/serve.py) sets a separate database for each mode under `runtime/<mode>/state/access.sqlite3` by default. The standalone administration command falls back to `~/.local/share/venusfactory/access/<checkout-hash>/access.sqlite3` when `VENUS_ACCESS_DB` is unset. Check the effective path with the same launch arguments and `--check`. Use that database for both the administrator command and the intended service. Keep the database and its backups outside version control. API workers for one service need the same database on local storage.

## Reverse proxy and configuration

Run Uvicorn with `--no-proxy-headers` and configure `VENUS_TRUSTED_PROXIES` with only the immediate trusted proxy addresses/CIDRs. The application walks the forwarded chain from the trusted peer and chooses the first untrusted address. Never trust arbitrary client `X-Forwarded-For`, and do not set an all-address trust list. Configure the reverse proxy to set/append XFF, serve HTTPS, and block direct public access to the backend port. For TLS termination, the immediate trusted proxy must set `X-Forwarded-Proto: https`; the application accepts it only from `VENUS_TRUSTED_PROXIES`, keeping authentication cookies Secure. Local HTTP development is supported.

Relevant environment settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `WEBUI_V2_MODE` | existing deployment setting | `online` enforces admission and disables Scientist execution |
| `WEBUI_V2_ONLINE_DAILY_CHAT_LIMIT` | `3` | Daily new conversations per browser visitor across Agent and Researcher |
| `WEBUI_V2_ONLINE_DAILY_PREDICTION_LIMIT` | `20` | Daily model predictions per browser visitor across Model Plaza, Agent and Researcher |
| `VENUS_ONLINE_IP_STARTS_PER_MINUTE` | `30` | New conversations per IP address in a rolling minute |
| `VENUS_ONLINE_IP_COMPUTE_STARTS_PER_MINUTE` | `30` | Metered requests per IP address in a rolling minute |
| `VENUS_QUOTA_TIMEZONE` | `Asia/Shanghai` | Calendar day boundary |
| `VENUS_ACCESS_DB` | Mode-specific path under the service launcher | Persistent credentials and ledger |
| `VENUS_TRUSTED_PROXIES` | empty | Proxies allowed to supply forwarded client addresses |

## Scientist runs locally

Start or resume Scientist studies in a local deployment. Online access to existing studies and artifacts remains subject to session ownership. Online users can start Agent conversations and Researcher reports.

## Verification

[Deployment tests](../tests/platform/test_deployment_services.py) compare the documented defaults with the backend. [Compute tests](../tests/jobs/test_compute_access.py) cover shared prediction balances, day rollover, concurrency, retries, reservation rollback and local execution.

`tests/web/test_online_access.py` exercises atomic concurrent admission, shared modes and aliases, retry idempotency, calendar reset, IP/browser identity, email key sharing, expiration/rotation/revocation, administrator authentication/CSRF/throttling and online admission enforcement. It does not call external models. Existing report, Scientist supervisor and Agent transport regressions must also pass before publishing a preview.
