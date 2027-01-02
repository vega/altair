# /// script
# requires-python = ">=3.11"
# dependencies = ["altair", "pandas"]
#
# [tool.marimo.display]
# cell_output = "above"
# ///
"""
Horizontal Bar Chart with Negative Values and Labels
====================================================
This example shows a horizontal bar chart with positive and negative values,
where each text label is placed to the left of the bar for negative values
and to the right of the bar for positive values.
"""

# category: bar charts
import altair as alt
import pandas as pd

source = pd.DataFrame(
    {
        "a": ["A", "B", "C", "D", "E", "F", "G", "H", "I"],
        "b": [-28, 55, -33, 91, 81, 53, -19, 87, 52],
    }
)

base = alt.Chart(source).encode(
    alt.Y("a:N"),
    alt.X("b:Q", scale=alt.Scale(padding=20)),
)

bars = base.mark_bar().encode(
    color=alt.when(alt.datum.b > 0)
    .then(alt.value("#003865"))
    .otherwise(alt.value("#5E8AB4")),
)

text = base.mark_text(
    align=alt.expr.when(alt.datum.b < 0).then("right").otherwise("left"),
    dx=alt.expr.when(alt.datum.b < 0).then(-2).otherwise(2),
).encode(
    text="b:Q",
)

bars + text
