from __future__ import annotations

import io
from email.message import Message
from typing import TYPE_CHECKING
from urllib.error import HTTPError

import pytest

from tools import markup
from tools.generate_schema_wrapper import download_schemafile

if TYPE_CHECKING:
    from pathlib import Path


def fake_urlopen(*codes: int):
    """Answer with each of ``codes`` in turn, then with the content."""
    remaining = list(codes)

    def urlopen(url: str) -> io.BytesIO:
        if remaining:
            code = remaining.pop(0)
            raise HTTPError(url, code, "Backend.max_conn reached", Message(), None)
        return io.BytesIO(b"{}")

    return urlopen


@pytest.fixture
def delays(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr("time.sleep", slept.append)
    return slept


def test_schema_download_retries_server_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, delays: list[float]
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(503, 502))

    fp = download_schemafile("v6.0.0", tmp_path)

    assert fp.read_bytes() == b"{}"
    assert delays == [1, 2]


def test_markdown_download_retries_server_errors(
    monkeypatch: pytest.MonkeyPatch, delays: list[float]
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(503))

    markup.read_ast_tokens("https://example.com/expressions.md")

    assert delays == [1]


@pytest.mark.parametrize(
    ("codes", "waited"),
    [((404,), []), ((503, 503, 503, 503), [1, 2, 4])],
    ids=["client-error", "gives-up"],
)
def test_download_error_is_raised(
    monkeypatch: pytest.MonkeyPatch,
    delays: list[float],
    codes: tuple[int, ...],
    waited: list[float],
) -> None:
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(*codes))

    with pytest.raises(HTTPError):
        markup.read_url("https://example.com/expressions.md")

    assert delays == waited
