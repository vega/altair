from contextlib import contextmanager
from typing import Any
from unittest.mock import patch

import jsonschema
import pytest

import altair.vegalite.v6 as alt
from altair.utils.display import Displayable
from altair.vegalite.v6.display import vegalite as display_vegalite


@contextmanager
def check_render_options(**options):
    """Asserts that alt.renderers.options are equivalent to the given options in the IPython.display.display call."""
    import IPython.display

    def check_options(obj):
        assert alt.renderers.options == options

    _display = IPython.display.display
    IPython.display.display = check_options  # ty: ignore
    try:
        yield
    finally:
        IPython.display.display = _display


def test_check_renderer_options():
    # this test should pass
    with check_render_options():
        from IPython.display import display

        display(None)

    # check that an error is appropriately raised if the test fails
    with pytest.raises(AssertionError), check_render_options(foo="bar"):  # noqa: PT012
        from IPython.display import display

        display(None)


def test_display_options():
    chart = alt.Chart("data.csv").mark_point().encode(x="foo:Q")

    # check that there are no options by default
    with check_render_options():
        chart.display()

    # check that display options are passed
    with check_render_options(embed_options={"tooltip": False, "renderer": "canvas"}):
        chart.display("canvas", tooltip=False)

    # check that above options do not persist
    with check_render_options():
        chart.display()

    # check that display options augment rather than overwrite pre-set options
    with alt.renderers.enable(embed_options={"tooltip": True, "renderer": "svg"}):
        with check_render_options(embed_options={"tooltip": True, "renderer": "svg"}):
            chart.display()

        with check_render_options(
            embed_options={"tooltip": True, "renderer": "canvas"}
        ):
            chart.display("canvas")

    # check that above options do not persist
    with check_render_options():
        chart.display()


def test_displayable_skips_validation_when_validate_false() -> None:
    spec: dict[str, Any] = {"mark": "point", "unknown_field": 1}
    obj_default = Displayable(spec)
    obj_explicit = Displayable(spec, validate=False)
    assert obj_default.validate is False
    assert obj_default.spec == spec
    assert obj_default._repr_mimebundle_() == {}
    assert obj_explicit.validate is False


def test_vegalite_validate_false_skips_schema_validation() -> None:
    invalid_spec: dict[str, Any] = {"mark": "point", "unknown_field": 1}
    with patch.object(
        alt.VegaLite, "_validate", autospec=True, side_effect=alt.VegaLite._validate
    ) as mock_validate:
        obj_default = alt.VegaLite(invalid_spec)
        obj_explicit = alt.VegaLite(invalid_spec, validate=False)
    mock_validate.assert_not_called()
    assert obj_default.validate is False
    assert obj_explicit.validate is False
    assert obj_explicit.spec == invalid_spec
    with alt.renderers.enable("json"):
        bundle = obj_explicit._repr_mimebundle_()
        assert isinstance(bundle, tuple)
        assert bundle[0]["application/json"] == invalid_spec

    # Explicit _validate() still validates even when constructed with validate=False.
    with pytest.raises(jsonschema.ValidationError):
        obj_explicit._validate()


def test_vegalite_validate_true_validates_schema() -> None:
    valid_spec: dict[str, Any] = {"data": {"values": [{"x": 1}]}, "mark": "point"}
    invalid_spec: dict[str, Any] = {"mark": "point", "unknown_field": 1}

    obj = alt.VegaLite(valid_spec, validate=True)
    assert obj.validate is True
    assert obj.spec == valid_spec

    with pytest.raises(jsonschema.ValidationError):
        alt.VegaLite(invalid_spec, validate=True)


def test_vegalite_function_respects_validate_flag() -> None:
    invalid_spec: dict[str, Any] = {"mark": "point", "unknown_field": 1}
    displayed: list[Any] = []

    with patch("IPython.display.display", side_effect=displayed.append):
        display_vegalite(invalid_spec, validate=False)

    assert len(displayed) == 1
    assert isinstance(displayed[0], alt.VegaLite)
    assert displayed[0].validate is False
    assert displayed[0].spec == invalid_spec

    with pytest.raises(jsonschema.ValidationError):
        display_vegalite(invalid_spec)

    with pytest.raises(jsonschema.ValidationError):
        display_vegalite(invalid_spec, validate=True)
