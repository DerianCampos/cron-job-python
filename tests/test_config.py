import pytest
from src.config import Config


def test_missing_hdfs_host(monkeypatch):
    """Missing HDFS_HOST raises KeyError at Config instantiation."""
    monkeypatch.delenv("HDFS_HOST", raising=False)
    monkeypatch.setenv("HDFS_PARQUET_PATH", "/data/test")
    monkeypatch.setenv("API_ENDPOINT", "http://api/ingest")
    monkeypatch.setenv("API_TOKEN", "tok")
    with pytest.raises(KeyError):
        Config()


def test_missing_api_token(monkeypatch):
    """Missing API_TOKEN raises KeyError at Config instantiation."""
    monkeypatch.setenv("HDFS_HOST", "namenode")
    monkeypatch.setenv("HDFS_PARQUET_PATH", "/data/test")
    monkeypatch.setenv("API_ENDPOINT", "http://api/ingest")
    monkeypatch.delenv("API_TOKEN", raising=False)
    with pytest.raises(KeyError):
        Config()


def test_defaults(monkeypatch):
    """Optional vars fall back to their defaults."""
    monkeypatch.setenv("HDFS_HOST", "namenode")
    monkeypatch.setenv("HDFS_PARQUET_PATH", "/data/test")
    monkeypatch.setenv("API_ENDPOINT", "http://api/ingest")
    monkeypatch.setenv("API_TOKEN", "tok")
    monkeypatch.delenv("BATCH_SIZE", raising=False)
    monkeypatch.delenv("HDFS_USE_KERBEROS", raising=False)
    monkeypatch.delenv("LOCAL_PARQUET_PATH", raising=False)

    cfg = Config()
    assert cfg.BATCH_SIZE == 1000
    assert cfg.HDFS_USE_KERBEROS is False
    assert cfg.LOCAL_PARQUET_PATH == ""
    assert cfg.LOG_LEVEL == "INFO"


def test_kerberos_flag(monkeypatch):
    """HDFS_USE_KERBEROS=true is parsed correctly."""
    monkeypatch.setenv("HDFS_HOST", "namenode")
    monkeypatch.setenv("HDFS_PARQUET_PATH", "/data/test")
    monkeypatch.setenv("API_ENDPOINT", "http://api/ingest")
    monkeypatch.setenv("API_TOKEN", "tok")
    monkeypatch.setenv("HDFS_USE_KERBEROS", "true")

    cfg = Config()
    assert cfg.HDFS_USE_KERBEROS is True


def test_local_parquet_path(monkeypatch):
    """LOCAL_PARQUET_PATH is read from env."""
    monkeypatch.setenv("HDFS_HOST", "namenode")
    monkeypatch.setenv("HDFS_PARQUET_PATH", "/data/test")
    monkeypatch.setenv("API_ENDPOINT", "http://api/ingest")
    monkeypatch.setenv("API_TOKEN", "tok")
    monkeypatch.setenv("LOCAL_PARQUET_PATH", "/tmp/data.parquet")

    cfg = Config()
    assert cfg.LOCAL_PARQUET_PATH == "/tmp/data.parquet"
