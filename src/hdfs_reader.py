import io
import logging
from typing import Union

import pandas as pd
import pyarrow.parquet as pq
from hdfs import InsecureClient

from .config import Config

logger = logging.getLogger(__name__)

_HdfsClient = Union[InsecureClient, object]  # KerberosClient shares the same interface


def _build_client(cfg: Config) -> _HdfsClient:
    url = f"http://{cfg.HDFS_HOST}:{cfg.HDFS_PORT}"
    if cfg.HDFS_USE_KERBEROS:
        from hdfs.ext.kerberos import KerberosClient  # requires requests-kerberos
        logger.info("Connecting to HDFS using Kerberos authentication")
        return KerberosClient(url)
    logger.info("Connecting to HDFS using insecure (username) authentication")
    if not cfg.HDFS_USER:
        raise ValueError("HDFS_USER must be set when HDFS_USE_KERBEROS is false")
    return InsecureClient(url, user=cfg.HDFS_USER)


def _read_single_file(client: _HdfsClient, path: str) -> pd.DataFrame:
    with client.read(path) as reader:
        data = reader.read()
    table = pq.read_table(io.BytesIO(data))
    return table.to_pandas()


def read_parquet(cfg: Config) -> pd.DataFrame:
    # Local development bypass — reads from local filesystem, skips HDFS entirely
    if cfg.LOCAL_PARQUET_PATH:
        logger.info(
            "LOCAL_PARQUET_PATH set — reading from local filesystem: %s",
            cfg.LOCAL_PARQUET_PATH,
        )
        table = pq.read_table(cfg.LOCAL_PARQUET_PATH)
        return table.to_pandas()

    client = _build_client(cfg)
    path = cfg.HDFS_PARQUET_PATH

    status = client.status(path)

    if status["type"] == "FILE":
        logger.info("Reading single Parquet file: %s", path)
        return _read_single_file(client, path)

    # Directory — read all .parquet part-files and concatenate
    logger.info("Reading Parquet directory: %s", path)
    files = [
        f"{path}/{entry['pathSuffix']}"
        for entry in client.list(path, status=True)
        if entry["type"] == "FILE" and entry["pathSuffix"].endswith(".parquet")
    ]

    if not files:
        raise FileNotFoundError(f"No .parquet files found in HDFS path: {path}")

    logger.info("Found %d part-file(s)", len(files))
    frames = [_read_single_file(client, f) for f in files]
    return pd.concat(frames, ignore_index=True)
