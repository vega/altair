# /// script
# requires-python = ">=3.11"
# dependencies = ["altair", "pandas"]
#
# [tool.marimo.display]
# cell_output = "above"
# ///
"""
Find a Quantile with a Slider
-----------------------------
How much stock covers at least 90% of four-week demand scenarios?
Move the slider to choose a coverage target. Each scenario draws four
weeks independently, with replacement, from twelve sample sales counts.

The first filter keeps the steps at or above the target. A join aggregate
finds the smallest remaining stock level while preserving its actual
coverage. The second filter picks that point for the label.
"""
# :new:
# category: interactive charts
from collections import Counter
from itertools import product

import altair as alt
import pandas as pd

weekly = [42, 38, 51, 47, 40, 55, 49, 44, 53, 46, 50, 41]
counts = Counter(map(sum, product(weekly, repeat=4)))
source = pd.DataFrame(sorted(counts.items()), columns=["units", "ways"])
source["coverage"] = source["ways"].cumsum() / source["ways"].sum()

slider = alt.binding_range(min=50, max=99, step=1, name="Target coverage (%) ")
target = alt.param(name="target", value=90, bind=slider)

base = alt.Chart(source).encode(
    alt.X("units:Q", title="Units in stock", scale=alt.Scale(zero=False)),
    alt.Y("coverage:Q", title="Share of scenarios covered", axis=alt.Axis(format="%")),
)
curve = base.mark_line(interpolate="step-after")

cutoff = (
    base.transform_filter(alt.datum.coverage >= target / 100)
    .transform_joinaggregate(first="min(units)")
    .transform_filter(alt.datum.units == alt.datum.first)
)
point = cutoff.mark_point(filled=True, color="darkorange", size=90)
label = cutoff.mark_text(align="right", dx=-9, dy=-5).encode(text="units:Q")

chart = (curve + point + label).add_params(target)
chart
