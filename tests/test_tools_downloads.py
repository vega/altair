from __future__ import annotations

import io
import json
from email.message import Message
from http.client import IncompleteRead
from typing import TYPE_CHECKING
from urllib.error import HTTPError, URLError

import pytest

from tools import downloads, markup
from tools.datasets.npm import Npm
from tools.generate_schema_wrapper import download_schemafile

if TYPE_CHECKING:
    from pathlib import Path

URL = "https://example.com/expressions.md"


def http_error(code: int, retry_after: str | None = None) -> HTTPError:
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return HTTPError(URL, code, "Backend.max_conn reached", headers, None)


def fake_urlopen(*errors: Exception):
    """Raise each of ``errors`` in turn, then answer with the content."""
    remaining = list(errors)

    def urlopen(url: object, **kwargs: object) -> io.BytesIO:
        if remaining:
            raise remaining.pop(0)
        return io.BytesIO(b"{}")

    return urlopen


@pytest.fixture
def delays(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr("time.sleep", slept.append)
    return slept


@pytest.mark.parametrize(
    "error",
    [
        http_error(429),
        http_error(500),
        http_error(503),
        URLError("Temporary failure in name resolution"),
        TimeoutError(),
        ConnectionResetError(),
        IncompleteRead(b""),
    ],
    ids=repr,
)
def test_read_url_retries_transient_errors(
    monkeypatch: pytest.MonkeyPatch, delays: list[float], error: Exception
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(error))

    assert downloads.read_url(URL) == b"{}"
    assert delays == [1]


@pytest.mark.parametrize(
    ("retry_after", "waited"),
    [
        ("7", 7),
        ("0", 1),
        ("3600", 60),
        ("Wed, 21 Oct 2015 07:28:00 GMT", 1),
        ("soon", 1),
    ],
)
def test_read_url_follows_retry_after(
    monkeypatch: pytest.MonkeyPatch,
    delays: list[float],
    retry_after: str,
    waited: float,
) -> None:
    error = http_error(429, retry_after)
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(error))

    downloads.read_url(URL)

    assert delays == [waited]


@pytest.mark.parametrize(
    ("errors", "waited"),
    [
        ([http_error(404)], []),
        ([http_error(403)], []),
        ([http_error(503)] * 4, [1, 2, 4]),
        ([URLError("unreachable")] * 4, [1, 2, 4]),
    ],
    ids=["not-found", "forbidden", "gives-up-http", "gives-up-connection"],
)
def test_read_url_raises(
    monkeypatch: pytest.MonkeyPatch,
    delays: list[float],
    errors: list[Exception],
    waited: list[float],
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(*errors))

    with pytest.raises(type(errors[0])):
        downloads.read_url(URL)

    assert delays == waited


def test_retry_wraps_any_callable(delays: list[float]) -> None:
    urlopen = fake_urlopen(URLError("unreachable"), http_error(502))

    assert downloads.retry(lambda: json.load(urlopen(URL))) == {}
    assert delays == [1, 2]


def test_schema_download_retries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, delays: list[float]
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(http_error(503)))

    fp = download_schemafile("v6.0.0", tmp_path)

    assert fp.read_bytes() == b"{}"
    assert delays == [1]


def test_markdown_download_retries(
    monkeypatch: pytest.MonkeyPatch, delays: list[float]
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(http_error(503)))

    markup.read_ast_tokens(URL)

    assert delays == [1]


def test_dataset_metadata_download_retries(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, delays: list[float]
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(http_error(503)))
    npm = Npm({"metadata": tmp_path / "metadata.parquet"})

    assert npm.file("main", "datapackage.json") == {}
    assert delays == [1]
