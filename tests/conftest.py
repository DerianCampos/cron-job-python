import io

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from unittest.mock import MagicMock


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """2500-row DataFrame used across all tests."""
    return pd.DataFrame(
        {
            "id": range(1, 2501),
            "name": [f"row_{i}" for i in range(1, 2501)],
            "value": [i * 1.5 for i in range(1, 2501)],
        }
    )


@pytest.fixture
def mock_config() -> MagicMock:
    """Pre-configured mock Config object."""
    cfg = MagicMock()
    cfg.HDFS_HOST = "namenode.local"
    cfg.HDFS_PORT = 50070
    cfg.HDFS_USER = "testuser"
    cfg.HDFS_PARQUET_PATH = "/data/test/"
    cfg.HDFS_USE_KERBEROS = False
    cfg.LOCAL_PARQUET_PATH = ""
    cfg.API_ENDPOINT = "http://localhost:8080/ingest"
    cfg.API_TOKEN = "test-bearer-token"
    cfg.BATCH_SIZE = 1000
    return cfg


def make_parquet_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to Parquet bytes (used in HDFS mocks)."""
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pandas(df), buf)
    return buf.getvalue()
