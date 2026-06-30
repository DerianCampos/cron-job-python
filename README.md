# cron-job-python

A Python cron job deployed on a Hadoop **edge node** that extracts data from
Parquet files stored in HDFS and forwards it — in configurable batches — to a
REST API / webhook. The job is **read-only**: it never writes, modifies, or
deletes anything on HDFS.

---

## Table of Contents

1. [What It Does](#what-it-does)
2. [Architecture](#architecture)
3. [Project Structure](#project-structure)
4. [Prerequisites](#prerequisites)
5. [Installation](#installation)
6. [Configuration](#configuration)
7. [Running the Job](#running-the-job)
8. [Scheduling with Cron](#scheduling-with-cron)
9. [Logs](#logs)
10. [Dependencies](#dependencies)
11. [Documentation](#documentation)

---

## What It Does

```
HDFS Parquet files  →  Edge Node Python script  →  REST API (batched POST)
     (read-only)              (cron)
```

On each run the job:

1. Connects to HDFS via **WebHDFS** (read-only)
2. Reads a Parquet file **or** an entire directory of part-files into a pandas DataFrame
3. Sends the data to a REST API in JSON batches (size configurable)
4. Retries failed batches up to 3 times with exponential backoff
5. Logs a summary to stdout and a rotating log file
6. Exits with code `0` on success or `1` if any batch failed (so cron can detect errors)

---

## Architecture

```mermaid
flowchart TD
    subgraph EdgeNode["Edge Node (Linux Server)"]
        CRON["System Cron (crontab)"]
        SHELL["scripts/run.sh"]
        MAIN["src/main.py"]
        READER["src/hdfs_reader.py"]
        CLIENT["src/api_client.py"]
        CONFIG["src/config.py"]
        LOGS["Log File"]
    end

    subgraph HadoopCluster["Hadoop Cluster"]
        NN["NameNode"]
        DN["DataNodes + Parquet Files"]
        NN --- DN
    end

    subgraph External["External"]
        API["REST API / Webhook"]
    end

    CRON -->|triggers| SHELL
    SHELL -->|runs| MAIN
    CONFIG -->|env vars| MAIN
    MAIN -->|read| READER
    MAIN -->|post batches| CLIENT
    MAIN -->|write| LOGS
    READER -->|"WebHDFS REST (read-only)"| NN
    NN -->|Parquet data| READER
    CLIENT -->|"HTTP POST (JSON batches)"| API
```

---

## Project Structure

```
cron-job-python/
├── src/
│   ├── __init__.py
│   ├── config.py           # Loads all settings from environment variables
│   ├── hdfs_reader.py      # Read-only HDFS access via WebHDFS + pyarrow
│   ├── api_client.py       # Batched POST with retry logic
│   └── main.py             # Entrypoint — orchestrates the full pipeline
├── scripts/
│   ├── install.sh          # One-time setup: venv + deps + log directory
│   └── run.sh              # Cron wrapper: sources .env, activates venv, runs job
├── docs/
│   ├── plan.md             # Original plan (Docker/K8s variant)
│   └── plan_edgenode.md    # Edge node deployment plan (this deployment)
├── requirements.txt
├── .env.example            # Template — copy to .env and fill in values
└── README.md               # This file
```

---

## Prerequisites

Ensure the following are available on the edge node before installing:

| Requirement | Check command | Minimum version |
|---|---|---|
| Python 3 | `python3 --version` | 3.8+ |
| pip | `pip3 --version` | — |
| HDFS client | `hdfs dfs -ls /` | Any |
| Network access to NameNode WebHDFS port | `curl http://<namenode>:50070` | — |
| Network access to the REST API endpoint | `curl <API_ENDPOINT>` | — |

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/deriancampos/cron-job-python.git
cd cron-job-python
```

### 2. Run the install script (recommended)

The install script creates the virtual environment, installs dependencies, and
creates the log directory in one step:

```bash
bash scripts/install.sh
```

### 3. Manual setup (alternative)

If you prefer to run each step yourself:

```bash
# Create the virtual environment
python3 -m venv .venv

# Activate it
source .venv/bin/activate

# Upgrade pip and install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create the log directory
sudo mkdir -p /var/log/cron-job-python
sudo chown "$(whoami)": /var/log/cron-job-python
```

---

## Configuration

All configuration is done through environment variables. Copy the example file
and fill in your values:

```bash
cp .env.example .env
```

Then edit `.env`:

```bash
# ── HDFS (read-only) ─────────────────────────────────────────────────────────
HDFS_HOST=namenode.your-cluster.internal   # NameNode hostname or IP
HDFS_PORT=50070                            # WebHDFS port (default: 50070)
HDFS_USER=your_hdfs_user                   # HDFS username
HDFS_PARQUET_PATH=/data/your-table/        # File or directory path on HDFS

# ── REST API ──────────────────────────────────────────────────────────────────
API_ENDPOINT=https://your-api.example.com/ingest
API_TOKEN=                                 # Bearer token — leave blank if unused

# ── Job tuning ────────────────────────────────────────────────────────────────
BATCH_SIZE=1000                            # Rows per POST request
LOG_LEVEL=INFO                             # DEBUG | INFO | WARNING | ERROR
LOG_FILE=/var/log/cron-job-python/job.log  # Rotating log file path
```

> **Security**: set restrictive permissions on `.env` so only the service user
> can read it:
> ```bash
> chmod 600 .env
> ```

---

## Running the Job

### Manually (for testing)

```bash
# Activate the virtual environment
source .venv/bin/activate

# Run from the project root
python -m src.main
```

### Via the cron wrapper script

```bash
bash scripts/run.sh
```

The wrapper automatically sources `.env` and activates the virtual environment
before running the job — this is the same command cron will use.

---

## Scheduling with Cron

Add an entry to the crontab of the service user (avoid running as root):

```bash
crontab -e
```

Example — run every hour at minute 0:

```cron
0 * * * * /path/to/cron-job-python/scripts/run.sh >> /var/log/cron-job-python/job.log 2>&1
```

Other common schedules:

| Schedule | Cron expression |
|---|---|
| Every hour | `0 * * * *` |
| Every day at 2 AM | `0 2 * * *` |
| Every 30 minutes | `*/30 * * * *` |
| Every weekday at 8 AM | `0 8 * * 1-5` |

Verify the entry was saved:

```bash
crontab -l
```

### Log rotation

To prevent the log file from growing unbounded, add a logrotate config:

```bash
sudo tee /etc/logrotate.d/cron-job-python > /dev/null <<'EOF'
/var/log/cron-job-python/job.log {
    daily
    rotate 14
    compress
    missingok
    notifempty
}
EOF
```

---

## Logs

The job writes structured log lines to both **stdout** and the rotating log
file defined by `LOG_FILE`.

Example output:

```
2026-06-29 10:00:01 [INFO] src.main: Job started
2026-06-29 10:00:01 [INFO] src.main: HDFS path: /data/your-table/
2026-06-29 10:00:01 [INFO] src.main: API endpoint: https://your-api.example.com/ingest
2026-06-29 10:00:01 [INFO] src.main: Batch size: 1000
2026-06-29 10:00:02 [INFO] src.hdfs_reader: Reading Parquet directory: /data/your-table/
2026-06-29 10:00:02 [INFO] src.hdfs_reader: Found 4 part-file(s)
2026-06-29 10:00:04 [INFO] src.main: Extracted 12500 rows from HDFS
2026-06-29 10:00:04 [INFO] src.api_client: Posting batch 1 (1000 rows)...
2026-06-29 10:00:05 [INFO] src.api_client: Batch 1 posted successfully (HTTP 200)
...
2026-06-29 10:00:18 [INFO] src.main: Job completed successfully: 12500 rows sent in 13 batch(es)
```

A non-zero exit code is returned if any batch fails after all retries — this
causes cron to send an email alert (if `MAILTO` is configured in the crontab).

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| `pyarrow` | 16.1.0 | Read Parquet files from HDFS |
| `pandas` | 2.2.2 | DataFrame manipulation |
| `hdfs` | 2.7.3 | WebHDFS client for Hadoop |
| `requests` | 2.32.3 | HTTP client for REST API calls |
| `python-dotenv` | 1.0.1 | Load `.env` file at runtime |

---

## Documentation

Detailed design plans are in the [`docs/`](docs/) directory:

- [docs/plan_edgenode.md](docs/plan_edgenode.md) — Full edge node deployment plan with architecture diagram, implementation phases, key decisions, and open questions
- [docs/plan.md](docs/plan.md) — Alternative plan using Docker + Kubernetes (for reference)
