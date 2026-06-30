import logging
import logging.handlers
import sys

from .api_client import post_batches
from .config import Config
from .hdfs_reader import read_parquet


def _setup_logging(cfg: Config) -> None:
    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]

    try:
        file_handler = logging.handlers.RotatingFileHandler(
            cfg.LOG_FILE, maxBytes=10 * 1024 * 1024, backupCount=5
        )
        handlers.append(file_handler)
    except OSError as exc:
        # If the log directory doesn't exist yet, fall back to stdout only
        print(f"WARNING: Could not open log file {cfg.LOG_FILE}: {exc}", file=sys.stderr)

    logging.basicConfig(level=cfg.LOG_LEVEL, format=log_format, handlers=handlers)


def main() -> None:
    cfg = Config()
    _setup_logging(cfg)
    logger = logging.getLogger(__name__)

    logger.info("Job started")
    logger.info("HDFS path: %s", cfg.HDFS_PARQUET_PATH)
    logger.info("API endpoint: %s", cfg.API_ENDPOINT)
    logger.info("Batch size: %d", cfg.BATCH_SIZE)

    df = read_parquet(cfg)
    logger.info("Extracted %d rows from HDFS", len(df))

    failed = post_batches(df, cfg)
    total_batches = -(-len(df) // cfg.BATCH_SIZE)  # ceiling division

    if failed:
        logger.error(
            "Job finished with errors: %d/%d batches failed", failed, total_batches
        )
        sys.exit(1)

    logger.info(
        "Job completed successfully: %d rows sent in %d batch(es)",
        len(df), total_batches,
    )


if __name__ == "__main__":
    main()
