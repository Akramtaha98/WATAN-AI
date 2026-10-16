# H200 and Telegram recovery · 16 October 2026

The existing named Cloudflare connector, model, API and public bot route are ready. Telegram's existing destination now receives separate measured states instead of the previous generic healthy message. This is an operational recovery, not completion of the wider production release checklist.

## What failed

- The permanent connector logged an automatic-update shutdown at 15:28 +08.
- The old revival script used `pgrep ... cloudflared`, so a different temporary connector prevented recovery of `warisan-jupyter`.
- The old Telegram script scanned readiness endpoints owned by any cloudflared process. A healthy temporary tunnel could therefore mask a failed named connector. Its hardcoded “H200 is online” assertion did not test external access.
- API/model manual-stop markers were present, dated 08:38 in the server's log clock, matching graceful shutdown. The watchdog respected those markers. The available logs do not identify who requested the stop.

## Changes now active

- `deploy/connection_monitor.py` validates the token's tunnel ID, matches same-user connector processes using the exact token-file path, maps their own listening endpoints and requires a positive readiness connection count. It cannot use another tunnel's healthy endpoint.
- Telegram separately reports named tunnel, API readiness, required model adapter and public bot health as UP, DOWN or UNKNOWN. It explicitly says that WARP access from the user's Mac is not tested by a server-side monitor.
- The existing five-minute Telegram cron and two-minute revival cron retain their destination and schedule. Only their script bodies were replaced with thin wrappers. Credentials stay in existing private files/environment; the destination config is private outside Git.
- Revival starts replacements with `--no-autoupdate` and HTTP/2. It only retires matching old connectors after the replacement is ready, preserves old processes on startup failure, bounds restarts and prevents overlapping checks. Failure to deliver Telegram does not block recovery.
- Existing model and API were restarted from their private environments, using the preserved original model-adapter paths and the candidate API checkout. The candidate private overlay now supervises `vllm api` and sets `VLLM_MODEL_ROOT` to the original checkout.
- The manager no longer lets spawned service children retain its watchdog lock, permitting supervisor replacement independently of the services. New supervisor PID observed: 1367177.

## Verification

- 13 monitor regression cases passed; together with backend/deployment regressions: 31 Python tests passed. Existing gateway/interface checks also passed in GitHub CI at 2242abe. Storage recovery CI remains green.
- Native monitor matched only named connector PID 1363378, excluding temporary connector PID 1235996. It measured four active Cloudflare connections and all four monitored components UP.
- Native negative controls: wrong tunnel ID returned UNKNOWN despite other healthy connectors; a closed loopback API port returned DOWN. No fake test alerts were sent.
- Real Telegram sendMessage returned success for the new measured report. The existing cron delivered a new measured report after the 16:55 legacy entry; this was verified at 17:03 +08 in the delivery log. See evidence/scheduled-monitor.png.
- Local and public API health returned HTTP 200, `warisan3`, 24,480 DBP records and 563 general chunks. A protected website chat request returned HTTP 200 with grounded DBP archive excerpts.
- Rolling replacement safety is covered by fault-injection tests. A live rolling restart was deliberately not forced through the same tunnel carrying the repair SSH connection; active TCP sessions may need to reconnect during connector updates.

## Operations

Runtime source: `/home/akramtaha/wantan-production-candidate/deploy/connection_monitor.py`.
Private config: `/home/akramtaha/.warisan/connection-monitor/config.json`.
Existing entry points: `/home/akramtaha/trash/telegram_report.sh` and `/home/akramtaha/trash/auto_revive.sh`.

The monitor follows the currently configured temporary public bot URL. If that URL changes, update its `public_health_url`; a stale URL should correctly report DOWN, not be ignored.

A controlled connector update should use a tested replacement binary, retain the existing token, confirm readiness before retiring the old replica, and be operated from a connection that does not depend on the connector being replaced. `--no-autoupdate` is a launch option, not a command by itself. It disables automatic updates only for processes launched with it; it does not prevent crashes or allocation termination.

Inspect the measured report without sending:

```bash
( set -a; source /home/akramtaha/.warisan.env; set +a
  /usr/bin/python3 /home/akramtaha/wantan-production-candidate/deploy/connection_monitor.py status \
    --config /home/akramtaha/.warisan/connection-monitor/config.json )
```

## Rollback and limits

Private rollback copies of the old reporter, revival script, cron text and candidate environment are at `/home/akramtaha/.warisan/backups/connection-monitor-20261016-165623`. Restore the two shell wrappers from that directory only if necessary; restoring the older monitor reintroduces its known inaccurate checks. Cron was not changed, so a cron replacement is not normally needed. Credentials and model/data files were not rotated or deleted.

A monitor running on H200 cannot send an alert if H200, its allocation or its entire outbound network is unavailable. Complete host-outage detection requires an independent external monitor. Persistent service/allocation policy still needs UKM approval; this repair does not guarantee host-reboot or allocation survival. Jupyter's public route and other apps are outside this bot recovery verification.

Acceptance ledger: 6 met, 0 pending, 0 abandoned for this service/monitor recovery scope. The wider public-production release checklist remains separate and incomplete.
