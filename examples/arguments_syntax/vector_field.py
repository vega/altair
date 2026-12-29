# /// script
# requires-python = ">=3.11"
# dependencies = ["altair", "pandas"]
#
# [tool.marimo.display]
# cell_output = "above"
# ///
"""
Vector Field with Trails
------------------------
The vector at (x, y) points in the direction (-y, x), giving a
counterclockwise rotation. Longer vectors indicate greater speed.

Each vector is a separate trail with two rows. The detail channel groups
the endpoints, order connects them from tail to tip, and size tapers the
trail so that its thin end points in the direction of motion.
"""
# :new:
# category: advanced calculations

from itertools import product
from math import hypot

import altair as alt
import pandas as pd

rows = []
for vector, (x, y) in enumerate(product(range(-6, 7), repeat=2)):
    dx, dy = -y, x
    speed = hypot(dx, dy)
    if speed == 0:
        continue
    # Scale all displacements equally to keep neighboring vectors apart.
    rows.append((vector, 0, x, y, speed))
    rows.append((vector, 1, x + 0.13 * dx, y + 0.13 * dy, speed))

source = pd.DataFrame(rows, columns=["vector", "step", "x", "y", "speed"])

chart = (
    alt.Chart(source)
    .mark_trail()
    .encode(
        x=alt.X("x:Q", scale=alt.Scale(domain=[-7, 7]), axis=alt.Axis(grid=False)),
        y=alt.Y("y:Q", scale=alt.Scale(domain=[-7, 7]), axis=alt.Axis(grid=False)),
        detail="vector:N",
        order="step:Q",
        size=alt.Size("step:Q", scale=alt.Scale(range=[6, 0]), legend=None),
        color=alt.Color("speed:Q", scale=alt.Scale(scheme="viridis"), title="Speed"),
    )
    .properties(width=420, height=420)
)
chart
