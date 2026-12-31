"""Downloads that survive a busy or briefly unreachable host."""

from __future__ import annotations

import time
from email.utils import parsedate_to_datetime
from http.client import IncompleteRead
from typing import TYPE_CHECKING, TypeVar
from urllib import request
from urllib.error import HTTPError, URLError

if TYPE_CHECKING:
    from collections.abc import Callable
    from urllib.request import Request

__all__ = ["read_url", "retry"]

T = TypeVar("T")

_MAX_DELAY: float = 60
"""Longest wait between two attempts, even if the server asks for more."""


def _is_transient(err: Exception, /) -> bool:
    # ``HTTPError`` is a subclass of ``URLError``, so it has to be checked first
    if isinstance(err, HTTPError):
        return err.code == 429 or err.code >= 500
    return isinstance(err, (URLError, ConnectionError, TimeoutError, IncompleteRead))


def _retry_after(err: Exception, /) -> float:
    """Seconds asked for by a ``Retry-After`` header, or 0 without a usable one."""
    if not isinstance(err, HTTPError) or not (value := err.headers.get("Retry-After")):
        return 0
    if value.isdigit():
        return int(value)
    try:
        return parsedate_to_datetime(value).timestamp() - time.time()
    except ValueError:
        return 0


def retry(func: Callable[[], T], /, *, attempts: int = 4) -> T:
    """
    Call ``func``, waiting and trying again after a transient network error.

    Connection errors, timeouts, HTTP 429 and HTTP 5xx are retried.
    Other errors are raised straight away.

    Parameters
    ----------
    func
        Takes no arguments, so anything that downloads can be wrapped.
    attempts
        Total number of calls before the last error is raised.
    """
    for attempt in range(attempts - 1):
        try:
            return func()
        except Exception as err:
            if not _is_transient(err):
                raise
            time.sleep(min(max(2**attempt, _retry_after(err)), _MAX_DELAY))
    return func()


def read_url(url: str | Request, /, *, attempts: int = 4) -> bytes:
    """Return the content of ``url``, using :func:`retry`."""

    def read() -> bytes:
        with request.urlopen(url, timeout=_MAX_DELAY) as response:
            return response.read()

    return retry(read, attempts=attempts)
