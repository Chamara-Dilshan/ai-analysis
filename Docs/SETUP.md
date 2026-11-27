# Setup guide

Run your own copy of the monitor and Telegram bot. There are two ways: **Docker**
(one command, any machine) or **a Linux VM** (what the original runs on).

> **Not financial advice.** The system sends alerts and places no orders. You
> decide every trade. Futures with leverage can lose more than you expect.

## Before you start

**1. Location matters.** Binance blocks US IP addresses (HTTP 451). Run the
system somewhere Binance futures data is reachable, for example a cloud VM in
Mumbai or Singapore. GitHub Actions can run the *tests* (Binance is mocked)
but not the monitor.

**2. Create a Telegram bot** (2 minutes):
1. In Telegram, message **@BotFather** → `/newbot` → pick a name. It gives you
   a **bot token** like `123456:ABC...`. Keep it secret.
2. Send any message to your new bot, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and find
   `"chat":{"id": ...}`. That number is your **chat id**.

The bot obeys only that chat id: messages and button taps from anyone else
are ignored.

**3. Secrets file.** Create `monitor.env` in the project folder (it is
gitignored, never commit it):

```
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_CHAT_ID=123456789
# Optional: an external heartbeat (e.g. healthchecks.io) pinged every run
HEALTHCHECK_URL=
```

**4. Settings.** Copy the example and edit it:

```bash
cp config.example.toml config.toml
```

It holds your capital, risk per trade (max 2%), leverage (max 5x), coins,
max open trades, drawdown lines and the heartbeat hour. Every value has a
safe default. The strategy's tested rules are deliberately *not* settings.

## Option A — Docker

```bash
docker compose up -d
```

That starts two containers sharing one data volume:
- **monitor** — the hourly check at :07, alerts, trade management, reports
- **bot** — the Telegram commands and buttons

Check it works: send `/status` to your bot. Logs: `docker compose logs -f`.

Update: `git pull && docker compose up -d --build`.

Back up the journals (paper and real trades) now and then:

```bash
docker run --rm -v trading-analysis_data:/data -v "$PWD":/backup alpine \
  tar czf /backup/monitor-backup.tgz -C /data .
```

## Option B — Linux VM (Ubuntu)

```bash
git clone https://github.com/Chamara-Dilshan/ai-analysis.git trading-analysis
cd trading-analysis
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
# monitor.env and config.toml as above (chmod 600 monitor.env)
./run-monitor.sh            # one check now; should print all coins
```

Schedule it with `crontab -e`:

```
7 * * * *  /home/ubuntu/trading-analysis/run-monitor.sh   >> /home/ubuntu/monitor-cron.log 2>&1
30 6 * * * /home/ubuntu/trading-analysis/backup.sh        >> /home/ubuntu/backup.log 2>&1
```

Run the bot as a sandboxed service:

```bash
sudo cp trading-bot.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now trading-bot
journalctl -u trading-bot -n 20     # should say "bot up"
```

Rotate the logs (`/etc/logrotate.d/trading-monitor`):

```
/home/ubuntu/trading-analysis/monitor_log.txt /home/ubuntu/monitor-cron.log {
    weekly
    rotate 8
    compress
    missingok
    notifempty
    copytruncate
}
```

Deploy updates with `./update.sh`: it tests the new commit in a throwaway
worktree and virtualenv first and changes nothing live if any test fails.
`./update.sh <commit>` rolls back.

**Harden the VM:** SSH keys only (`PasswordAuthentication no`), and if your
own IP is stable, allow port 22 only from it in your cloud firewall. Either
way, add **fail2ban** — a fresh public VM sees hundreds of SSH login attempts a
day (the original saw 451 in 24 hours):

```bash
sudo apt-get install -y fail2ban
sudo tee /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
backend = systemd
# Ubuntu 24.04 names the unit ssh.service. The stock filter watches
# sshd.service, which receives nothing there - it would never ban anyone.
journalmatch = _SYSTEMD_UNIT=ssh.service + _COMM=sshd
maxretry = 5
findtime = 10m
bantime = 1h
bantime.increment = true
bantime.maxtime = 1w
EOF
sudo systemctl restart fail2ban
sudo fail2ban-client status sshd     # "Total failed" should start climbing
```

## Using it

| | |
|---|---|
| Alert arrives | Tap **✅ I took it** or **❌ Skipped**. Different fill? `/fill BTC 59310` |
| Trade closes | Tap **📝 Log exit**, or `/closed BTC 57611` |
| Anytime | `/status`, `/positions`, `/chart BTC`, `/alert BTC 62000`, `/scorecard`, `/month`, `/dashboard` |
| Away | `/pause 48`, then `/resume` |

Send `/help` to the bot for the full list.

## Optional: public dashboard

`publish-dashboard.sh` pushes a public page of the paper record (never real
trades) to a separate GitHub Pages repo, using a deploy key that can write
only to that repo. See the comments at the top of the script.
