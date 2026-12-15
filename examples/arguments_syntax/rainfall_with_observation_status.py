# /// script
# requires-python = ">=3.11"
# dependencies = ["altair"]
#
# [tool.marimo.display]
# cell_output = "above"
# ///
"""
Rainfall Bars with an Observation Status Strip
----------------------------------------------

A shared date axis aligns the rainfall bars with a strip of observation
symbols. The strip marks measured zeros, trace precipitation and dates
without a record. For a date without a row, the amount stays null.

The example uses 21 to 27 April 2024 at Seattle-Tacoma Airport (USW00024233)
from NOAA GHCN-Daily. The
`public data walkthrough <https://spreadsheettoapp.ai/case-studies/noaa-precipitation-coverage#check-the-flags>`_
provides the original station values and the date-completion script.
"""

# :new:
# category: bar charts
import altair as alt

source = alt.InlineData(
    values=[
        {"day": 21, "amount_mm": 0.8, "status": "Measured amount"},
        {"day": 22, "amount_mm": 0.0, "status": "Measured zero"},
        {"day": 23, "amount_mm": 0.0, "status": "Measured zero"},
        {"day": 24, "amount_mm": 0.0, "status": "Trace"},
        {"day": 25, "amount_mm": None, "status": "No record"},
        {"day": 26, "amount_mm": 2.0, "status": "Measured amount"},
        {"day": 27, "amount_mm": 2.3, "status": "Measured amount"},
    ]
)

day = alt.X("day:O", title="Day in April 2024", axis=alt.Axis(labelAngle=0))
base = alt.Chart(source, width=268).encode(x=day)
amounts = (
    base.transform_filter(alt.datum.amount_mm > 0)
    .mark_bar()
    .encode(
        x=alt.X("day:O", axis=None),
        y=alt.Y("amount_mm:Q", title="Precipitation (mm)"),
        tooltip=[
            alt.Tooltip("day:O", title="April day"),
            alt.Tooltip("amount_mm:Q", title="mm"),
        ],
    )
    .properties(height=138)
)

status = (
    base.transform_filter(alt.datum.status != "Measured amount")
    .mark_point(
        filled=True,
        size=100,
    )
    .encode(
        y=alt.value(14),
        shape=alt.Shape(
            "status:N",
            title="Observation",
            scale=alt.Scale(
                domain=["Measured zero", "Trace", "No record"],
                range=["circle", "triangle-up", "cross"],
            ),
            legend=alt.Legend(orient="bottom", columns=1),
        ),
        tooltip=[
            alt.Tooltip("day:O", title="April day"),
            alt.Tooltip("status:N", title="Observation"),
        ],
    )
    .properties(height=28)
)

chart = alt.vconcat(amounts, status, spacing=5).resolve_scale(x="shared")
chart
