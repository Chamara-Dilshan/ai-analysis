#!/usr/bin/env bash
# Daily wrapper for cron. Appends new open-interest and positioning rows to
# oi_data/. Fetches no strategy, places no orders, reads no reserved bed.
#
#   30 1 * * *  /home/ubuntu/trading-analysis/run-collector.sh >> /home/ubuntu/collector.log 2>&1
#
# It exits non-zero when every pair fails or the newest row goes stale, so a
# silent failure shows up in the log instead of looking like a quiet market.
set -euo pipefail
cd "$(dirname "$0")"
exec ./venv/bin/python collect.py
