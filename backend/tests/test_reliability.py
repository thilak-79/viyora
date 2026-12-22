from unittest.mock import Mock, patch

import httpx
import pytest

from app.agents.reliability import retry_read


def test_read_retry_after_transient_failure():
    operation = Mock(side_effect=[httpx.ReadTimeout("temporary"), ["ok"]])
    with patch("app.agents.reliability.time.sleep"):
        assert retry_read(operation) == ["ok"]
    assert operation.call_count == 2


def test_retry_is_bounded():
    operation = Mock(side_effect=httpx.ConnectError("offline"))
    with patch("app.agents.reliability.time.sleep"):
        with pytest.raises(httpx.ConnectError):
            retry_read(operation)
    assert operation.call_count == 2


def test_validation_error_not_retried():
    operation = Mock(side_effect=ValueError("invalid result"))
    with pytest.raises(ValueError):
        retry_read(operation)
    assert operation.call_count == 1


def test_rate_limit_not_retried():
    request = httpx.Request("GET", "https://example.invalid")
    response = httpx.Response(429, request=request)
    operation = Mock(side_effect=httpx.HTTPStatusError(
        "rate limit", request=request, response=response
    ))
    with pytest.raises(httpx.HTTPStatusError):
        retry_read(operation)
    assert operation.call_count == 1
