# WANTAN AI · H200 operations

The production candidate uses `api/main.py`. The earlier `app/` server remains legacy. Keep a single API worker when using local Chroma persistence.

## Current staging arrangement

The candidate checkout is `/home/akramtaha/wantan-production-candidate`; the original `/home/akramtaha/warisan_project` checkout and its local edits are preserved. Existing authenticated vLLM on loopback port 8091 serves the adapters. Candidate configuration is private at `~/.warisan/candidate.env`, referencing existing credentials outside Git.

The candidate API binds to `127.0.0.1:8501`. The user-space watchdog is scoped to **the API only**. It cannot survive the termination of an OnDemand allocation or a host reboot.

Inspect API status without adopting or stopping other services:

```bash
curl -fsS http://127.0.0.1:8501/api/health
cat ~/.warisan/run/api.pid
readlink -f /proc/$(cat ~/.warisan/run/api.pid)/cwd
```

After verifying the candidate PID and cwd, manage only that service:

```bash
export WARISAN_ROOT="$HOME/wantan-production-candidate"
export WARISAN_ENV="$HOME/.warisan/candidate.env"
export WARISAN_SERVICES=api
bash "$WARISAN_ROOT/deploy/warisan_ctl.sh" restart api
bash "$WARISAN_ROOT/deploy/warisan_ctl.sh" watchdog-bg
```

A manual `stop api` leaves a marker respected by the watchdog. Do not use `stop all` on this shared server. Existing named tunnels may support access to other tools.

## Updating the candidate

Inspect the fetched branch before activating it. `deploy/activate_candidate.sh` loads the original private environment, writes a private candidate overlay, verifies the known API's cwd, pauses watchdog recovery during the switch, stops only that API and checks readiness. It shares the existing model server and data directory; do not run a second Chroma client against that directory concurrently.

Leave `WANTAN_RESTORE_ARCHIVE` unset during normal updates. The archive restoration switch is a recovery procedure, not a deployment step. Retention is disabled with `RETENTION_DAYS=0`; regression tests ensure zero cannot prune documents. Crawling and automatic web indexing remain disabled pending integration acceptance.

See [candidate operations and rollback](../docs/production-repair/OPERATIONS.md) before switching. For a new server, install `deploy/requirements-api.txt` into a dedicated environment, provision model weights and a separately tested CUDA/vLLM environment, and create private secrets from `deploy/env.example`. Do not overwrite an existing secret file with an example.

## Container alternative and release limits

Root `docker-compose.yml` requires an explicitly selected, tested `VLLM_IMAGE` digest, local models/data and private secrets. It has configuration regression coverage but has not been built or GPU-tested here.

Public launch still requires a stable route, persistent UKM allocation, credential rotation, independent language evaluation, capacity/outage tests and an off-host restore exercise. A successful health check alone does not prove launch readiness.
