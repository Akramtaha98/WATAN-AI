# Gates: H200 services and truthful Telegram recovery

Scope: Restore the stopped model/API, supervise the existing named tunnel without touching unrelated connectors, and replace misleading Telegram status with measured state.

- [ ] R1: Existing credentials, scripts, schedules and service identity are inspected without publishing secrets; private rollback copies are retained.
  EVIDENCE: pending
- [ ] R2: The named tunnel is checked by its own readiness endpoint and identity; updater/recovery cannot mistake another connector for it.
  EVIDENCE: pending
- [ ] R3: Model and API become ready using existing private configuration and preserved data.
  EVIDENCE: pending
- [ ] R4: Telegram reports separate measured tunnel/API/model results; an unavailable check cannot produce healthy status, and the existing destination receives a verified test.
  EVIDENCE: pending
- [ ] R5: Safe negative controls and restart checks verify the implementation; existing public/private access still works.
  EVIDENCE: pending
- [ ] R6: Operating and rollback instructions state limits, especially that a monitor on the host cannot report its own complete outage.
  EVIDENCE: pending
