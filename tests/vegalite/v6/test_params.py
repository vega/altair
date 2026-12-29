"""Tests for variable parameters and selection parameters."""

import copy
import json
import pickle
import re
import warnings
from itertools import permutations

import pandas as pd
import pytest

import altair.vegalite.v6 as alt
from altair.utils.deprecation import AltairDeprecationWarning
from tests import skip_requires_vl_convert


def test_variable_param():
    data = pd.DataFrame([{"a": "A", "b": 28}])

    rad_slider = alt.binding_range(min=0, max=20, step=1)
    rad_var = alt.param(bind=rad_slider, value=0, name="paramName")

    c = (
        alt.Chart(data)
        .mark_bar(cornerRadius=rad_var)
        .encode(
            x="a:N",
            y="b:Q",
        )
        .add_params(rad_var)
    )

    dct = c.to_dict()

    mark_dict = {"type": "bar", "cornerRadius": {"expr": "paramName"}}
    param_list = [
        {
            "name": "paramName",
            "bind": {"input": "range", "max": 20, "min": 0, "step": 1},
            "value": 0,
        }
    ]

    assert dct["mark"] == mark_dict
    assert dct["params"] == param_list


def test_param_expr():
    height_var = alt.param(name="height")
    inner_var = height_var / 2
    tick_var = (3 * height_var) / 4

    height_str = height_var._to_expr()
    inner_str = inner_var._to_expr()
    tick_str = tick_var._to_expr()

    assert height_str == "height"
    assert inner_str == "(height / 2)"
    assert tick_str == "((3 * height) / 4)"

    data = pd.DataFrame({"r1": [310, 0], "r2": [270, 0], "r3": [125, 225]})

    c1 = alt.Chart(data).mark_bar(size=height_var).encode(x="r1")

    c2 = alt.Chart(data).mark_bar(size=inner_var).encode(x="r2")

    c3 = alt.Chart(data).mark_tick(size=tick_var).encode(x="r3")

    c = (c1 + c2 + c3).add_params(height_var)

    dct = c.to_dict()
    expr_set = {d["mark"]["size"]["expr"] for d in dct["layer"]}

    assert "height" in expr_set
    assert "(height / 2)" in expr_set
    assert "((3 * height) / 4)" in expr_set


def test_selection_deprecation():
    # We use the `warnings.catch_warnings` context so pytest will also report deprecation warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")

        # new syntax
        alt.selection_point()
        alt.selection_interval()

        # this v4 syntax is deprecated
        with pytest.warns(AltairDeprecationWarning):
            alt.selection_single()
        with pytest.warns(AltairDeprecationWarning):
            alt.selection_multi()

        # new syntax
        brush = alt.selection_interval()
        c = alt.Chart().mark_point()
        c.add_params(brush)

        # this v4 syntax is deprecated
        brush = alt.selection_interval()
        c = alt.Chart().mark_point()
        with pytest.warns(AltairDeprecationWarning):
            c.add_selection(brush)


def test_parameter_naming() -> None:
    # test explicit naming
    prm = alt.param(name="some_name")
    assert prm.param.name == "some_name"

    direct = alt.Parameter("direct_name")
    assert isinstance(direct.param, alt.VariableParameter)
    assert direct.param.name == "direct_name"

    unnamed = alt.Parameter()
    assert isinstance(unnamed.param, alt.VariableParameter)
    assert re.match(r"param_([0-9a-f]{16})", unnamed.param.name)

    with pytest.raises(
        ValueError,
        match="'param' must be provided when 'param_type' is 'selection'",
    ):
        alt.Parameter(param_type="selection")

    # test automatic naming which now uses hash-based naming
    prm0, prm1, prm2 = (alt.param() for _ in range(3))

    # Check that all parameters have hash-based names (16 character hex)
    res = re.match(r"param_([0-9a-f]{16})", prm0.param.name)
    assert res, f"Expected hash-based name, got: {prm0.param.name}"

    # With hash-based naming, identical specifications get the same name
    assert prm0.param.name == prm1.param.name == prm2.param.name, (
        "Identical parameters should have same hash-based name"
    )


def test_selection_expression():
    from altair.expr.core import Expression

    data = pd.DataFrame([{"a": "A", "b": 28}])

    sel = alt.selection_point(fields=["b"])
    se = sel.b | 300

    assert isinstance(se, alt.SelectionExpression)
    assert isinstance(se.expr, Expression)

    c = (
        alt.Chart(data)
        .mark_point()
        .encode(
            x="a:N",
            y="b:Q",
            size=alt.value(se),
        )
        .add_params(sel)
    )

    dct = c.to_dict()
    expr_str = str(se.expr)

    assert dct["encoding"]["size"]["value"]["expr"] == expr_str


def test_selection_condition():
    sel = alt.selection_point(empty=False)

    c = (
        alt.Chart()
        .mark_point()
        .encode(size=alt.condition(sel, alt.value(100), alt.value(10)))
        .add_params(sel)
    )

    dct = c.to_dict()

    param_name = sel.param.name

    cond = dct["encoding"]["size"]["condition"]

    assert cond["value"] == 100
    assert cond["param"] == param_name

    # The else condition
    assert dct["encoding"]["size"]["value"] == 10


def test_selection_interval_value_typing() -> None:
    """Ensure each encoding restricts types independently."""
    import datetime as dt

    w_date = dt.date(2005, 1, 1), dt.date(2009, 1, 1)
    w_float = (0, 999)
    w_date_datetime = dt.date(2005, 1, 1), alt.DateTime(year=2009)
    w_str = ["0", "500"]

    a = alt.selection_interval(encodings=["x"], value={"x": w_date}).to_dict()
    b = alt.selection_interval(encodings=["y"], value={"y": w_float}).to_dict()
    c = alt.selection_interval(encodings=["x"], value={"x": w_date_datetime}).to_dict()
    d = alt.selection_interval(encodings=["text"], value={"text": w_str}).to_dict()

    a_b = alt.selection_interval(
        encodings=["x", "y"], value={"x": w_date, "y": w_float}
    ).to_dict()
    a_c = alt.selection_interval(
        encodings=["x", "y"], value={"x": w_date, "y": w_date_datetime}
    ).to_dict()
    b_c_d = alt.selection_interval(
        encodings=["x", "y", "text"],
        value={"x": w_date_datetime, "y": w_float, "text": w_str},
    ).to_dict()

    assert a
    assert b
    assert c
    assert d
    assert a_b
    assert a_c
    assert b_c_d


def test_creation_views_params_layered_repeat_chart():
    import altair as alt
    from altair.datasets import data

    source = alt.UrlData(data.flights_2k.url, format={"parse": {"date": "date"}})

    brush = alt.selection_interval(encodings=["x"])

    # Define the base chart, with the common parts of the
    # background and highlights
    base = (
        alt.Chart(width=160, height=130)
        .mark_bar()
        .encode(x=alt.X(alt.repeat("column")).bin(maxbins=20), y="count()")
    )

    # gray background with selection
    background = base.encode(color=alt.value("#ddd")).add_params(brush)

    # blue highlights on the transformed data
    highlight = base.transform_filter(brush)

    # layer the two charts & repeat
    c = (
        alt.layer(background, highlight, data=source)
        .transform_calculate("time", "hours(datum.date)")
        .repeat(column=["distance", "delay", "time"])
    )

    dct = c.to_dict()
    assert "child__column_distance_view_" in dct["params"][0]["views"][0]


@pytest.mark.parametrize(
    ("repeat", "suffixes"),
    [
        ({"repeat": ["a b", "1c"]}, ["a_b", "_1c"]),
        ({"row": ["a b"], "column": ["1c", "d.e"]}, ["row_a_bcolumn__1c", "row_a_bcolumn_d_e"]),
        ({"layer": ["a b", "1c"]}, ["layer_a_b"]),
        ({"column": ["1c", "d.e"], "layer": ["a b", "1c"]}, ["column__1cchild__layer_a_b", "column_d_echild__layer_a_b"]),
    ],
)  # fmt: skip
@pytest.mark.parametrize("add_before_repeat", [True, False])
def test_repeat_selection_views(repeat, suffixes, add_before_repeat):
    """The views of a selection must match the names that Vega-Lite generates."""
    brush = alt.selection_interval(name="brush")
    base = alt.Chart(name="view").mark_point().encode(x="x:Q", y="y:Q")
    if add_before_repeat:
        chart = base.add_params(brush).repeat(**repeat)
    else:
        chart = base.repeat(**repeat).add_params(brush)

    params = chart.to_dict()["params"]
    assert params[0]["views"] == [f"view_child__{suffix}" for suffix in suffixes]


@skip_requires_vl_convert
@pytest.mark.parametrize(
    ("repeat", "n_views"),
    [
        ({"repeat": ["a b", "1c"]}, 2),
        ({"row": ["a b", "1c"], "column": ["a b", "1c"]}, 4),
        ({"layer": ["x", "y"]}, 1),
        ({"layer": ["a b", "1c"]}, 1),
        ({"column": ["a b", "1c"], "layer": ["a b", "1c"]}, 2),
    ],
)
@pytest.mark.parametrize("layered_spec", [True, False])
def test_repeat_selection_is_compiled(repeat, n_views, layered_spec):
    """Each repeated view gets the selection once, and the chart can be rendered."""
    import vl_convert as vlc

    data = pd.DataFrame({"x": [1, 2], "y": [3, 4], "a b": [5, 6], "1c": [7, 8]})
    field = alt.repeat(next(reversed(repeat)))
    base = alt.Chart(data).mark_point().encode(x=alt.X(field, type="quantitative"))
    chart = base.add_params(alt.selection_interval(name="brush"))
    if layered_spec:
        chart += base.mark_line()

    spec = chart.repeat(**repeat).to_dict()
    compiled = json.dumps(vlc.vegalite_to_vega(spec))
    assert compiled.count('"name": "brush_tuple"') == n_views
    assert vlc.vegalite_to_svg(spec)


def test_parameter_deduplication():
    """Test that hash-based parameters are deduplicated to avoid duplicate signal names."""
    # Test with hash-based naming - these should be deduplicated
    param1 = alt.param()  # Will get hash-based name
    param2 = alt.param()  # Will get same hash-based name

    chart = alt.Chart().mark_point().add_params(param1, param2)

    # Check that only one parameter was added
    assert len(chart.params) == 1
    assert param1.name == param2.name  # Should have same hash-based name
    assert chart.params[0].name == param1.name

    # Test that the spec doesn't have duplicate parameter names
    spec = chart.to_dict()
    param_names = [p["name"] for p in spec["params"]]
    assert len(param_names) == len(set(param_names)), (
        "Duplicate parameter names found in spec"
    )


def test_explicitly_named_parameters_error():
    """Test that explicitly named parameters with duplicate names raise an error."""
    # Create two parameters with explicit names - this should raise an error
    param1 = alt.param(name="my_param_1")
    param2 = alt.param(name="my_param_1")

    # Create a chart and add both parameters - should raise an error
    with pytest.raises(
        ValueError, match="Duplicate explicit parameter name: my_param_1"
    ):
        alt.Chart().mark_point().add_params(param1, param2)


@pytest.mark.parametrize("concat", [alt.concat, alt.hconcat, alt.vconcat])
@pytest.mark.parametrize("selection", ["point", "interval", "scales"])
@pytest.mark.parametrize("add_before_concat", [False, True])
def test_shared_selection_does_not_warn(concat, selection, add_before_concat):
    if selection == "scales":
        params = [
            alt.selection_interval(bind="scales", encodings=[encoding])
            for encoding in ["x", "y"]
        ]
    else:
        params = [getattr(alt, f"selection_{selection}")(resolve="global")]

    base = alt.Chart().mark_point().encode(y="y:Q").properties(width=250, height=250)
    original = base.to_dict()
    left = base.encode(x="x:Q").properties(name="left")
    right = base.encode(x="y:Q").properties(name="right")
    expected = concat(left, right).to_dict()
    expected["params"] = [
        {**param.param.to_dict(), "views": ["left", "right"]} for param in params
    ]

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        if add_before_concat:
            shared = base.add_params(*params)
            chart = concat(
                shared.encode(x="x:Q").properties(name="left"),
                shared.encode(x="y:Q").properties(name="right"),
            )
        else:
            chart = concat(left, right).add_params(*params)
        result = chart.to_dict()
        assert alt.Chart.from_dict(result).to_dict() == result

    assert result == expected
    assert base.to_dict() == original


@pytest.mark.parametrize(
    "copy_mode", ["shallow", "deep", "partial", "python", "python_deep", "pickle"]
)
def test_shared_selection_survives_copying(copy_mode):
    brush = alt.selection_interval()
    base = alt.Chart().mark_point().add_params(brush)
    original = base.to_dict()
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        if copy_mode == "shallow":
            cloned = base.copy(deep=False)
        elif copy_mode == "deep":
            cloned = base.copy()
        elif copy_mode == "partial":
            cloned = base.copy(deep=["params"])
        elif copy_mode == "python":
            cloned = copy.copy(base)
        elif copy_mode == "python_deep":
            cloned = copy.deepcopy(base)
        else:
            cloned = pickle.loads(pickle.dumps(base))
        result = alt.hconcat(
            base.properties(name="left"), cloned.properties(name="right")
        ).to_dict()

    assert result["params"] == [{**brush.param.to_dict(), "views": ["left", "right"]}]
    assert base.to_dict() == original


@pytest.mark.parametrize("nested_type", ["concat", "layer", "facet", "repeat"])
@pytest.mark.parametrize("add_before_concat", [False, True])
def test_nested_shared_selection_does_not_warn(nested_type, add_before_concat):
    brush = alt.selection_interval()
    base = (
        alt.Chart(pd.DataFrame({"x": [1, 2], "y": [3, 4], "category": ["a", "b"]}))
        .mark_point()
        .encode(x="x:Q", y="y:Q")
    )
    original = base.to_dict()

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        selected = base.add_params(brush) if add_before_concat else base
        if nested_type == "concat":
            nested = alt.hconcat(selected, selected)
        elif nested_type == "layer":
            nested = alt.layer(selected, selected.mark_line())
        elif nested_type == "facet":
            nested = selected.facet(column="category:N")
        else:
            nested = selected.repeat(column=["x", "y"])
        chart = alt.vconcat(nested, selected)
        if not add_before_concat:
            chart = chart.add_params(brush)
        result = chart.to_dict()

    assert len(result["params"]) == 1
    assert result["params"][0]["name"] == brush.name
    assert base.to_dict() == original


@pytest.mark.parametrize("compose", [alt.concat, alt.hconcat, alt.vconcat, alt.layer])
@pytest.mark.parametrize("placement", ["children", "one_call", "existing"])
def test_independent_identical_selections_warn(compose, placement):
    first = alt.selection_interval()
    second = alt.selection_interval()
    base = alt.Chart().mark_point()
    original = base.to_dict()
    build = {
        "children": lambda: compose(base.add_params(first), base.add_params(second)),
        "one_call": lambda: compose(base, base).add_params(first, second),
        "existing": lambda: compose(base, base).add_params(first).add_params(second),
    }[placement]

    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        chart = build()

    assert len(chart.to_dict()["params"]) == 1
    assert base.to_dict() == original


@pytest.mark.parametrize("existing", [False, True])
def test_unit_selection_deduplication_retains_origins_without_mutating_source(existing):
    first = alt.selection_point()
    second = alt.selection_point()
    base = alt.Chart().mark_point()
    source = base.add_params(first)
    original = source.to_dict()

    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        merged = (
            source.add_params(second) if existing else base.add_params(first, second)
        )

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = alt.hconcat(merged, source, base.add_params(second)).to_dict()
    assert len(result["params"]) == 1
    assert source.to_dict() == original

    # A merge must not teach its source chart that it already contains `second`.
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        alt.hconcat(source, base.add_params(second))


@pytest.mark.parametrize("compose", [alt.concat, alt.hconcat, alt.vconcat, alt.layer])
@pytest.mark.parametrize("component", ["a", "b"])
@pytest.mark.parametrize("reverse", [False, True])
def test_reusing_merged_selection_is_silent_in_both_orders(compose, component, reverse):
    first, second = (alt.selection_interval() for _ in range(2))
    base = alt.Chart().mark_point()
    a, b = base.add_params(first), base.add_params(second)
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        ab = compose(a, b)
    sources = [ab, {"a": a, "b": b}[component]]
    originals = [chart.to_dict() for chart in sources]

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = compose(*(sources[::-1] if reverse else sources)).to_dict()
    assert len(result["params"]) == 1
    assert [chart.to_dict() for chart in sources] == originals


@pytest.mark.parametrize("compose", [alt.concat, alt.hconcat, alt.vconcat, alt.layer])
@pytest.mark.parametrize("order", list(permutations(("a", "b", "ab"))))
def test_reusing_known_origin_group_is_silent_in_all_input_orders(compose, order):
    first, second = (alt.selection_point() for _ in range(2))
    base = alt.Chart().mark_point()
    a, b = base.add_params(first), base.add_params(second)
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        ab = compose(a, b)
    charts = {"a": a, "b": b, "ab": ab}

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = compose(*(charts[key] for key in order)).to_dict()
    assert len(result["params"]) == 1


@pytest.mark.parametrize("order", list(permutations(("a", "b", "ab"))))
def test_unit_merge_considers_all_original_origin_groups(order):
    first, second = (alt.selection_point() for _ in range(2))
    base = alt.Chart().mark_point()
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        merged = base.add_params(first, second)
    combined = alt.Parameter(param=merged.params[0].copy(), param_type="selection")
    params = {"a": first, "b": second, "ab": combined}
    assert first.name == second.name == combined.name

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = base.add_params(*(params[key] for key in order)).to_dict()
    assert len(result["params"]) == 1


@pytest.mark.parametrize("compose", [alt.concat, alt.hconcat, alt.vconcat, alt.layer])
@pytest.mark.parametrize("order", list(permutations(("a", "ab", "c"))))
def test_new_independent_origin_still_warns_in_all_input_orders(compose, order):
    first, second, third = (alt.selection_interval() for _ in range(3))
    base = alt.Chart().mark_point()
    a, b, c = (base.add_params(param) for param in (first, second, third))
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        ab = compose(a, b)
    charts = {"a": a, "ab": ab, "c": c}

    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        result = compose(*(charts[key] for key in order)).to_dict()
    assert len(result["params"]) == 1


@pytest.mark.parametrize("reverse", [False, True])
def test_nested_merges_warn_for_new_origins_even_when_other_origins_overlap(reverse):
    first, second, third = (alt.selection_interval() for _ in range(3))
    base = alt.Chart().mark_point()
    a, b, c = (base.add_params(brush) for brush in (first, second, third))

    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        ab = alt.hconcat(a, b)
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        ac = alt.hconcat(a, c)
    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        combined = alt.vconcat(*((ac, ab) if reverse else (ab, ac)))

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        result = alt.vconcat(combined, combined.copy(), a, b, c).to_dict()
    assert len(result["params"]) == 1


@pytest.mark.parametrize("known_origin", ["left", "right", "neither"])
@pytest.mark.parametrize("aggregate", [False, True])
def test_selection_without_origin_still_warns(known_origin, aggregate):
    brush = alt.selection_interval()
    base = alt.Chart().mark_point().add_params(brush)
    if aggregate:
        other = alt.Chart().mark_point().add_params(alt.selection_interval())
        with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
            base = alt.hconcat(base, other)
    spec = base.to_dict()
    spec.pop("$schema", None)
    spec.pop("config", None)
    restored = alt.Chart.from_dict(spec)
    left = base if known_origin == "left" else restored
    right = base if known_origin == "right" else restored

    with pytest.warns(UserWarning, match="Automatically deduplicated selection"):
        alt.hconcat(left, right)


def test_selection_origin_does_not_affect_spec_or_hashes():
    first, second = (alt.selection_interval() for _ in range(2))
    base = alt.Chart().mark_point()
    left, right = (base.add_params(brush) for brush in (first, second))

    assert first.name == second.name
    assert left == right
    assert left.to_json() == right.to_json()
    assert left._get_view_hash_name() == right._get_view_hash_name()


def test_identical_hash_based_parameters_deduplication():
    """Test that identical parameters with hash-based names are deduplicated."""
    from altair.datasets import data

    cars = data.cars.url
    param_opacity = alt.param(value=1)
    param_size = alt.param(value=1)

    # Create chart with same parameter added twice
    chart = (
        alt.Chart(cars)
        .mark_circle(opacity=param_opacity, size=param_size)
        .encode(x="Horsepower:Q", y="Miles_per_Gallon:Q", color="Origin:N")
        .add_params(param_opacity, param_size)
    )

    # Check that only one parameter was added
    assert len(chart.params) == 1

    # Get the spec and verify it has only one parameter
    spec = chart.to_dict()
    assert len(spec["params"]) == 1

    # Verify the parameter name is hash-based
    param_name = spec["params"][0]["name"]
    assert param_name.startswith("param_")
    assert len(param_name) == 22  # "param_" + 16 hex chars

    # Verify both opacity and size reference the same parameter
    assert spec["mark"]["opacity"]["expr"] == param_name
    assert spec["mark"]["size"]["expr"] == param_name


def test_interactive_name_respected():
    import altair as alt

    # A fixed URL, not ``data.cars.url``: the hash asserted below includes the
    # data URL, so it must not change whenever the vega-datasets pin is bumped.
    cars = "https://cdn.jsdelivr.net/npm/vega-datasets@v3.3.1/data/cars.json"

    chart = (
        alt.Chart(cars)
        .mark_point()
        .encode(x="Horsepower:Q", y="Miles_per_Gallon:Q")
        .interactive(name="MY_CHART")
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        spec = (chart & chart).to_dict()
    # There should be a single parameter with the name 'MY_CHART'
    param_names = [p["name"] for p in spec["params"]]
    assert param_names == ["MY_CHART"], f"Expected ['MY_CHART'], got {param_names}"

    # Check that the parameter has the correct view IDs
    # The view IDs should be deterministic and consistent across OS/chart types
    param = spec["params"][0]
    assert "views" in param, "Parameter should have 'views' field"
    view_ids = param["views"]
    assert len(view_ids) == 2, f"Expected 2 view IDs, got {len(view_ids)}"

    # The view IDs should follow the pattern: view_<hash>_<position>
    # where <hash> is the same for both charts (they're identical)
    # and <position> is 0 and 1 for the two concatenated charts
    assert view_ids[0].endswith("_0"), (
        f"First view ID should end with '_0', got {view_ids[0]}"
    )
    assert view_ids[1].endswith("_1"), (
        f"Second view ID should end with '_1', got {view_ids[1]}"
    )

    # Both view IDs should have the same base hash name
    base_name_0 = view_ids[0].rsplit("_", 1)[0]
    base_name_1 = view_ids[1].rsplit("_", 1)[0]
    assert base_name_0 == base_name_1, (
        f"View IDs should have same base name: {base_name_0} vs {base_name_1}"
    )

    # The base name should start with 'view_' and contain a hex hash
    assert base_name_0.startswith("view_"), (
        f"Base name should start with 'view_', got {base_name_0}"
    )
    hash_part = base_name_0[5:]  # Remove 'view_' prefix
    assert len(hash_part) == 16, (
        f"Hash part should be 16 characters, got {len(hash_part)}: {hash_part}"
    )
    assert all(c in "0123456789abcdef" for c in hash_part), (
        f"Hash part should be hex, got {hash_part}"
    )

    # For this specific chart configuration, we expect a consistent hash
    # This ensures the hash is deterministic across different runs/OS
    # Note: The hash includes the data URL, ensuring charts with different data sources
    # get different hashes (fix for issue #3981)
    expected_base_name = "view_0b0ae4c8600ec959"
    assert base_name_0 == expected_base_name, (
        f"Expected base name {expected_base_name}, got {base_name_0}"
    )


def test_vconcat_different_data_unique_names():
    # This tests that charts with the same spec but different data
    # get unique view names (issue #3981)
    df_peak = pd.DataFrame(
        {"site": [1, 2, 3, 4, 5], "escape": [0.1, 0.9, 0.1, 0.2, 0.1]}
    )
    df_valley = pd.DataFrame(
        {"site": [1, 2, 3, 4, 5], "escape": [0.9, 0.1, 0.9, 0.8, 0.9]}
    )

    selection = alt.selection_point(fields=["site"], on="mouseover", empty=False)

    def make_layered_chart(df, title):
        base = alt.Chart(df).encode(
            x="site:O",
            y=alt.Y("escape:Q", scale=alt.Scale(domain=[0, 1])),
        )
        lines = base.mark_line(size=1)
        points = base.encode(
            size=alt.condition(selection, alt.value(80), alt.value(30)),
        ).mark_circle(filled=True)
        return (lines + points).add_params(selection)

    chart = alt.vconcat(
        make_layered_chart(df_peak, "Peak at site 2"),
        make_layered_chart(df_valley, "Valley at site 2"),
    )

    spec = chart.to_dict()

    # Check that layers in different vconcat rows have different names
    vconcat_charts = spec["vconcat"]
    line_names = []
    for row in vconcat_charts:
        layers = row["layer"]
        line_layer = layers[0]
        if "name" in line_layer:
            line_names.append(line_layer["name"])

    if len(line_names) >= 2:
        assert line_names[0] != line_names[1], (
            f"Layers should have unique names when data differs, "
            f"but both got name: {line_names[0]}"
        )


def test_vconcat_layered_charts_with_parent_transforms_have_unique_names():
    # Regression test for issue #4065: layered charts in a concat can have
    # identical inner layer specs while differing only on the parent layer chart.
    df = pd.DataFrame(
        {
            "site": [1, 2, 3, 4, 5] * 2,
            "antibody": ["a"] * 5 + ["b"] * 5,
            "escape": [0.2, 0.8, 0.2, 0.3, 0.2, 0.4, 1.0, 0.4, 0.5, 0.4],
        }
    )

    hover = alt.selection_point(fields=["site"], on="mouseover", empty=False)
    base = alt.Chart(df).encode(
        x="site:O",
        y=alt.Y("escape:Q", scale=alt.Scale(domain=[0, 1])),
    )
    lines = base.mark_line(size=1)
    points = base.encode(
        size=alt.condition(hover, alt.value(120), alt.value(40))
    ).mark_circle(filled=True)
    layered = lines + points

    mean_panel = layered.transform_aggregate(escape="mean(escape)", groupby=["site"])
    indiv_panel = layered.encode(detail="antibody:N")

    spec = alt.vconcat(mean_panel, indiv_panel).add_params(hover).to_dict()
    line_names = [panel["layer"][0]["name"] for panel in spec["vconcat"]]

    assert line_names[0] != line_names[1]
    assert line_names[0].endswith("_0")
    assert line_names[1].endswith("_1")


def test_vconcat_layered_charts_include_all_views_for_selection_params():
    df = pd.DataFrame(
        {
            "x": [1, 2, 3, 1, 2, 3],
            "category": ["a", "a", "a", "b", "b", "b"],
            "y": [1, 3, 2, 2, 4, 3],
        }
    )

    hover = alt.selection_point(fields=["x"], on="mouseover", empty=False)
    base = alt.Chart(df).encode(
        x="x:O",
        y="y:Q",
    )
    lines = base.mark_line(size=1)
    points = base.encode(
        size=alt.condition(hover, alt.value(120), alt.value(40))
    ).mark_circle(filled=True)
    layered = lines + points

    mean_panel = layered.transform_aggregate(y="mean(y)", groupby=["x"])
    detail_panel = layered.encode(detail="category:N")

    spec = alt.vconcat(mean_panel, detail_panel).add_params(hover).to_dict()
    line_names = [panel["layer"][0]["name"] for panel in spec["vconcat"]]
    param_views = spec["params"][0]["views"]

    assert param_views == line_names
