from __future__ import annotations

import datetime as dt
import operator
from inspect import classify_class_attrs, getmembers, signature
from typing import TYPE_CHECKING, Any, TypeVar, cast

import numpy as np
import pytest
from jsonschema.exceptions import ValidationError

from altair import datum, expr, ExprRef, param
from altair.expr import _ExprMeta
from altair.expr.core import Expression, GetAttrExpression

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from inspect import _IntrospectableCallable

T = TypeVar("T")

# This maps vega expression function names to the Python name
VEGA_REMAP = {"if_": "if"}


def _is_property(obj: Any, /) -> bool:
    return isinstance(obj, property)


def _get_property_names(tp: type[Any], /) -> Iterator[str]:
    for nm, _ in getmembers(tp, _is_property):
        yield nm


def signature_n_params(
    obj: _IntrospectableCallable,
    /,
    *,
    exclude: Iterable[str] = frozenset(("cls", "self")),
) -> int:
    sig = signature(obj)
    return len(set(sig.parameters).difference(exclude))


def _iter_classmethod_specs(
    tp: type[T], /
) -> Iterator[tuple[str, Callable[..., Expression], int]]:
    for m in classify_class_attrs(tp):
        if m.kind == "class method" and m.defining_class is tp:
            name = m.name
            fn = cast("classmethod[T, ..., Expression]", m.object).__func__
            yield (VEGA_REMAP.get(name, name), fn.__get__(tp), signature_n_params(fn))


def test_unary_operations():
    OP_MAP = {"-": operator.neg, "+": operator.pos}
    for op, func in OP_MAP.items():
        z = func(datum.xxx)
        assert repr(z) == f"({op}datum.xxx)"


def test_binary_operations():
    OP_MAP = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv,
        "%": operator.mod,
        "===": operator.eq,
        "<": operator.lt,
        "<=": operator.le,
        ">": operator.gt,
        ">=": operator.ge,
        "!==": operator.ne,
        "&&": operator.and_,
        "||": operator.or_,
    }
    # When these are on the RHS, the opposite is evaluated instead.
    INEQ_REVERSE = {
        ">": "<",
        "<": ">",
        "<=": ">=",
        ">=": "<=",
        "===": "===",
        "!==": "!==",
    }
    for op, func in OP_MAP.items():
        z1 = func(datum.xxx, 2)
        assert repr(z1) == f"(datum.xxx {op} 2)"

        z2 = func(2, datum.xxx)
        if op in INEQ_REVERSE:
            assert repr(z2) == f"(datum.xxx {INEQ_REVERSE[op]} 2)"
        else:
            assert repr(z2) == f"(2 {op} datum.xxx)"

        z3 = func(datum.xxx, datum.yyy)
        assert repr(z3) == f"(datum.xxx {op} datum.yyy)"


def test_abs():
    z = abs(datum.xxx)
    assert repr(z) == "abs(datum.xxx)"


@pytest.mark.parametrize(
    ("veganame", "fn", "n_params"), tuple(_iter_classmethod_specs(expr))
)
def test_expr_methods(
    veganame: str, fn: Callable[..., Expression], n_params: int
) -> None:
    datum_names = [f"col_{n}" for n in range(n_params)]
    datum_args = ",".join(f"datum.{nm}" for nm in datum_names)

    fn_call = fn(*(GetAttrExpression("datum", nm) for nm in datum_names))
    assert repr(fn_call) == f"{veganame}({datum_args})"


@pytest.mark.parametrize("constname", tuple(_get_property_names(_ExprMeta)))
def test_expr_consts(constname: str):
    """Test all constants defined in expr.consts."""
    const = getattr(expr, constname)
    z = const * datum.xxx
    assert repr(z) == f"({constname} * datum.xxx)"


@pytest.mark.parametrize("constname", tuple(_get_property_names(_ExprMeta)))
def test_expr_consts_immutable(constname: str):
    """Ensure e.g `alt.expr.PI = 2` is prevented."""
    pattern = f"property {constname!r}.+has no setter"
    with pytest.raises(AttributeError, match=pattern):
        setattr(expr, constname, 2)


def test_json_reprs():
    """Test JSON representations of special values."""
    assert repr(datum.xxx == None) == "(datum.xxx === null)"  # noqa: E711
    assert repr(datum.xxx == False) == "(datum.xxx === false)"  # noqa: E712
    assert repr(datum.xxx == True) == "(datum.xxx === true)"  # noqa: E712
    assert repr(datum.xxx == np.int64(0)) == "(datum.xxx === 0)"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (np.True_, "true"),
        (np.False_, "false"),
        (float("nan"), "NaN"),
        (np.float64("nan"), "NaN"),
        (float("inf"), "(1/0)"),
        (float("-inf"), "(-1/0)"),
        (np.float64("inf"), "(1/0)"),
        (np.longdouble(1), "1.0"),
        (np.longdouble("nan"), "NaN"),
        (np.longdouble("-inf"), "(-1/0)"),
    ],
)
def test_json_reprs_numpy_bool_and_nonfinite(value: Any, expected: str) -> None:
    assert repr(expr.if_(datum.xxx, value, 0)) == f"if(datum.xxx,{expected},0)"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ([0, float("nan")], "[0, NaN]"),
        ([float("-inf"), float("inf")], "[(-1/0), (1/0)]"),
        ((np.float64("nan"), 1), "[NaN, 1]"),
        ([True, None, datum.yyy], "[true, null, datum.yyy]"),
        ([[0, float("nan")]], "[[0, NaN]]"),
        (["a", 1.5], "['a', 1.5]"),
        (
            [dt.date(2020, 1, 1), dt.date(2020, 2, 3)],
            "[datetime(2020,0,1), datetime(2020,1,3)]",
        ),
    ],
)
def test_json_reprs_list_elements(value: Any, expected: str) -> None:
    assert repr(expr.inrange(datum.xxx, value)) == f"inrange(datum.xxx,{expected})"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (np.array([0.5, np.nan]), "[0.5, NaN]"),
        (np.array([[0, 1], [2, np.nan]]), "[[0.0, 1.0], [2.0, NaN]]"),
        (np.array([True, False]), "[true, false]"),
    ],
)
def test_json_reprs_numpy_array(value: Any, expected: str) -> None:
    assert repr(expr.inrange(datum.xxx, value)) == f"inrange(datum.xxx,{expected})"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            list(np.array(["2020-01-01", "2020-01-03"], dtype="datetime64[ns]")),
            "[datetime(2020,0,1,0,0,0,0), datetime(2020,0,3,0,0,0,0)]",
        ),
        (
            [np.datetime64("2020-01-02T03:04:05.006007008", "ns")],
            "[datetime(2020,0,2,3,4,5,6)]",
        ),
        ([np.datetime64("2020-01-01", "D")], "[datetime(2020,0,1)]"),
    ],
)
def test_json_reprs_numpy_datetime64(value: Any, expected: str) -> None:
    assert repr(expr.inrange(datum.xxx, value)) == f"inrange(datum.xxx,{expected})"


@pytest.mark.parametrize("value", [np.timedelta64(1, "ns"), np.timedelta64(1, "D")])
def test_json_reprs_numpy_timedelta64_raises(value: Any) -> None:
    with pytest.raises(TypeError, match="duration"):
        repr(expr.inrange(datum.xxx, [value]))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            np.array(["2020-01-01", "2020-01-03"], dtype="datetime64[ns]"),
            "[datetime(2020,0,1,0,0,0,0), datetime(2020,0,3,0,0,0,0)]",
        ),
        (
            np.array(["2020-01-01", "2020-01-03"], dtype="datetime64[D]"),
            "[datetime(2020,0,1), datetime(2020,0,3)]",
        ),
        (
            np.array([["2020-01-01"], ["2020-01-03"]], dtype="datetime64[D]"),
            "[[datetime(2020,0,1)], [datetime(2020,0,3)]]",
        ),
        (
            np.array("2020-01-02T03:04:05.006007008", dtype="datetime64[ns]"),
            "datetime(2020,0,2,3,4,5,6)",
        ),
        (
            np.array(["NaT", "2020-01-01"], dtype="datetime64[ns]"),
            "[null, datetime(2020,0,1,0,0,0,0)]",
        ),
    ],
)
def test_json_reprs_numpy_datetime64_array(value: Any, expected: str) -> None:
    assert repr(expr.inrange(datum.xxx, value)) == f"inrange(datum.xxx,{expected})"


def test_json_reprs_numpy_datetime64_array_matches_list() -> None:
    arr = np.array(["2020-01-01", "NaT"], dtype="datetime64[ns]")
    assert repr(expr.inrange(datum.xxx, arr)) == repr(
        expr.inrange(datum.xxx, list(arr))
    )


@pytest.mark.parametrize(
    "value",
    [
        np.array([1, 2], dtype="timedelta64[ns]"),
        np.array([[1], [2]], dtype="timedelta64[D]"),
        np.array(1, dtype="timedelta64[ns]"),
    ],
)
def test_json_reprs_numpy_timedelta64_array_raises(value: Any) -> None:
    with pytest.raises(TypeError, match="duration"):
        repr(expr.inrange(datum.xxx, value))


def test_inrange_accepts_sequences_and_arrays() -> None:
    expected = "inrange(datum.xxx,[0, 1])"
    assert repr(expr.inrange(datum.xxx, [0, 1])) == expected
    assert repr(expr.inrange(datum.xxx, (0, 1))) == expected
    assert repr(expr.inrange(datum.xxx, np.array([0, 1]))) == expected


def test_to_dict():
    ex = datum.xxx * 2 > datum.yyy
    assert ex.to_dict() == repr(ex)


def test_copy():
    ex = datum.xxx * 2 > abs(datum.yyy)
    ex_copy = ex.copy()
    assert ex.to_dict() == ex_copy.to_dict()


def test_datum_getattr():
    x = datum["foo"]
    assert repr(x) == "datum['foo']"

    magic_attr = "__magic__"
    with pytest.raises(AttributeError):
        getattr(datum, magic_attr)


def test_datum_getitem_param():
    """datum[param] should use the bare signal name, not a quoted string."""
    p = param(name="xcol", value="Horsepower")
    assert repr(datum[p]) == "datum[xcol]"

    # String key should still be quoted (field name literal, not a signal)
    assert repr(datum["Horsepower"]) == "datum['Horsepower']"

    # Works inside a compound expression
    assert repr(datum[p] > 100) == "(datum[xcol] > 100)"


def test_expression_getitem():
    x = datum.foo[0]
    assert repr(x) == "datum.foo[0]"


def test_expression_function_expr():
    # test including an expr.<CONSTANT> should return an ExprRef
    er = expr(expr.PI * 2)
    assert isinstance(er, ExprRef)
    assert repr(er) == "ExprRef({\n  expr: (PI * 2)\n})"


def test_expression_function_string():
    # expr() can only work with str
    er = expr("2 * 2")
    assert isinstance(er, ExprRef)
    assert repr(er) == "ExprRef({\n  expr: '2 * 2'\n})"


def test_expression_function_nostring():
    # expr() can only work with str otherwise
    # should raise a SchemaValidationError
    with pytest.raises(ValidationError):
        expr(2 * 2)  # pyright: ignore  # ty: ignore

    with pytest.raises(ValidationError):
        expr(["foo", "bah"])  # pyright: ignore  # ty: ignore


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (dt.date(2000, 1, 1), "datetime(2000,0,1)"),
        (dt.datetime(2000, 1, 1), "datetime(2000,0,1,0,0,0,0)"),
        (dt.datetime(2001, 1, 1, 9, 30, 0, 2999), "datetime(2001,0,1,9,30,0,2)"),
        (
            dt.datetime(2003, 5, 1, 1, 30, tzinfo=dt.UTC),
            "utc(2003,4,1,1,30,0,0)",
        ),
    ],
    ids=["date", "datetime (no time)", "datetime (microseconds)", "datetime (UTC)"],
)
def test_expr_datetime(value: Any, expected: str) -> None:
    r_datum = datum.date >= value
    assert isinstance(r_datum, Expression)
    assert repr(r_datum) == f"(datum.date >= {expected})"


@pytest.mark.parametrize(
    "tzinfo",
    [
        dt.timezone(dt.timedelta(hours=2), "UTC+2"),
        dt.timezone(dt.timedelta(hours=1), "BST"),
        dt.timezone(dt.timedelta(hours=-7), "pdt"),
        dt.timezone(dt.timedelta(hours=-3), "BRT"),
        dt.timezone(dt.timedelta(hours=9), "UTC"),
        dt.timezone(dt.timedelta(minutes=60), "utc"),
    ],
)
def test_expr_datetime_unsupported_timezone(tzinfo: dt.timezone) -> None:
    datetime = dt.datetime(2003, 5, 1, 1, 30)

    result = datum.date == datetime
    assert repr(result) == "(datum.date === datetime(2003,4,1,1,30,0,0))"

    with pytest.raises(TypeError, match=r"Unsupported timezone.+\n.+UTC.+local"):
        datum.date == datetime.replace(tzinfo=tzinfo)  # noqa: B015
