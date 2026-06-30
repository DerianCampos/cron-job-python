import logging
import time

import pandas as pd
import requests

from .config import Config

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_BACKOFF_BASE = 2  # seconds


def _post_with_retry(
    endpoint: str, payload: str, headers: dict, batch_num: int
) -> None:
    for attempt in range(1, _MAX_RETRIES + 1):
        try:
            response = requests.post(
                endpoint, data=payload, headers=headers, timeout=30
            )
            response.raise_for_status()
            logger.info(
                "Batch %d posted successfully (HTTP %d)", batch_num, response.status_code
            )
            return
        except requests.RequestException as exc:
            if attempt == _MAX_RETRIES:
                logger.error(
                    "Batch %d failed after %d attempts: %s", batch_num, _MAX_RETRIES, exc
                )
                raise
            wait = _BACKOFF_BASE**attempt
            logger.warning(
                "Batch %d attempt %d failed, retrying in %ds: %s",
                batch_num, attempt, wait, exc,
            )
            time.sleep(wait)


def post_batches(df: pd.DataFrame, cfg: Config) -> int:
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {cfg.API_TOKEN}",
    }

    total_rows = len(df)
    batch_num = 0
    failed_batches = 0

    for start in range(0, total_rows, cfg.BATCH_SIZE):
        batch_num += 1
        batch = df.iloc[start : start + cfg.BATCH_SIZE]
        payload = batch.to_json(orient="records")
        logger.info(
            "Posting batch %d (%d rows)...", batch_num, len(batch)
        )
        try:
            _post_with_retry(cfg.API_ENDPOINT, payload, headers, batch_num)
        except requests.RequestException:
            failed_batches += 1

    return failed_batches
