#!/usr/bin/env bash
# Daily wrapper for cron. Scores yesterday for the Docs/15 paper trial and
# records today's target positions. Writes no alerts and places no orders.
#
# Run it after 00:00 UTC, once the daily candle has closed:
#   10 0 * * *  /home/ubuntu/trading-analysis/run-trend-paper.sh >> /home/ubuntu/trend-paper.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
exec ./venv/bin/python trend_paper.py
