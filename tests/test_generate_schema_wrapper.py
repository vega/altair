from __future__ import annotations

from tools.generate_schema_wrapper import toposort


def test_toposort_parents_before_children() -> None:
    graph = {
        "GrandParent": ["Parent"],
        "Parent": ["Child"],
        "Child": [],
        "Unrelated": [],
    }
    order = toposort(graph)
    assert set(order) == set(graph)
    assert order.index("GrandParent") < order.index("Parent")
    assert order.index("Parent") < order.index("Child")


def test_toposort_includes_nodes_only_seen_as_children() -> None:
    order = toposort({"Parent": ["Child"]})
    assert order.index("Parent") < order.index("Child")
