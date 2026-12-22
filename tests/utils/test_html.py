import json

import pytest

from altair.utils.html import _json_for_script, spec_to_html


@pytest.fixture
def spec():
    return {
        "data": {"url": "data.json"},
        "mark": {"type": "point"},
        "encoding": {
            "x": {"field": "x", "type": "quantitative"},
            "y": {"field": "y", "type": "quantitative"},
        },
    }


@pytest.mark.parametrize("requirejs", [True, False])
@pytest.mark.parametrize("fullhtml", [True, False])
def test_spec_to_html(requirejs, fullhtml, spec):
    # We can't test that the html actually renders, but we'll test aspects of
    # it to make certain that the keywords are respected.
    vegaembed_version = "3.12"
    vegalite_version = "3.0"
    vega_version = "4.0"

    html = spec_to_html(
        spec,
        mode="vega-lite",
        requirejs=requirejs,
        fullhtml=fullhtml,
        vegalite_version=vegalite_version,
        vegaembed_version=vegaembed_version,
        vega_version=vega_version,
    )
    html = html.strip()

    if fullhtml:
        assert html.startswith("<!DOCTYPE html>")
        assert html.endswith("</html>")
    else:
        assert html.startswith("<style>")
        assert html.endswith("</script>")

    if requirejs:
        assert "require(" in html
    else:
        assert "require(" not in html

    assert f"vega-lite@{vegalite_version}" in html
    assert f"vega@{vega_version}" in html
    assert f"vega-embed@{vegaembed_version}" in html


def test_spec_to_html_olli(spec):
    html = spec_to_html(
        spec,
        mode="vega-lite",
        vegalite_version="6.0",
        vegaembed_version="7",
        vega_version="6",
        template="olli",
    )

    assert "olli@3" in html
    assert "+esm" in html
    assert "styles.css" in html
    assert "olliVis" in html
    assert "connectOlliToVegaLite" in html
    assert "withExternalStateParam" in html
    assert "looksLikeFips" in html
    assert "enrichWithUSGeo" in html
    assert "olli-adapters@" not in html


@pytest.mark.parametrize("template", ["standard", "universal", "olli", "inline"])
def test_spec_to_html_escapes_script_breakout(template):
    # Data values and titles may come from a dataset the person exporting
    # the chart did not write. A literal "</script>" in one must not end
    # the script element the spec is embedded in.
    payload = "</script><script>alert(document.domain)</script>"
    spec = {
        "data": {"values": [{"x": 1, "label": payload}]},
        "mark": "point",
        "title": f"A & B {payload}",
    }
    html = spec_to_html(
        spec,
        mode="vega-lite",
        vega_version="6",
        vegalite_version="6",
        vegaembed_version="7",
        template=template,
        embed_options={"mode": "vega-lite", "downloadFileName": payload},
    )

    assert payload not in html
    assert "\\u003c/script\\u003e" in html
    # The escapes are JSON unicode escapes, so the spec a browser parses
    # still holds the original strings.
    assert json.loads(_json_for_script(spec)) == spec
    assert json.loads(_json_for_script(spec, ensure_ascii=False)) == spec
