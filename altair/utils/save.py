from __future__ import annotations

import json
import pathlib
import warnings
from typing import IO, TYPE_CHECKING, Any, Literal

from altair.utils._vegafusion_data import VEGAFUSION_PREFIX, using_vegafusion
from altair.utils.deprecation import deprecated_warn
from altair.vegalite.v6.data import data_transformers

from .mimebundle import spec_to_mimebundle

if TYPE_CHECKING:
    from pathlib import Path


def write_file_or_filename(
    fp: str | Path | IO[Any],
    content: str | bytes,
    mode: str = "w",
    encoding: str | None = None,
) -> None:
    """Write content to fp, whether fp is a string, a pathlib Path or a file-like object."""
    if isinstance(fp, (str, pathlib.Path)):
        with pathlib.Path(fp).open(mode=mode, encoding=encoding) as f:
            f.write(content)
    else:
        fp.write(content)


def set_inspect_format_argument(
    format: str | None, fp: str | Path | IO[Any], inline: bool
) -> str:
    """Inspect the format argument in the save function."""
    if format is None:
        if isinstance(fp, (str, pathlib.Path)):
            format = pathlib.Path(fp).suffix.lstrip(".")
        else:
            msg = (
                "must specify file format: "
                "['png', 'svg', 'pdf', 'html', 'json', 'vega']"
            )
            raise ValueError(msg)

    if format != "html" and inline:
        warnings.warn("inline argument ignored for non HTML formats.", stacklevel=1)

    return format


def set_inspect_mode_argument(
    mode: Literal["vega-lite"] | None,
    embed_options: dict[str, Any],
    spec: dict[str, Any],
    vegalite_version: str | None,
) -> Literal["vega-lite"]:
    """Inspect the mode argument in the save function."""
    if mode is None:
        if "mode" in embed_options:
            mode = embed_options["mode"]
        elif "$schema" in spec:
            mode = spec["$schema"].split("/")[-2]
        else:
            mode = "vega-lite"

    if mode != "vega-lite":
        msg = f"mode must be 'vega-lite', not '{mode}'"
        raise ValueError(msg)

    if mode == "vega-lite" and vegalite_version is None:
        msg = "must specify vega-lite version"
        raise ValueError(msg)

    return mode


def _save_mimebundle_format(
    spec: dict[str, Any],
    format: Literal["html", "png", "svg", "pdf", "vega"],
    fp: str | Path | IO[Any],
    inner_mode: Literal["vega-lite"],
    vega_version: str | None,
    vegalite_version: str | None,
    vegaembed_version: str | None,
    embed_options: dict[str, Any] | None,
    json_kwds: dict[str, Any],
    encoding: str,
    scale_factor: float,
    engine: Literal["vl-convert"] | None,
    inline: bool,
    **kwargs: Any,
) -> None:
    """Save chart using spec_to_mimebundle for formats that require it."""
    if format == "html":
        if inline:
            kwargs["template"] = "inline"
        mb_result: dict[str, str] = spec_to_mimebundle(
            spec=spec,
            format=format,
            mode=inner_mode,
            vega_version=vega_version,
            vegalite_version=vegalite_version,
            vegaembed_version=vegaembed_version,
            embed_options=embed_options,
            json_kwds=json_kwds,
            **kwargs,
        )
        write_file_or_filename(fp, mb_result["text/html"], mode="w", encoding=encoding)
    elif format == "png":
        mb_result_png: tuple[dict[str, Any], dict[str, Any]] = spec_to_mimebundle(
            spec=spec,
            format=format,
            mode=inner_mode,
            vega_version=vega_version,
            vegalite_version=vegalite_version,
            vegaembed_version=vegaembed_version,
            embed_options=embed_options,
            scale_factor=scale_factor,
            engine=engine,
            **kwargs,
        )
        write_file_or_filename(fp, mb_result_png[0]["image/png"], mode="wb")
    elif format == "svg":
        mb_result = spec_to_mimebundle(
            spec=spec,
            format=format,
            mode=inner_mode,
            vega_version=vega_version,
            vegalite_version=vegalite_version,
            vegaembed_version=vegaembed_version,
            embed_options=embed_options,
            scale_factor=scale_factor,
            engine=engine,
            **kwargs,
        )
        write_file_or_filename(
            fp, mb_result["image/svg+xml"], mode="w", encoding=encoding
        )
    elif format == "pdf":
        mb_result = spec_to_mimebundle(
            spec=spec,
            format=format,
            mode=inner_mode,
            vega_version=vega_version,
            vegalite_version=vegalite_version,
            vegaembed_version=vegaembed_version,
            embed_options=embed_options,
            scale_factor=scale_factor,
            engine=engine,
            **kwargs,
        )
        write_file_or_filename(fp, mb_result["application/pdf"], mode="wb")
    else:  # vega
        mb_result = spec_to_mimebundle(
            spec=spec,
            format=format,
            mode=inner_mode,
            vega_version=vega_version,
            vegalite_version=vegalite_version,
            vegaembed_version=vegaembed_version,
            embed_options=embed_options,
            scale_factor=scale_factor,
            engine=engine,
            **kwargs,
        )
        json_spec = json.dumps(mb_result["application/vnd.vega.v6+json"], **json_kwds)
        write_file_or_filename(fp, json_spec, mode="w", encoding=encoding)


def save(
    chart,
    fp: str | Path | IO[Any],
    vega_version: str | None,
    vegaembed_version: str | None,
    format: Literal["json", "html", "png", "svg", "pdf", "vega"] | None = None,
    mode: Literal["vega-lite"] | None = None,
    vegalite_version: str | None = None,
    embed_options: dict[str, Any] | None = None,
    json_kwds: dict[str, Any] | None = None,
    scale_factor: float = 1,
    engine: Literal["vl-convert"] | None = None,
    inline: bool = False,
    *,
    override_data_transformer: bool = True,
    **kwargs,
) -> None:
    """
    Save a chart to file in a variety of formats.

    Supported formats are [json, html, png, svg, pdf, vega]

    Parameters
    ----------
    chart : alt.Chart
        the chart instance to save
    fp : string filename, pathlib.Path or file-like object
        file to which to write the chart.
    format : string (optional)
        the format to write: one of ['json', 'html', 'png', 'svg', 'pdf', 'vega'].
        If not specified, the format will be determined from the filename.
    mode : string (optional)
        Must be 'vega-lite'. If not specified, then infer the mode from
        the '$schema' property of the spec, or the ``opt`` dictionary.
        If it's not specified in either of those places, then use 'vega-lite'.
    vega_version : string (optional)
        For html output, the version of vega.js to use
    vegalite_version : string (optional)
        For html output, the version of vegalite.js to use
    vegaembed_version : string (optional)
        For html output, the version of vegaembed.js to use
    embed_options : dict (optional)
        The vegaEmbed options dictionary. Default is {}
        (See https://github.com/vega/vega-embed for details)
    json_kwds : dict (optional)
        Additional keyword arguments are passed to the output method
        associated with the specified format.
    scale_factor : float (optional)
        Multiplier for the rendered PNG's pixel dimensions.
    engine: string {'vl-convert'}
        the conversion engine to use for 'png', 'svg', 'pdf', and 'vega' formats
    inline: bool (optional)
        If False (default), the required JavaScript libraries are loaded
        from a CDN location in the resulting html file.
        If True, the required JavaScript libraries are inlined into the resulting
        html file so that it will work without an internet connection.
        The vl-convert-python package is required if True.
    override_data_transformer: bool (optional)
        If False, use the active data transformer and its settings.
        For image exports, keep the default if the transformer writes data to
        local files. The renderer may not load them, causing exported images to
        omit the chart data.
    **kwargs :
        additional kwargs passed to spec_to_mimebundle.
    """
    if _ := kwargs.pop("webdriver", None):
        deprecated_warn(
            "The webdriver argument is not relevant for the new vl-convert engine which replaced altair_saver. "
            "The argument will be removed in a future release.",
            version="5.0.0",
        )

    json_kwds = json_kwds or {}
    encoding = kwargs.get("encoding", "utf-8")
    format = set_inspect_format_argument(format, fp, inline)  # type: ignore

    def perform_save() -> None:
        spec = chart.to_dict(context={"pre_transform": False})

        inner_mode = set_inspect_mode_argument(
            mode, embed_options or {}, spec, vegalite_version
        )

        if format == "json":
            json_spec = json.dumps(spec, **json_kwds)
            if VEGAFUSION_PREFIX in json_spec:
                # Only this Python session can resolve the reference to the data.
                msg = (
                    'When the "vegafusion" data transformer is active, a chart '
                    "cannot be saved as Vega-Lite JSON.\n"
                    'Use `format="vega"` to save the compiled Vega specification, or '
                    "`override_data_transformer=True` to include the data."
                )
                raise ValueError(msg)
            write_file_or_filename(fp, json_spec, mode="w", encoding=encoding)
        elif format in {"html", "png", "svg", "pdf", "vega"}:
            _save_mimebundle_format(
                spec=spec,
                format=format,
                fp=fp,
                inner_mode=inner_mode,
                vega_version=vega_version,
                vegalite_version=vegalite_version,
                vegaembed_version=vegaembed_version,
                embed_options=embed_options,
                json_kwds=json_kwds,
                encoding=encoding,
                scale_factor=scale_factor,
                engine=engine,
                inline=inline,
                **kwargs,
            )
        else:
            msg = f"Unsupported format: '{format}'"
            raise ValueError(msg)

    if not override_data_transformer:
        perform_save()
    elif using_vegafusion() and format != "json":
        # When the vegafusion data transformer is enabled, transforms will be
        # evaluated during save and the resulting data will be included in the
        # vega specification that is saved.
        with data_transformers.disable_max_rows():
            perform_save()
    else:
        # Temporarily turn off any data transformers so that all data is inlined
        # when calling chart.to_dict. This is relevant for vl-convert which cannot access
        # local json files which could be created by a json data transformer. It also
        # keeps references to data that only VegaFusion can access out of json files.
        # Furthermore, we don't exit the with statement until this function completed
        # due to the issue described at https://github.com/vega/vl-convert/issues/31
        with data_transformers.enable("default"), data_transformers.disable_max_rows():
            perform_save()
