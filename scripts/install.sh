#!/bin/bash
# install.sh — run once on the edge node to set up the Python venv
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_DIR="$PROJECT_DIR/.venv"
LOG_DIR="/var/log/cron-job-python"

echo "Creating virtual environment at $VENV_DIR..."
python3 -m venv "$VENV_DIR"

echo "Installing dependencies..."
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements.txt"

echo "Creating log directory at $LOG_DIR..."
sudo mkdir -p "$LOG_DIR"
sudo chown "$(whoami)": "$LOG_DIR"

echo ""
echo "Setup complete."
echo "Next steps:"
echo "  1. Copy .env.example to .env and fill in your values:"
echo "       cp $PROJECT_DIR/.env.example $PROJECT_DIR/.env"
echo "  2. Add the cron entry (e.g. hourly):"
echo "       0 * * * * $PROJECT_DIR/scripts/run.sh >> $LOG_DIR/job.log 2>&1"
