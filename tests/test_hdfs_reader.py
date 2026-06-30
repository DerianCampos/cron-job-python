import io

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from unittest.mock import MagicMock, patch

from tests.conftest import make_parquet_bytes
from src.hdfs_reader import read_parquet


def test_local_bypass_single_file(tmp_path, sample_df, mock_config):
    """LOCAL_PARQUET_PATH reads from disk without touching HDFS."""
    parquet_file = tmp_path / "data.parquet"
    pq.write_table(pa.Table.from_pandas(sample_df), str(parquet_file))
    mock_config.LOCAL_PARQUET_PATH = str(parquet_file)

    result = read_parquet(mock_config)

    assert len(result) == len(sample_df)
    assert list(result.columns) == list(sample_df.columns)


def test_local_bypass_directory(tmp_path, sample_df, mock_config):
    """LOCAL_PARQUET_PATH also works with a directory of part-files."""
    half = len(sample_df) // 2
    pq.write_table(pa.Table.from_pandas(sample_df.iloc[:half]), str(tmp_path / "part0.parquet"))
    pq.write_table(pa.Table.from_pandas(sample_df.iloc[half:]), str(tmp_path / "part1.parquet"))
    mock_config.LOCAL_PARQUET_PATH = str(tmp_path)

    result = read_parquet(mock_config)

    assert len(result) == len(sample_df)


def test_read_single_file_from_hdfs(sample_df, mock_config):
    """Reads a single FILE from HDFS via the mock client."""
    parquet_bytes = make_parquet_bytes(sample_df)

    mock_reader = MagicMock()
    mock_reader.__enter__ = lambda s: io.BytesIO(parquet_bytes)
    mock_reader.__exit__ = MagicMock(return_value=False)

    mock_client = MagicMock()
    mock_client.status.return_value = {"type": "FILE"}
    mock_client.read.return_value = mock_reader

    with patch("src.hdfs_reader._build_client", return_value=mock_client):
        result = read_parquet(mock_config)

    assert len(result) == len(sample_df)


def test_read_directory_from_hdfs(sample_df, mock_config):
    """Concatenates multiple part-files from an HDFS DIRECTORY."""
    half = len(sample_df) // 2
    part1_bytes = make_parquet_bytes(sample_df.iloc[:half])
    part2_bytes = make_parquet_bytes(sample_df.iloc[half:])

    def _mock_read(path):
        data = part1_bytes if "part1" in path else part2_bytes
        cm = MagicMock()
        cm.__enter__ = lambda s: io.BytesIO(data)
        cm.__exit__ = MagicMock(return_value=False)
        return cm

    mock_client = MagicMock()
    mock_client.status.return_value = {"type": "DIRECTORY"}
    mock_client.list.return_value = [
        {"type": "FILE", "pathSuffix": "part1.parquet"},
        {"type": "FILE", "pathSuffix": "part2.parquet"},
    ]
    mock_client.read.side_effect = _mock_read

    with patch("src.hdfs_reader._build_client", return_value=mock_client):
        result = read_parquet(mock_config)

    assert len(result) == len(sample_df)


def test_empty_directory_raises(mock_config):
    """Raises FileNotFoundError when no .parquet files are found."""
    mock_client = MagicMock()
    mock_client.status.return_value = {"type": "DIRECTORY"}
    mock_client.list.return_value = []

    with patch("src.hdfs_reader._build_client", return_value=mock_client):
        with pytest.raises(FileNotFoundError):
            read_parquet(mock_config)


def test_insecure_client_requires_hdfs_user(mock_config):
    """Raises ValueError if HDFS_USER is empty and Kerberos is off."""
    mock_config.HDFS_USE_KERBEROS = False
    mock_config.HDFS_USER = ""

    with pytest.raises(ValueError, match="HDFS_USER"):
        from src.hdfs_reader import _build_client
        _build_client(mock_config)
