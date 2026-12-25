"""View-name allocation and selection references in composed charts."""

import warnings

import pandas as pd
import pytest

import altair as alt


@pytest.fixture
def base():
    with alt.theme.enable("default"):
        yield (
            alt.Chart(
                pd.DataFrame(
                    {"x": [1, 2, 3], "y": [1, 4, 9], "category": ["a", "b", "c"]}
                )
            )
            .mark_point()
            .encode(x="x:Q", y="y:Q")
        )


def _panel(base, kind, name, selection=None):
    named = base.properties(name=name)
    chart = alt.layer(named.mark_line(), base) if kind == "layer" else named
    if selection is not None:
        chart = chart.add_params(selection)
    if kind == "facet":
        chart = chart.facet(column="category:N")
    return chart


def _units(spec):
    if "mark" in spec:
        yield spec
    else:
        for key in ("layer", "concat", "hconcat", "vconcat", "spec"):
            if key in spec:
                children = spec[key]
                for child in children if isinstance(children, list) else [children]:
                    yield from _units(child)


def _names(spec):
    return [unit["name"] for unit in _units(spec) if "name" in unit]


@pytest.mark.parametrize("concat", [alt.concat, alt.hconcat, alt.vconcat])
@pytest.mark.parametrize("kind", ["unit", "layer", "facet"])
@pytest.mark.parametrize("placement", ["none", "before", "after"])
def test_unique_explicit_names_are_preserved(base, concat, kind, placement):
    brush = alt.selection_point(fields=["x"])
    names = ["report_0", "view_0123456789abcdef_1"]
    panels = [
        _panel(base, kind, name, brush if placement == "before" else None)
        for name in names
    ]
    originals = [panel.to_dict() for panel in panels]

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        chart = concat(*panels)
        if placement == "after":
            chart = chart.add_params(brush)
        spec = chart.to_dict()
        assert alt.Chart.from_dict(spec).to_dict() == spec

    assert _names(spec) == names
    if placement != "none":
        assert spec["params"][0]["views"] == names
    assert [panel.to_dict() for panel in panels] == originals


@pytest.mark.parametrize("concat", [alt.concat, alt.hconcat, alt.vconcat])
@pytest.mark.parametrize("kind", ["unit", "layer", "facet"])
@pytest.mark.parametrize("base_name", ["report", "report_0"])
def test_replacements_avoid_reserved_names(base, concat, kind, base_name):
    brush = alt.selection_point(fields=["x"])
    panels = [
        _panel(base, kind, name, brush)
        for name in [base_name, base_name, f"{base_name}_0"]
    ]
    originals = [panel.to_dict() for panel in panels]

    with pytest.warns(UserWarning, match="Chart name") as caught:
        chart = concat(*panels)
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        spec = chart.to_dict()

    names = [f"{base_name}_1", f"{base_name}_2", f"{base_name}_0"]
    assert _names(spec) == names
    assert spec["params"][0]["views"] == names
    assert len(caught) == 1
    assert [panel.to_dict() for panel in panels] == originals


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("sales-panel", "sales_panel"),
        ("1panel", "_1panel"),
        ("sales📈panel", "sales__panel"),
    ],
)
def test_replacements_avoid_collisions_after_vegalite_normalization(
    base, first, second
):
    brush = alt.selection_point(fields=["x"])
    reserved = f"{second}_0"
    panels = [_panel(base, "facet", name, brush) for name in (first, second, reserved)]

    with pytest.warns(UserWarning, match="Chart name") as caught:
        spec = alt.vconcat(*panels).to_dict()

    names = [f"{first}_1", f"{second}_2", reserved]
    assert _names(spec) == names
    assert spec["params"][0]["views"] == names
    assert len(caught) == 2
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)


def test_unique_names_are_preserved_after_vegalite_normalization(base):
    names = ["sales-panel", "inventory_panel"]
    panels = [_panel(base, "facet", name) for name in names]
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        assert _names(alt.vconcat(*panels).to_dict()) == names


@pytest.mark.parametrize(
    ("name", "kwargs"),
    [
        ("concat_1_child", {}),
        ("dashboard_concat_1_child", {"name": "dashboard"}),
    ],
)
def test_implicit_facet_view_name_yields_to_explicit_name(base, name, kwargs):
    brush = alt.selection_point(fields=["x"])
    left = _panel(base, "facet", name, brush)
    right = base.facet(column="category:N")
    original = right.to_dict()

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        chart = alt.hconcat(left, right, **kwargs)
        spec = chart.to_dict()

    assert _names(spec) == [name, f"{name}_0"]
    assert spec["params"][0]["views"] == [name]
    assert right.to_dict() == original
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)


def test_implicit_view_name_replacements_avoid_reserved_names(base):
    left = base.properties(name="concat_1")
    reserved = base.properties(name="concat_1_0")
    spec = alt.hconcat(left, base, reserved).to_dict()

    assert _names(spec) == ["concat_1", "concat_1_1", "concat_1_0"]
    assert base.name is alt.Undefined
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)


@pytest.mark.parametrize("kind", ["layer", "tuple_layer", "facet"])
def test_dictionary_subspec_names_are_allocated_without_mutating_sources(base, kind):
    unit = {"mark": "point", "name": "report"}
    if kind == "facet":
        panel = alt.FacetSpec(facet={"field": "category", "type": "nominal"}, spec=unit)
    else:
        panel = alt.LayerSpec(layer=[unit] if kind == "layer" else (unit,))
    original = panel.to_dict()

    with pytest.warns(UserWarning, match="Chart name"):
        spec = alt.hconcat(panel, base.properties(name="report")).to_dict()

    assert _names(spec) == ["report_0", "report_1"]
    assert panel.to_dict() == original
    assert unit["name"] == "report"


@pytest.mark.parametrize("kind", ["unit", "layer", "facet"])
def test_collisions_without_parameters_are_disambiguated(base, kind):
    panel = _panel(base, kind, "report")
    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.vconcat(panel, panel)
    spec = chart.to_dict()
    assert _names(spec) == ["report_0", "report_1"]
    assert "params" not in spec


@pytest.mark.parametrize(
    "compose",
    [
        pytest.param(lambda unit, row: alt.hconcat(unit, unit), id="hconcat"),
        pytest.param(lambda unit, row: alt.vconcat(row, row), id="vconcat"),
        pytest.param(lambda unit, row: unit | unit, id="horizontal-operator"),
        pytest.param(lambda unit, row: unit & unit, id="vertical-operator"),
        pytest.param(lambda unit, row: unit + unit, id="layer-operator"),
        pytest.param(lambda unit, row: row | row, id="append-operator"),
    ],
)
def test_name_collision_warning_points_to_caller(base, compose):
    unit = base.properties(name="report")
    row = alt.hconcat(unit)
    with pytest.warns(UserWarning, match="Chart name") as caught:
        compose(unit, row)
    assert {(warning.filename, warning.lineno) for warning in caught} == {
        (__file__, compose.__code__.co_firstlineno)
    }


def test_recomposed_name_collision_warns_once_with_original_name(base):
    brush = alt.selection_point(name="brush", fields=["x"])
    unit = base.properties(name="dup")
    with pytest.warns(UserWarning, match="Chart name 'dup'"):
        row = alt.hconcat(unit.add_params(brush), unit)

    with pytest.warns(
        UserWarning, match="name collisions in the combined chart"
    ) as caught:
        spec = alt.vconcat(row, row).to_dict()

    assert len(caught) == 1
    assert str(caught[0].message).startswith(
        "Some subcharts originally named 'dup' were assigned new names ['dup_2', 'dup_3']"
    )
    assert _names(spec) == ["dup_0", "dup_1", "dup_2", "dup_3"]
    assert spec["params"][0]["views"] == ["dup_0", "dup_2"]


@pytest.mark.parametrize("kind", ["unit", "layer", "facet"])
def test_nested_names_keep_independent_selection_scopes(base, kind):
    first = alt.selection_point(name="first", fields=["x"])
    second = alt.selection_point(name="second", fields=["x"])
    top = alt.hconcat(
        _panel(base, kind, "shared", first), base.properties(name="top_other")
    )
    bottom = alt.hconcat(
        _panel(base, kind, "shared", second), base.properties(name="bottom_other")
    )
    originals = [top.to_dict(), bottom.to_dict()]

    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.vconcat(top, bottom)
    spec = chart.to_dict()
    assert _names(spec) == ["shared_0", "top_other", "shared_1", "bottom_other"]
    assert {param["name"]: param["views"] for param in spec["params"]} == {
        "first": ["shared_0"],
        "second": ["shared_1"],
    }
    assert [top.to_dict(), bottom.to_dict()] == originals
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)


@pytest.mark.parametrize("new_selection", [False, True])
def test_appending_a_panel_does_not_broaden_existing_selections(base, new_selection):
    brush = alt.selection_point(name="first", fields=["x"])
    original = alt.hconcat(
        base.properties(name="shared").add_params(brush), base.properties(name="other")
    )
    before = original.to_dict()
    appended = base.properties(name="shared")
    if new_selection:
        appended = appended.add_params(alt.selection_point(name="second", fields=["x"]))

    with pytest.warns(UserWarning, match="Chart name"):
        chart = original | appended
    spec = chart.to_dict()
    names = _names(spec)
    params = {param["name"]: param["views"] for param in spec["params"]}
    assert len(set(names)) == len(names)
    assert params["first"] == [names[0]]
    if new_selection:
        assert params["second"] == [names[2]]
    assert original.to_dict() == before


def test_generated_names_yield_to_explicit_names_without_warning(base):
    brush = alt.selection_point(fields=["x"])
    generated = alt.layer(base.add_params(brush), base.mark_line())
    old_name = generated.layer[0].name
    original = generated.to_dict()
    derived = generated.transform_filter("datum.x > 1").copy()

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        chart = alt.vconcat(derived, base.properties(name=old_name))
        spec = chart.to_dict()
    names = _names(spec)
    assert names[0] != old_name
    assert names[1] == old_name
    assert spec["params"][0]["views"] == [names[0]]
    assert generated.to_dict() == original


def test_explicitly_setting_a_generated_name_changes_its_provenance(base):
    brush = alt.selection_point(fields=["x"])
    generated = alt.hconcat(base.add_params(brush)).hconcat[0]
    explicit = generated.properties(name=generated.name)

    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.hconcat(explicit, explicit)
    assert _names(chart.to_dict()) == [f"{generated.name}_0", f"{generated.name}_1"]


def test_container_names_are_reserved_before_generating_replacements(base):
    row = alt.hconcat(base).properties(name="report_0")
    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.vconcat(
            base.properties(name="report"), base.properties(name="report"), row
        )
    spec = chart.to_dict()
    assert _names(spec) == ["report_1", "report_2"]
    assert spec["vconcat"][2]["name"] == "report_0"


@pytest.mark.parametrize("layered", [False, True])
def test_repeated_view_references_follow_renaming(base, layered):
    brush = alt.selection_point(fields=["x"])
    named = base.properties(name="report")
    panel = alt.layer(named, base.mark_line()) if layered else named
    panels = [
        (panel.properties(name=f"layer_{i}") if layered else panel)
        .add_params(brush)
        .repeat(column=["x", "y"])
        for i in range(2)
    ]

    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.vconcat(*panels)
    spec = chart.to_dict()
    expected = [
        f"child__column_{field}_report_{i}"
        if layered
        else f"report_{i}_child__column_{field}"
        for i in range(2)
        for field in ["x", "y"]
    ]
    assert spec["params"][0]["views"] == expected
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)


def test_colliding_layer_names_render_with_a_selection(base):
    named = base.properties(name="panel")
    brush = alt.selection_point(fields=["x"])
    with pytest.warns(UserWarning, match="Chart name"):
        chart = alt.layer(named.mark_line(), named).add_params(brush)
    spec = chart.to_dict()
    assert _names(spec) == ["panel_0", "panel_1"]
    assert spec["params"][0]["views"] == ["panel_0"]
    vlc = pytest.importorskip("vl_convert")
    vlc.vegalite_to_svg(spec)
