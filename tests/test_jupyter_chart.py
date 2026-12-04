from importlib.metadata import version as importlib_version

import pandas as pd
import pytest
from packaging.version import Version

import altair as alt
from altair.datasets import data

# Tests requiring anywidget are skipped when it is not installed.
try:
    import anywidget  # noqa: F401

    has_anywidget = True
except ImportError:
    has_anywidget = False

if has_anywidget:
    from altair.jupyter import jupyter_chart
else:
    jupyter_chart = None  # type: ignore[assignment]

skip_requires_anywidget = pytest.mark.skipif(
    not has_anywidget, reason="anywidget not importable"
)


try:
    import vegafusion  # noqa: F401

    transformers = ["default", "vegafusion"]
except ImportError:
    transformers = ["default"]

param_transformers = pytest.mark.parametrize("transformer", transformers)


_jupyter_marks = [skip_requires_anywidget, param_transformers]
if Version(importlib_version("ipywidgets")) < Version("8.1.4"):
    # See https://github.com/vega/altair/issues/3234#issuecomment-2268515312
    _jupyter_marks.append(
        pytest.mark.filterwarnings(
            "ignore:Deprecated in traitlets 4.1.*:DeprecationWarning"
        )
    )


def jupyter_marks(fn):
    # Apply each mark to the test function on its own. Calling one mark
    # decorator with another one passes it as an extra ``skipif`` condition,
    # which is always truthy and skips the test.
    for mark in _jupyter_marks:
        fn = mark(fn)
    return fn


@pytest.mark.skipif(has_anywidget, reason="anywidget is importable")
def test_jupyter_chart_without_anywidget() -> None:
    """JupyterChart should report how to install its optional dependency."""
    with pytest.raises(ImportError, match="requires the anywidget"):
        alt.JupyterChart.enable_offline()

    with pytest.raises(ImportError, match="requires the anywidget"):
        alt.JupyterChart(alt.Chart())


@jupyter_marks
def test_chart_with_no_interactivity(transformer):
    with alt.data_transformers.enable(transformer):
        source = pd.DataFrame(
            {
                "a": ["A", "B", "C", "D", "E", "F", "G", "H", "I"],
                "b": [28, 55, 43, 91, 81, 53, 19, 87, 52],
            }
        )

        chart = alt.Chart(source).mark_bar().encode(x="a", y="b")
        widget = alt.JupyterChart(chart)

        if transformer == "vegafusion":
            # With the "vegafusion" transformer, the spec is not computed until the front-end
            # sets the local_tz. Assign this property manually to simulate this.
            widget.local_tz = "UTC"
            assert widget.spec == chart.to_dict(format="vega")
        else:
            assert widget.spec == chart.to_dict()

        # There should be no params or selections initialized
        assert len(widget.selections.trait_values()) == 0
        assert len(widget.params.trait_values()) == 0


@jupyter_marks
def test_interval_selection_example(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        brush = alt.selection_interval(name="interval")

        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(
                x="Horsepower:Q",
                y="Miles_per_Gallon:Q",
                color=alt.condition(brush, "Cylinders:O", alt.value("grey")),
            )
            .add_params(brush)
        )

        widget = alt.JupyterChart(chart)

        if transformer == "vegafusion":
            widget.local_tz = "UTC"
            assert widget.spec == chart.to_dict(format="vega")
        else:
            assert widget.spec == chart.to_dict()

        # There should be one selection and zero params
        assert len(widget.selections.trait_values()) == 1
        assert len(widget.params.trait_values()) == 0

        # Check initial interval selection
        selection = widget.selections.interval
        assert isinstance(selection, jupyter_chart.IntervalSelection)
        assert selection.value == {}
        assert selection.store == []

        # Simulate Vega signal update
        store = [
            {
                "unit": "",
                "fields": [
                    {"field": "Horsepower", "channel": "x", "type": "R"},
                    {"field": "Miles_per_Gallon", "channel": "y", "type": "R"},
                ],
                "values": [
                    [40.0, 100],
                    [25, 30],
                ],
            }
        ]
        widget._vl_selections = {
            "interval": {
                "value": {
                    "Horsepower": [40.0, 100],
                    "Miles_per_Gallon": [25, 30],
                },
                "store": store,
            }
        }

        selection = widget.selections.interval
        assert isinstance(selection, jupyter_chart.IntervalSelection)
        assert selection.value == {
            "Horsepower": [40.0, 100],
            "Miles_per_Gallon": [25, 30],
        }
        assert selection.store == store


@jupyter_marks
def test_index_selection_example(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        brush = alt.selection_point(name="index")

        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(
                x="Horsepower:Q",
                y="Miles_per_Gallon:Q",
                color=alt.condition(brush, "Cylinders:O", alt.value("grey")),
            )
            .add_params(brush)
        )

        widget = alt.JupyterChart(chart)

        if transformer == "vegafusion":
            widget.local_tz = "UTC"
            assert widget.spec == chart.to_dict(format="vega")
        else:
            assert widget.spec == chart.to_dict()

        # There should be one selection and zero params
        assert len(widget.selections.trait_values()) == 1
        assert len(widget.params.trait_values()) == 0

        # Check initial interval selection
        selection = widget.selections.index
        assert isinstance(selection, jupyter_chart.IndexSelection)
        assert selection.value == []
        assert selection.store == []

        # Simulate Vega signal update
        store = [
            {"unit": "", "_vgsid_": 220},
            {"unit": "", "_vgsid_": 330},
            {"unit": "", "_vgsid_": 341},
        ]

        widget._vl_selections = {
            "index": {
                "value": {
                    "_vgsid_": "Set(220,330,341)",
                    "vlPoint": {
                        "or": [{"_vgsid_": 220}, {"_vgsid_": 330}, {"_vgsid_": 341}]
                    },
                },
                "store": store,
            }
        }

        selection = widget.selections.index
        assert isinstance(selection, jupyter_chart.IndexSelection)
        assert selection.value == [219, 329, 340]
        assert selection.store == store


@jupyter_marks
def test_point_selection(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        brush = alt.selection_point(name="point", encodings=["color"], bind="legend")

        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(
                x="Horsepower:Q",
                y="Miles_per_Gallon:Q",
                color=alt.condition(brush, "Cylinders:O", alt.value("grey")),
            )
            .add_params(brush)
        )

        widget = alt.JupyterChart(chart)

        if transformer == "vegafusion":
            widget.local_tz = "UTC"
            assert widget.spec == chart.to_dict(format="vega")
        else:
            assert widget.spec == chart.to_dict()

        # There should be one selection and zero params
        assert len(widget.selections.trait_values()) == 1
        assert len(widget.params.trait_values()) == 0

        # Check initial interval selection
        selection = widget.selections.point
        assert isinstance(selection, jupyter_chart.PointSelection)
        assert selection.value == []
        assert selection.store == []

        # Simulate Vega signal update
        store = [
            {
                "fields": [{"field": "Cylinders", "channel": "color", "type": "E"}],
                "values": [4],
            },
            {
                "fields": [{"field": "Cylinders", "channel": "color", "type": "E"}],
                "values": [5],
            },
        ]

        widget._vl_selections = {
            "point": {
                "value": {
                    "Cylinders": [4, 5],
                    "vlPoint": {"or": [{"Cylinders": 4}, {"Cylinders": 5}]},
                },
                "store": store,
            }
        }

        selection = widget.selections.point
        assert isinstance(selection, jupyter_chart.PointSelection)
        assert selection.value == [{"Cylinders": 4}, {"Cylinders": 5}]
        assert selection.store == store


@jupyter_marks
def test_param_updates(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        size_param = alt.param(
            name="size", value=10, bind=alt.binding_range(min=1, max=100)
        )
        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(
                x="Horsepower:Q",
                y="Miles_per_Gallon:Q",
                size=alt.value(size_param),
            )
            .add_params(size_param)
        )

        widget = alt.JupyterChart(chart)

        # There should be one param and zero selections
        assert len(widget.selections.trait_values()) == 0
        assert len(widget.params.trait_values()) == 1

        # Initial value should match what was provided
        assert widget.params.size == 10

        # Update param from python
        widget.params.size = 50
        assert widget.params.size == 50


@jupyter_marks
def test_boolean_param_updates(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        show_param = alt.param(
            name="show", value=False, bind=alt.binding_checkbox(name="Show")
        )
        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(
                x="Horsepower:Q",
                y="Miles_per_Gallon:Q",
                opacity=alt.when(show_param).then(alt.value(1)).otherwise(alt.value(0)),
            )
            .add_params(show_param)
        )

        widget = alt.JupyterChart(chart)

        # The initial value should stay a boolean
        assert widget.params.show is False

        # Simulate a checkbox update from Vega
        widget._params = {"show": True}
        assert widget.params.show is True

        # Update param from python, the value sent to Vega should stay a boolean
        widget.params.show = False
        assert widget.params.show is False
        assert widget._params["show"] is False


@jupyter_marks
def test_param_updates_to_null(transformer):
    with alt.data_transformers.enable(transformer):
        source = data.cars()
        origin_param = alt.param(
            name="origin",
            value="USA",
            bind=alt.binding_select(
                options=[None, "Europe", "Japan", "USA"],
                labels=["All", "Europe", "Japan", "USA"],
            ),
        )
        chart = (
            alt.Chart(source)
            .mark_point()
            .encode(x="Horsepower:Q", y="Miles_per_Gallon:Q")
            .transform_filter(
                (alt.datum.Origin == origin_param) | (origin_param == None)  # noqa: E711
            )
            .add_params(origin_param)
        )

        widget = alt.JupyterChart(chart)
        assert widget.params.origin == "USA"

        # Simulate the "All" option being picked, which sets the signal to null
        widget._params = {"origin": None}
        assert widget.params.origin is None

        # A param can be set back to null from python too
        widget.params.origin = "Japan"
        assert widget.params.origin == "Japan"
        widget.params.origin = None
        assert widget._params["origin"] is None
