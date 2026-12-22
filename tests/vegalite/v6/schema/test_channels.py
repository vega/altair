from __future__ import annotations

import datetime as dt
from collections import deque
from typing import TYPE_CHECKING

import pytest

from altair import Chart, InlineData
from altair.utils.schemapi import SchemaValidationError
from altair.vegalite.v6.schema import channels as alt
from altair.vegalite.v6.schema.core import DateTime

if TYPE_CHECKING:
    from collections.abc import Sequence

    from altair.vegalite.v6.schema._typing import Temporal


def test_channels_typing() -> None:
    """
    Ensuring static typing aligns with `SchemaValidationError`(s).

    Important
    ---------
    Unless a comment says otherwise, **every** ``# (type|pyright): ignore`` **is intentional**.

    Notes
    -----
    - *Non-exhaustive*, focusing on several repeated patterns.
    - Not generated from the schema
        - To avoid leaking logic defined during generation
    """
    nums: list[int] = [1, 2, 3, 4, 5]
    range_nums: range = range(5)
    day: dt.date = dt.date(2024, 10, 27)
    dates: tuple[dt.date, ...] = tuple(day.replace(day.year + n) for n in range_nums)
    dates_mixed: Sequence[Temporal | DateTime] = (
        DateTime(year=2000),
        *dates,
        dt.datetime(2001, 1, 1),
    )

    angle = alt.Angle("field:Q")
    assert angle.to_dict()

    assert angle.sort("ascending").to_dict()
    assert angle.sort("-fillOpacity").to_dict()
    assert angle.sort(None)
    assert angle.sort(nums).to_dict()
    assert angle.sort(range_nums).to_dict()
    assert angle.sort(deque(nums)).to_dict()
    assert angle.sort(dates).to_dict()
    assert angle.sort(dates_mixed).to_dict()

    # NOTE: Triggering static and runtime errors
    invariant_sequence = angle.sort([*nums, *dates])  # type: ignore[arg-type]
    with pytest.raises(SchemaValidationError):
        invariant_sequence.to_dict()

    positional_as_keyword = angle.sort(_="ascending")  # type: ignore
    with pytest.raises(
        SchemaValidationError,
        match=r"'{'_': 'ascending'}' is an invalid value for `sort`",
    ):
        positional_as_keyword.to_dict()

    with pytest.raises(
        TypeError, match=r"sort\(\) accepts at most one positional argument"
    ):
        angle.sort("field:Q", "min", "descending")  # type: ignore
    angle.sort(field="field:Q", op="min", order="descending")

    with pytest.raises(
        TypeError, match=r"sort\(\) accepts at most one positional argument"
    ):
        angle.sort("x", "ascending")  # type: ignore
    assert angle.sort(encoding="x", order="ascending").to_dict()


def test_channel_shorthand_sequences() -> None:
    fields = ("a:Q", "b:Q")
    chart = Chart(InlineData(values=[{"a": 1, "b": 2}])).mark_point()

    spec = chart.encode(
        tooltip=alt.Tooltip(fields), detail=alt.Detail(fields), order=alt.Order(fields)
    ).to_dict()
    expected = [{"field": field, "type": "quantitative"} for field in ("a", "b")]
    assert spec["encoding"] == {
        "tooltip": expected,
        "detail": expected,
        "order": expected,
    }

    color = alt.Color(fields)  # type: ignore[arg-type]
    with pytest.raises(SchemaValidationError, match=r"invalid value for `color`"):
        chart.encode(color=color).to_dict()
