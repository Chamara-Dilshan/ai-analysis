"""Container stand-in for the VM's cron: run the monitor at :07 every hour.
Never exits on a failed run - one bad hour must not stop the next. (Backups
and the public dashboard are cron jobs on the VM; with Docker, back up the
`data` volume from the host - see Docs/SETUP.md.)"""
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

MINUTE = 7

while True:
    now = datetime.now(timezone.utc)
    nxt = now.replace(minute=MINUTE, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(hours=1)
    time.sleep((nxt - now).total_seconds())
    code = subprocess.call([sys.executable, "standalone_monitor.py"])
    print(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} monitor exit {code}", flush=True)
