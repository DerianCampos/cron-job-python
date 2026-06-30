# Cron Job Python — HDFS Parquet → REST API

## Overview

A one-shot Python script that reads Parquet files from HDFS, chunks the data
into batches, and POSTs them to a REST API. Kubernetes CronJob owns the
schedule — the container runs, completes, and exits. No internal scheduler is
needed inside Python.

---

## Architecture

```
HDFS (Parquet files)
        │
        ▼
  hdfs_reader.py          ← WebHDFS via `hdfs` library + pyarrow
        │
        ▼ pandas DataFrame (as-is, no transformation)
  api_client.py           ← chunk into batches → POST to REST API
        │
        ▼
   REST API / Webhook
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
├── k8s/
│   └── cronjob.yaml      # Kubernetes CronJob manifest
├── docs/
│   └── plan.md           # This file
├── Dockerfile
├── requirements.txt
└── .env.example
```

---

## Implementation Plan

### Phase 1 — Project Scaffold

- [ ] Create directory structure: `src/`, `k8s/`, `docs/`
- [ ] Create `requirements.txt` with: `pyarrow`, `pandas`, `requests`, `hdfs`, `python-dotenv`
- [ ] Create `.env.example` documenting all required environment variables

### Phase 2 — Config Layer (`src/config.py`)

- [ ] Load all settings from environment variables:
  - `HDFS_HOST` — Hostname or IP of the HDFS NameNode
  - `HDFS_PORT` — WebHDFS port (default: `50070`)
  - `HDFS_USER` — HDFS user for authentication
  - `HDFS_PARQUET_PATH` — Path to the Parquet file or directory on HDFS
  - `API_ENDPOINT` — Target REST API URL
  - `API_TOKEN` — Bearer token (optional)
  - `BATCH_SIZE` — Rows per POST request (default: `1000`)
  - `LOG_LEVEL` — Python logging level (default: `INFO`)

### Phase 3 — HDFS Reader (`src/hdfs_reader.py`)

- [ ] Connect to HDFS using the **`hdfs`** Python library (WebHDFS — no native C binaries required)
- [ ] Read Parquet file(s) with `pyarrow.parquet.read_table()`
- [ ] Return a `pandas` DataFrame with data as-is (no transformation)
- [ ] Handle both single `.parquet` files and part-file directories

### Phase 4 — API Client (`src/api_client.py`)

- [ ] Chunk the DataFrame into slices of `BATCH_SIZE` rows
- [ ] Serialize each slice to JSON (`orient='records'`)
- [ ] POST each batch to `API_ENDPOINT` with optional Bearer auth header
- [ ] Implement retry logic: 3 attempts with exponential backoff on failure
- [ ] Log batch number, row count, and HTTP status per request

### Phase 5 — Entrypoint (`src/main.py`)

- [ ] Configure structured logging via the Python `logging` module
- [ ] Orchestrate the full pipeline:
  1. Load config
  2. Connect to HDFS and read Parquet
  3. Iterate batches and POST
  4. Log summary: total rows sent, batch count, any failures

### Phase 6 — Dockerfile

- [ ] Base image: `python:3.12-slim`
- [ ] Copy `requirements.txt` and install dependencies
- [ ] Copy `src/` into the image
- [ ] Set `ENTRYPOINT ["python", "-m", "src.main"]`

### Phase 7 — Kubernetes CronJob (`k8s/cronjob.yaml`)

- [ ] Define `schedule` (e.g. `"0 * * * *"` for hourly — adjust as needed)
- [ ] Set `concurrencyPolicy: Forbid` to prevent overlapping runs
- [ ] Set `restartPolicy: OnFailure`
- [ ] Inject credentials via `envFrom: secretRef` referencing a K8s Secret

---

## Key Decisions

| Decision | Choice | Rationale |
|---|---|---|
| HDFS access method | WebHDFS via `hdfs` lib | No native C libs → simpler Docker image |
| Scheduling | Kubernetes CronJob | Container is one-shot; no APScheduler needed |
| Data transformation | None | Data forwarded as-is from Parquet schema |
| Batching | Configurable via `BATCH_SIZE` env var | Avoids oversized payloads |
| Kerberos auth | Deferred | Add `requests-kerberos` only if cluster requires it |

---

## Open Questions

1. **Kerberos required?** If the Hadoop cluster enforces Kerberos, a keytab file
   must be mounted into the Pod and `requests-kerberos` added to dependencies.

2. **Single file or directory?** Does `HDFS_PARQUET_PATH` point to one
   `.parquet` file or a directory of Hadoop part-files? Both are supported by
   `pyarrow` but the reader implementation differs slightly.

3. **API authentication type** — Bearer token via env var is the current
   assumption. If mTLS, API key header, or OAuth2 is needed, `api_client.py`
   will need adjustment.

---

## Dependencies

| Package | Purpose |
|---|---|
| `pyarrow` | Read Parquet files |
| `pandas` | DataFrame manipulation |
| `hdfs` | WebHDFS client for Hadoop |
| `requests` | HTTP client for REST API calls |
| `python-dotenv` | Load `.env` file locally during development |
