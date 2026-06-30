# Testing Guide

This guide explains how to set up the local test environment, what each test
file covers, and how to run the suite.

---

## Table of Contents

1. [Purpose of the Test Suite](#purpose-of-the-test-suite)
2. [What Is Tested](#what-is-tested)
3. [Prerequisites](#prerequisites)
4. [Setup](#setup)
5. [Running the Tests](#running-the-tests)
6. [Local End-to-End Smoke Test](#local-end-to-end-smoke-test)
7. [Test File Reference](#test-file-reference)

---

## Purpose of the Test Suite

The tests validate the core logic of the cron job **without requiring a live
Hadoop cluster or a real REST API**. All external dependencies (HDFS, HTTP
calls) are replaced with mocks so the suite runs fully offline on any machine.

Goals:
- Catch regressions when changing batch logic, retry behaviour, or config loading
- Verify that missing required env vars fail fast with a clear error
- Confirm the Kerberos/insecure authentication switch works correctly
- Provide a safe way to test the local filesystem bypass (`LOCAL_PARQUET_PATH`)
  before deploying to the edge node

---

## What Is Tested

| File | What it covers |
|---|---|
| `conftest.py` | Shared fixtures: a 2500-row sample DataFrame and a pre-configured mock `Config` |
| `test_config.py` | Missing required env vars (`HDFS_HOST`, `API_TOKEN`, etc.) raise `KeyError`; optional vars fall back to defaults; Kerberos flag and `LOCAL_PARQUET_PATH` are read correctly |
| `test_hdfs_reader.py` | Local filesystem bypass (single file and directory); HDFS single-file read; HDFS part-file directory concatenation; empty directory raises `FileNotFoundError`; missing `HDFS_USER` raises `ValueError` |
| `test_api_client.py` | Correct batch count for a given `BATCH_SIZE`; Bearer token present in every request; JSON payload row count matches source data; retry succeeds on third attempt; all retries exhausted returns failure count; HTTP 500 counts as failure; partial batch failures are isolated |

---

## Prerequisites

- Python 3.8+
- The virtual environment created by `scripts/install.sh` **or** created manually (see below)

---

## Setup

### Option A — Use the install script (recommended)

```bash
bash scripts/install.sh
```

This creates `.venv/`, installs all dependencies (including `pytest` and
`pytest-mock`), and creates the log directory.

### Option B — Manual setup

```bash
# From the project root
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

No `.env` file is needed to run the tests — all environment variables are
injected per-test via `monkeypatch` or `MagicMock`.

---

## Running the Tests

```bash
# Activate the virtual environment (if not already active)
source .venv/bin/activate

# Run all tests with verbose output
pytest tests/ -v

# Run a specific test file
pytest tests/test_api_client.py -v

# Run a single test by name
pytest tests/test_hdfs_reader.py::test_local_bypass_single_file -v

# Stop on the first failure
pytest tests/ -x
```

Expected output when everything passes:

```
============================= test session starts ==============================
collected 18 items

tests/test_api_client.py::test_correct_batch_count PASSED
tests/test_api_client.py::test_bearer_token_in_every_request PASSED
tests/test_api_client.py::test_payload_is_valid_json PASSED
tests/test_api_client.py::test_retry_succeeds_on_third_attempt PASSED
tests/test_api_client.py::test_all_retries_exhausted_counts_failure PASSED
tests/test_api_client.py::test_http_error_counts_as_failure PASSED
tests/test_api_client.py::test_partial_failure_counted PASSED
tests/test_config.py::test_missing_hdfs_host PASSED
tests/test_config.py::test_missing_api_token PASSED
tests/test_config.py::test_defaults PASSED
tests/test_config.py::test_kerberos_flag PASSED
tests/test_config.py::test_local_parquet_path PASSED
tests/test_hdfs_reader.py::test_local_bypass_single_file PASSED
tests/test_hdfs_reader.py::test_local_bypass_directory PASSED
tests/test_hdfs_reader.py::test_read_single_file_from_hdfs PASSED
tests/test_hdfs_reader.py::test_read_directory_from_hdfs PASSED
tests/test_hdfs_reader.py::test_empty_directory_raises PASSED
tests/test_hdfs_reader.py::test_insecure_client_requires_hdfs_user PASSED

============================== 18 passed in 2.10s ==============================
```

---

## Local End-to-End Smoke Test

To run the full pipeline locally (no HDFS, no live API), use the
`LOCAL_PARQUET_PATH` bypass and a local mock server:

### Step 1 — Generate a sample Parquet file

```python
# run once from the project root with the venv active
import pandas as pd, pyarrow as pa, pyarrow.parquet as pq

df = pd.DataFrame({"id": range(100), "value": [i * 1.5 for i in range(100)]})
pq.write_table(pa.Table.from_pandas(df), "/tmp/sample.parquet")
```

### Step 2 — Start a local mock API server

```bash
# Accepts any POST and returns 200 — requires Python 3 only
python3 -m http.server 8080
```

Or use `httpbin` if Docker is available:
```bash
docker run -p 8080:80 kennethreitz/httpbin
# Endpoint: http://localhost:8080/post
```

### Step 3 — Create a local `.env`

```bash
cp .env.example .env
```

Edit `.env`:
```bash
HDFS_HOST=localhost          # not used — bypassed
HDFS_PARQUET_PATH=/ignored   # not used — bypassed
HDFS_USE_KERBEROS=false
HDFS_USER=local

API_ENDPOINT=http://localhost:8080/post
API_TOKEN=test-token

BATCH_SIZE=25
LOG_LEVEL=DEBUG
LOG_FILE=/tmp/cron-job-python-test.log

LOCAL_PARQUET_PATH=/tmp/sample.parquet
```

### Step 4 — Run the job

```bash
source .venv/bin/activate
python -m src.main
```

---

## Test File Reference

```
tests/
├── __init__.py             # makes tests/ a package
├── conftest.py             # shared fixtures (sample_df, mock_config, make_parquet_bytes)
├── test_config.py          # Config env var validation and defaults
├── test_hdfs_reader.py     # HDFS read logic and local bypass
└── test_api_client.py      # Batching, auth headers, retry, and failure counting
```
