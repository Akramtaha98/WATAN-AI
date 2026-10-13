# Warisan API - production runbook (H200, no root)

`api/main.py` is the only backend. The older `app/api/*` stack is legacy and is not started.

## One-time setup
```bash
cd ~/warisan_project && git pull            # or copy deploy/ into the repo
mkdir -p deploy && cp warisan_ctl.sh env.example requirements-api.txt deploy/   # if not already there
cp deploy/env.example ~/.warisan.env && chmod 600 ~/.warisan.env && nano ~/.warisan.env
chmod +x deploy/warisan_ctl.sh
~/rag_env/bin/python -m pip freeze > deploy/requirements-api.lock.txt
```

## Daily use
```bash
deploy/warisan_ctl.sh start all        # vLLM -> API -> tunnel (+ crawler if CRAWLER_ENABLED=1)
deploy/warisan_ctl.sh status
deploy/warisan_ctl.sh logs api 100
deploy/warisan_ctl.sh watchdog-bg      # restarts crashed/unhealthy services every 30 s (5 restarts / 10 min max)
deploy/warisan_ctl.sh watchdog-stop
deploy/warisan_ctl.sh stop all         # a manual stop is respected by the watchdog
```
Services started by hand (notebook cells) are adopted automatically, not duplicated.
Logs: `~/.warisan/logs/*.log` (rotated at 50 MB). PID files: `~/.warisan/run/`.

## Limits (be honest about them)
- This server is an interactive OnDemand session. When the session or the machine restarts, **everything stops,
  including the watchdog**; there is no systemd/cron here. Run `watchdog-bg` after every restart.
- True automatic restart after a reboot needs a UKM admin to run the services as a persistent unit or a long-lived job.
