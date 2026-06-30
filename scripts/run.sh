#!/bin/bash
# run.sh — wrapper executed by cron on the edge node
# Usage: add to crontab as:  0 * * * * /opt/cron-job-python/scripts/run.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_DIR/.env"
VENV_DIR="$PROJECT_DIR/.venv"

if [[ -f "$ENV_FILE" ]]; then
    set -a
    source "$ENV_FILE"
    set +a
fi

# Kerberos: refresh ticket from keytab if enabled
if [[ "${HDFS_USE_KERBEROS:-false}" == "true" ]]; then
    if [[ -z "${HDFS_KEYTAB_PATH:-}" || -z "${HDFS_PRINCIPAL:-}" ]]; then
        echo "ERROR: HDFS_USE_KERBEROS is true but HDFS_KEYTAB_PATH or HDFS_PRINCIPAL is not set" >&2
        exit 1
    fi
    kinit -kt "$HDFS_KEYTAB_PATH" "$HDFS_PRINCIPAL"
fi

source "$VENV_DIR/bin/activate"

exec python -m src.main
