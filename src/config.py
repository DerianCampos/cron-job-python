import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    def __init__(self) -> None:
        self.HDFS_HOST: str = os.environ["HDFS_HOST"]
        self.HDFS_PORT: int = int(os.getenv("HDFS_PORT", "50070"))
        self.HDFS_USER: str = os.getenv("HDFS_USER", "")
        self.HDFS_PARQUET_PATH: str = os.environ["HDFS_PARQUET_PATH"]

        # Kerberos (optional — set HDFS_USE_KERBEROS=true to enable)
        self.HDFS_USE_KERBEROS: bool = os.getenv("HDFS_USE_KERBEROS", "false").lower() == "true"
        self.HDFS_KEYTAB_PATH: str = os.getenv("HDFS_KEYTAB_PATH", "")
        self.HDFS_PRINCIPAL: str = os.getenv("HDFS_PRINCIPAL", "")

        self.API_ENDPOINT: str = os.environ["API_ENDPOINT"]
        self.API_TOKEN: str = os.environ["API_TOKEN"]

        self.BATCH_SIZE: int = int(os.getenv("BATCH_SIZE", "1000"))
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
        self.LOG_FILE: str = os.getenv("LOG_FILE", "/var/log/cron-job-python/job.log")

        # Local development bypass — skips HDFS when set
        self.LOCAL_PARQUET_PATH: str = os.getenv("LOCAL_PARQUET_PATH", "")
