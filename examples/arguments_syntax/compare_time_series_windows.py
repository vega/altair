# /// script
# requires-python = ">=3.11"
# dependencies = ["altair", "pandas"]
#
# [tool.marimo.display]
# cell_output = "above"
# ///
"""Compare two time-series windows by sample offset
------------------------------------------------

Align two windows on the same sample offsets. Use the original
sample index in the tooltip to trace each value back to the series.
"""

# :new:
# category: line charts
import altair as alt
import pandas as pd

values = [2, 4, 7, 4, 1, 0, 5, 8, 6, 3, 2, 4, 6, 4, 2]
window_size = 5
windows = {"Query": 0, "Match": 10}
source = pd.DataFrame(
    [
        {"offset": offset, "sample": start + offset, "value": value, "window": label}
        for label, start in windows.items()
        for offset, value in enumerate(values[start : start + window_size])
    ]
)

chart = (
    alt.Chart(source)
    .mark_line(point=True)
    .encode(
        x=alt.X("offset:Q", title="Sample offset", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("value:Q", title="Value"),
        color=alt.Color("window:N", title="Window"),
        tooltip=["window:N", "offset:Q", "sample:Q", "value:Q"],
    )
)

chart
