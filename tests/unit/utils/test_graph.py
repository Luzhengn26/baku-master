# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.utils.graph import reverse_directed_graph, sort_directed_graph


@pytest.mark.parametrize(
    "graph,expected",
    [
        # empty graph
        ([], []),
        # graph with only 1 node and no edges (depth 1)
        ([("A", [])], [("A", [])]),
        # graph with 2 nodes and no edges (depth 1), actually 2 graphs
        ([("A", []), ("B", [])], [("A", []), ("B", [])]),
        # graph with 4 nodes and depth 2
        (
            [("A", ["B", "C", "D"]), ("B", []), ("C", []), ("D", [])],
            [("A", []), ("B", ["A"]), ("C", ["A"]), ("D", ["A"])],
        ),
        (
            [("D", ["C"]), ("E", ["C"]), ("C", ["A", "B"]), ("A", []), ("B", [])],
            [("D", []), ("E", []), ("C", ["D", "E"]), ("A", ["C"]), ("B", ["C"])],
        ),
        (
            [("D", []), ("E", []), ("C", ["D", "E"]), ("A", ["C"]), ("B", ["C"])],
            [("D", ["C"]), ("E", ["C"]), ("C", ["A", "B"]), ("A", []), ("B", [])],
        ),
    ],
)
def test_reverse_directed_graph(graph, expected):
    reversed_graph = reverse_directed_graph(graph)

    assert sorted(reversed_graph) == sorted(expected)
    assert len(reversed_graph) == len(expected)


@pytest.mark.parametrize(
    "graph,expected",
    [
        # empty graph
        ([], []),
        # graph with only 1 node and no edges (depth 1)
        ([("A", [])], [("A", [])]),
        # graph with 4 nodes and depth 2
        (
            [("A", ["B", "C", "D"]), ("B", []), ("C", []), ("D", [])],
            [("B", []), ("C", []), ("D", []), ("A", ["B", "C", "D"])],
        ),
        # previously sorted graph
        (
            [("B", []), ("C", []), ("D", []), ("A", ["B", "C", "D"])],
            [("B", []), ("C", []), ("D", []), ("A", ["B", "C", "D"])],
        ),
        (
            [("D", ["C"]), ("E", ["C"]), ("C", ["A", "B"]), ("A", []), ("B", [])],
            [("A", []), ("B", []), ("C", ["A", "B"]), ("D", ["C"]), ("E", ["C"])],
        ),
    ],
)
def test_sort_directed_graph(graph, expected):
    sorted_graph = sort_directed_graph(graph)

    assert sorted_graph == expected


def test_cyclic_graph_exception():
    graph = [("A", ["B"]), ("B", ["A"])]

    with pytest.raises(exceptions.CyclicDependencyError):
        sort_directed_graph(graph)
