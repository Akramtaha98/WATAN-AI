# Gates: H200 services and truthful Telegram recovery

Scope: Restore the stopped model/API, supervise the existing named tunnel without touching unrelated connectors, and replace misleading Telegram status with measured state.

- [x] R1: Existing credentials, scripts, schedules and service identity are inspected without publishing secrets; private rollback copies are retained.
  EVIDENCE: Private script/config/cron backup at /home/akramtaha/.warisan/backups/connection-monitor-20261016-165623; existing token and destination preserved. No secrets committed.
- [x] R2: The named tunnel is checked by its own readiness endpoint and identity; updater/recovery cannot mistake another connector for it.
  EVIDENCE: Native status matched PID 1363378 only, four ready connections; quick connector PID 1235996 excluded. Installer validates expected tunnel ID. Existing cron runs new ensure-tunnel action.
- [x] R3: Model and API become ready using existing private configuration and preserved data.
  EVIDENCE: Local/public health HTTP 200: warisan3, 24480 DBP and 563 general chunks. Website chat HTTP 200. New model/API supervisor PID 1367177.
- [x] R4: Telegram reports separate measured tunnel/API/model results; an unavailable check cannot produce healthy status, and the existing destination receives a verified test.
  EVIDENCE: Real Telegram send accepted measured UP states for four components; native wrong-ID and closed-port controls return UNKNOWN and DOWN. Scheduled measured delivery verified at 17:03 +08 in evidence/scheduled-monitor.png.
- [x] R5: Safe negative controls and restart checks verify the implementation; existing public/private access still works.
  CHECK: cd /Users/akramtaha/Work/Project/Warisan/tmp/wantan-production-repair && /private/tmp/wantan-prod-venv/bin/python -m pytest -q tests/test_connection_monitor.py tests/test_production_backend.py tests/test_deployment_config.py
  EXPECT: 31 passed
  EVIDENCE: 13 monitor tests plus 18 existing Python regressions passed; CI succeeded at 2242abe. Live initial service restart and negative controls verified. Rolling handoff uses fault-injection coverage, not a forced live SSH-disrupting restart.
- [x] R6: Operating and rollback instructions state limits, especially that a monitor on the host cannot report its own complete outage.
  EVIDENCE: REPORT.md documents rollback, launch-option usage, external-host monitoring requirement and no host/allocation survival guarantee.
