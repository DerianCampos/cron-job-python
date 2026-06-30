# Cron Job Python — HDFS Parquet → REST API (Edge Node Deployment)

## Overview

A Python script deployed directly on a Hadoop **edge node** that **reads** (extracts)
Parquet files from HDFS in read-only mode, chunks the data into batches, and POSTs
them to a REST API. No data is written back to HDFS at any point.
The edge node's system `cron` daemon handles scheduling. No container runtime
or orchestration platform is required.

> **What is an Edge Node?**
> An edge node is a server at the boundary of the Hadoop cluster. It has
> Hadoop client libraries pre-installed, direct access to HDFS (and optionally
> Kerberos authentication), but does not run HDFS DataNodes or YARN NodeManagers.
> It is the standard place to run client-side scripts that interact with the cluster.

---

## Architecture

```mermaid
flowchart TD
    subgraph EdgeNode["Edge Node (Linux Server)"]
        CRON["🕐 System Cron\n(crontab)"]
        SHELL["scripts/run.sh\n(sources .env, activates venv)"]
        MAIN["src/main.py\n(entrypoint)"]
        READER["src/hdfs_reader.py\n(WebHDFS + pyarrow)"]
        CLIENT["src/api_client.py\n(batched POST + retry)"]
        CONFIG["src/config.py\n(env vars)"]
        LOGS["Log File\n(/var/log/cron-job-python/job.log)"]
    end

    subgraph HadoopCluster["Hadoop Cluster"]
        NN["NameNode"]
        DN1["DataNode"]
        DN2["DataNode"]
        PARQUET["Parquet Files\n(HDFS path)"]
        NN --- DN1
        NN --- DN2
        DN1 --- PARQUET
        DN2 --- PARQUET
    end

    subgraph External["External"]
        API["REST API / Webhook"]
    end

    CRON -->|"triggers on schedule"| SHELL
    SHELL -->|"runs"| MAIN
    CONFIG -->|"env vars"| MAIN
    MAIN -->|"read"| READER
    MAIN -->|"post batches"| CLIENT
    MAIN -->|"write"| LOGS
    READER -->|"WebHDFS REST\n(read-only)"| NN
    NN -->|"Parquet data"| READER
    CLIENT -->|"HTTP POST\n(JSON batches)"| API
```

---

## Project Structure

```
cron-job-python/
├── src/
│   ├── __init__.py
│   ├── main.py           # Entrypoint: orchestrates read → batch → POST
│   ├── hdfs_reader.py    # HDFS connection + Parquet reading
│   ├── api_client.py     # Batched POST logic with retry
│   └── config.py         # All config loaded from environment variables
├── scripts/
│   └── install.sh        # Venv setup + dependency installation on edge node
├── docs/
│   ├── plan.md           # Docker/Kubernetes version
│   └── plan_edgenode.md  # This file
├── requirements.txt
└── .env.example
```

> No `Dockerfile` or `k8s/` directory needed for this deployment model.

---

## Implementation Plan

### Phase 1 — Edge Node Setup

- [ ] SSH into the edge node and confirm Python 3.8+ is available
- [ ] Confirm Hadoop client is installed: `hdfs dfs -ls /` should work
- [ ] Clone the repository into a suitable directory (e.g. `/opt/cron-job-python`)
- [ ] Create a Python virtual environment:
  ```bash
  python3 -m venv /opt/cron-job-python/.venv
  source /opt/cron-job-python/.venv/bin/activate
  pip install -r requirements.txt
  ```
- [ ] Create `/opt/cron-job-python/.env` from `.env.example` and fill in values

### Phase 2 — Config Layer (`src/config.py`)

- [ ] Load all settings from environment variables (sourced from `.env` at runtime):
  - `HDFS_HOST` — Hostname or IP of the HDFS NameNode
  - `HDFS_PORT` — WebHDFS port (default: `50070`)
  - `HDFS_USER` — HDFS user for authentication
  - `HDFS_PARQUET_PATH` — Path to the Parquet file or directory on HDFS
  - `API_ENDPOINT` — Target REST API URL
  - `API_TOKEN` — Bearer token (optional)
  - `BATCH_SIZE` — Rows per POST request (default: `1000`)
  - `LOG_LEVEL` — Python logging level (default: `INFO`)
  - `LOG_FILE` — Path to log file (e.g. `/var/log/cron-job-python/job.log`)

### Phase 3 — HDFS Reader (`src/hdfs_reader.py`) — Read-Only

> **HDFS access is read-only.** The script only extracts data — it never writes,
> deletes, or modifies any files on HDFS.

Two options depending on what is available on the edge node:

| Option | Library | When to use |
|---|---|---|
| **A (recommended)** | `hdfs` (WebHDFS REST client) | Always works; no native libs needed |
| **B** | `pyarrow` with `libhdfs` | Edge node has Hadoop native libs (`JAVA_HOME` set) |

- [ ] Default to **Option A** (WebHDFS via `hdfs` library) — portable and simple
- [ ] Open the HDFS connection in **read-only** mode (no write permissions required)
- [ ] Read Parquet with `pyarrow.parquet.read_table()`
- [ ] Return a `pandas` DataFrame with data as-is (no transformation)
- [ ] Handle both single `.parquet` files and part-file directories

### Phase 4 — API Client (`src/api_client.py`)

- [ ] Chunk the DataFrame into slices of `BATCH_SIZE` rows
- [ ] Serialize each slice to JSON (`orient='records'`)
- [ ] POST each batch to `API_ENDPOINT` with optional Bearer auth header
- [ ] Implement retry logic: 3 attempts with exponential backoff on failure
- [ ] Log batch number, row count, and HTTP status per request

### Phase 5 — Entrypoint (`src/main.py`)

- [ ] Configure logging to both stdout and a rotating log file (`LOG_FILE`)
- [ ] Orchestrate the full pipeline:
  1. Load config from environment
  2. Connect to HDFS and read Parquet
  3. Iterate batches and POST
  4. Log summary: total rows sent, batch count, any failures
- [ ] Exit with code `0` on success, non-zero on failure (so cron can detect errors)

### Phase 6 — Cron Scheduling

- [ ] Create a wrapper shell script (`scripts/run.sh`) that:
  1. Sources the `.env` file
  2. Activates the virtual environment
  3. Runs `python -m src.main`
  4. Rotates/manages logs if needed

  ```bash
  #!/bin/bash
  set -euo pipefail
  source /opt/cron-job-python/.env
  source /opt/cron-job-python/.venv/bin/activate
  python -m src.main >> /var/log/cron-job-python/job.log 2>&1
  ```

- [ ] Add the crontab entry (e.g. hourly):
  ```cron
  0 * * * * /opt/cron-job-python/scripts/run.sh
  ```
- [ ] Use `crontab -e` as the service user (avoid running as root)
- [ ] Verify with `crontab -l`

### Phase 7 — Log Management

- [ ] Create the log directory and set permissions:
  ```bash
  sudo mkdir -p /var/log/cron-job-python
  sudo chown <service-user>: /var/log/cron-job-python
  ```
- [ ] Add a `logrotate` config at `/etc/logrotate.d/cron-job-python`:
  ```
  /var/log/cron-job-python/job.log {
      daily
      rotate 14
      compress
      missingok
      notifempty
  }
  ```

---

## Key Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Runtime environment | Python venv on edge node | No container runtime required; edge node already has Hadoop access |
| HDFS access method | WebHDFS via `hdfs` lib (Option A) — **read-only** | Works without `JAVA_HOME` or `libhdfs`; simpler setup; no write permissions needed |
| Scheduling | System `cron` (crontab) | Native to Linux; no orchestration platform needed |
| Data transformation | None | Data forwarded as-is from Parquet schema |
| Batching | Configurable via `BATCH_SIZE` env var | Avoids oversized payloads |
| Secrets management | `.env` file (chmod 600, owned by service user) | Simple for edge node; upgrade to Vault/PAM if required |
| Log rotation | `logrotate` | Standard Linux log management |

---

## Edge Node vs. Docker/Kubernetes — Comparison

| Concern | Edge Node | Docker + Kubernetes |
|---|---|---|
| Setup complexity | Low — Python + cron only | High — container build + K8s cluster |
| HDFS access | Native (already configured) | Requires WebHDFS exposure or network routing |
| Kerberos support | Easy — kinit/keytab on the host | Requires keytab mounted into pod |
| Observability | Log files + logrotate | Pod logs + K8s tooling |
| Portability | Tied to the edge node | Runs anywhere with K8s |
| Best for | Internal Hadoop clusters | Cloud-native / multi-cluster environments |

---

## Open Questions

1. **Kerberos required?** If the cluster enforces Kerberos, the service user
   will need a keytab and a `kinit` call at the start of `run.sh` before
   accessing HDFS.

2. **Single file or directory?** Does `HDFS_PARQUET_PATH` point to one
   `.parquet` file or a directory of Hadoop part-files? Both are supported by
   `pyarrow` but the reader implementation differs slightly.

3. **API authentication type** — Bearer token via env var is the current
   assumption. Adjust `api_client.py` if mTLS, API key header, or OAuth2 is
   needed.

4. **Service user** — Which Linux user should own and run the cron job?
   A dedicated service account (e.g. `svc-cronjob`) is recommended over a
   personal or root account.

5. **Failure alerting** — Should cron failures send an email? System cron
   sends output to the local `MAILTO` address by default. A dead man's switch
   (e.g. Healthchecks.io ping) can also be added to `run.sh`.

---

## Dependencies

| Package | Purpose |
|---|---|
| `pyarrow` | Read Parquet files |
| `pandas` | DataFrame manipulation |
| `hdfs` | WebHDFS client for Hadoop |
| `requests` | HTTP client for REST API calls |
| `python-dotenv` | Load `.env` file at runtime |
