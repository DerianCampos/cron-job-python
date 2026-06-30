import requests
import pytest
from unittest.mock import MagicMock, patch

from src.api_client import post_batches


def _ok_response():
    r = MagicMock()
    r.status_code = 200
    r.raise_for_status = MagicMock()
    return r


def test_correct_batch_count(sample_df, mock_config):
    """2500 rows with BATCH_SIZE=1000 produces exactly 3 POST calls."""
    mock_config.BATCH_SIZE = 1000
    posted = []

    with patch("requests.post", side_effect=lambda *a, **kw: (posted.append(kw.get("data", "")), _ok_response())[1]):
        failed = post_batches(sample_df, mock_config)

    assert failed == 0
    assert len(posted) == 3


def test_bearer_token_in_every_request(sample_df, mock_config):
    """Authorization header is present on every batch request."""
    captured = []

    def fake_post(url, data, headers, timeout):
        captured.append(headers.copy())
        return _ok_response()

    with patch("requests.post", side_effect=fake_post):
        post_batches(sample_df, mock_config)

    for h in captured:
        assert h["Authorization"] == f"Bearer {mock_config.API_TOKEN}"
        assert h["Content-Type"] == "application/json"


def test_payload_is_valid_json(sample_df, mock_config):
    """Each batch payload is valid JSON with the correct row count."""
    import json
    mock_config.BATCH_SIZE = 1000
    payloads = []

    def fake_post(url, data, headers, timeout):
        payloads.append(json.loads(data))
        return _ok_response()

    with patch("requests.post", side_effect=fake_post):
        post_batches(sample_df, mock_config)

    assert sum(len(p) for p in payloads) == len(sample_df)


def test_retry_succeeds_on_third_attempt(sample_df, mock_config):
    """Retries twice then succeeds — reported as 0 failures."""
    mock_config.BATCH_SIZE = len(sample_df)  # single batch
    call_count = [0]

    def flaky_post(url, data, headers, timeout):
        call_count[0] += 1
        if call_count[0] < 3:
            raise requests.ConnectionError("temporary error")
        return _ok_response()

    with patch("requests.post", side_effect=flaky_post), patch("time.sleep"):
        failed = post_batches(sample_df, mock_config)

    assert failed == 0
    assert call_count[0] == 3


def test_all_retries_exhausted_counts_failure(sample_df, mock_config):
    """Returns 1 when all 3 attempts fail for a single batch."""
    mock_config.BATCH_SIZE = len(sample_df)

    with patch("requests.post", side_effect=requests.ConnectionError("down")), \
         patch("time.sleep"):
        failed = post_batches(sample_df, mock_config)

    assert failed == 1


def test_http_error_counts_as_failure(sample_df, mock_config):
    """HTTP 500 response (raise_for_status) counts as a failed batch."""
    mock_config.BATCH_SIZE = len(sample_df)

    def bad_response(*a, **kw):
        r = MagicMock()
        r.status_code = 500
        r.raise_for_status.side_effect = requests.HTTPError("500 Server Error")
        return r

    with patch("requests.post", side_effect=bad_response), patch("time.sleep"):
        failed = post_batches(sample_df, mock_config)

    assert failed == 1


def test_partial_failure_counted(sample_df, mock_config):
    """Only failed batches are counted — successful ones are not."""
    mock_config.BATCH_SIZE = 1000  # 3 batches total
    call_count = [0]

    def mixed_post(url, data, headers, timeout):
        call_count[0] += 1
        # Fail only the second batch (calls 4-6 after retries; simplify: fail batch 2 attempt 1-3)
        if call_count[0] in (2, 3, 4):
            raise requests.ConnectionError("batch 2 down")
        return _ok_response()

    with patch("requests.post", side_effect=mixed_post), patch("time.sleep"):
        failed = post_batches(sample_df, mock_config)

    assert failed == 1
