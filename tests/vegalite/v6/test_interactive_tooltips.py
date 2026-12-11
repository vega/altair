import pytest

import altair as alt


@pytest.mark.parametrize(
    "mark",
    ["point", alt.Mark("point"), alt.MarkDef(type="point", size=12), {"type": "point"}],
    ids=["string", "enum", "schema", "dict"],
)
def test_interactive_adds_default_tooltip(mark):
    chart = alt.Chart().properties(mark=mark)
    original = chart.to_dict()
    expected_mark = original["mark"]
    if isinstance(expected_mark, str):
        expected_mark = {"type": expected_mark}

    assert chart.interactive().to_dict()["mark"] == {**expected_mark, "tooltip": True}
    assert chart.interactive(tooltip=False).to_dict()["mark"] == original["mark"]
    assert chart.to_dict() == original


@pytest.mark.parametrize("tooltip", [False, None, "A tooltip", {"content": "data"}])
def test_interactive_preserves_mark_tooltip(tooltip):
    chart = alt.Chart().mark_point(tooltip=tooltip)
    original = chart.to_dict()
    assert chart.interactive().to_dict()["mark"] == original["mark"]
    assert chart.interactive(tooltip=False).to_dict()["mark"] == original["mark"]


@pytest.mark.parametrize("tooltip", [alt.Tooltip("label:N"), None])
def test_interactive_preserves_tooltip_encoding(tooltip):
    chart = (
        alt.Chart()
        .mark_point()
        .properties(encoding=alt.FacetedEncoding(tooltip=tooltip))
    )
    original = chart.to_dict()
    spec = chart.interactive().to_dict()
    assert spec["mark"] == original["mark"]
    assert spec["encoding"]["tooltip"] == original["encoding"]["tooltip"]


@pytest.mark.parametrize(
    "config",
    [
        alt.Config(mark=alt.MarkConfig(tooltip=False)),
        {"point": {"tooltip": {"content": "data"}}},
        {"style": {"point": {"tooltip": False}}},
        {"style": {"custom": {"tooltip": False}}},
    ],
    ids=["mark", "specific-mark", "default-style", "custom-style"],
)
def test_interactive_preserves_configured_tooltip(config):
    chart = alt.Chart().mark_point(style=["custom"]).properties(config=config)
    original = chart.to_dict()
    spec = chart.interactive().to_dict()
    assert spec["mark"] == original["mark"]
    assert spec["config"] == original["config"]


@pytest.mark.parametrize("mark", ["boxplot", "errorbar", "errorband"])
def test_interactive_skips_tooltip_for_composite_mark(mark):
    chart = alt.Chart().properties(mark=mark)
    assert chart.interactive().to_dict()["mark"] == chart.to_dict()["mark"]


def test_interactive_without_mark_does_not_mutate_undefined():
    undefined_attrs = vars(alt.Undefined).copy()
    chart = alt.Chart().interactive()
    assert chart.mark is alt.Undefined
    assert vars(alt.Undefined) == undefined_attrs
    spec = chart.mark_point().to_dict()
    assert spec["mark"] == alt.Chart().mark_point().to_dict()["mark"]
    assert spec["params"][0]["bind"] == "scales"


def test_interactive_default_tooltip_can_be_layered():
    chart = alt.Chart({"values": [{"a": 1}]}).encode(x="a:Q")
    layered = chart.mark_point().interactive() + chart.mark_rule()
    spec = layered.to_dict()
    assert spec["layer"][0]["mark"]["tooltip"] is True
