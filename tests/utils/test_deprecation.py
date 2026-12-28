# ruff: noqa: B018
import re
import threading
from typing import LiteralString

import pytest

from altair.utils import deprecation
from altair.utils.deprecation import (
    AltairDeprecationWarning,
    _warnings_monitor,
    deprecated,
    deprecated_warn,
)


def test_deprecated_class():
    class Dummy:
        def __init__(self, *args) -> None:
            self.args = args

    OldChart = deprecated(version="2.0.0", alternative="LayerChart")(Dummy)

    with pytest.warns(AltairDeprecationWarning, match=r"altair=2\.0\.0.+LayerChart"):
        OldChart()


def test_deprecation_decorator():
    @deprecated(version="999", alternative="func_12345")
    def func(x):
        return x + 1

    with pytest.warns(
        AltairDeprecationWarning, match=r"altair=999.+func_12345 instead"
    ):
        y = func(1)
    assert y == 2


def test_deprecation_warn():
    with pytest.warns(
        AltairDeprecationWarning,
        match=re.compile(r"altair=3321.+this code path is a noop", flags=re.DOTALL),
    ):
        deprecated_warn("this code path is a noop", version="3321", stacklevel=1)


def test_deprecated_import():
    import altair as alt

    pattern = re.compile(
        r"altair=5\.5\.0.+\.theme instead.+user.guide",
        flags=re.DOTALL | re.IGNORECASE,
    )
    with pytest.warns(AltairDeprecationWarning, match=pattern):
        alt.themes

    # NOTE: Tests that second access does not trigger a warning
    assert alt.themes
    # Then reset cache
    _warnings_monitor.clear()

    with pytest.warns(AltairDeprecationWarning, match=pattern):
        from altair import themes  # noqa: F401

    assert alt.themes == alt.theme._themes
    _warnings_monitor.clear()


def test_warn_once_is_thread_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    _warnings_monitor.clear()
    original_hit = deprecation._WarningsMonitor.hit
    both_checked = threading.Barrier(2)
    warned: list[str] = []

    def paced_hit(self: deprecation._WarningsMonitor, key: LiteralString) -> None:
        try:
            both_checked.wait(timeout=2)
        except threading.BrokenBarrierError:
            pass
        original_hit(self, key)

    def record_warn(message: str, /, *args: object, **kwargs: object) -> None:
        warned.append(str(message))

    monkeypatch.setattr(deprecation._WarningsMonitor, "hit", paced_hit)
    monkeypatch.setattr(deprecation.warnings, "warn", record_warn)

    threads = [
        threading.Thread(
            target=lambda: deprecation.deprecated_warn(
                "concurrent once", version="999", action="once"
            )
        )
        for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    _warnings_monitor.clear()
    assert sum("concurrent once" in message for message in warned) == 1
