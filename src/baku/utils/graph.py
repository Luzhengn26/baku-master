# Python Standard Library
from collections import defaultdict

# Baku Dependencies
from baku import exceptions


def reverse_directed_graph(graph: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
    """Reverse direction of directed graph."""
    if graph == []:
        return []

    if len(graph) == 1:
        return graph

    reversed: defaultdict[str, list[str]] = defaultdict(list)

    for node in graph:
        for dependency in node[1]:
            if node[0] not in reversed.keys():
                reversed[node[0]]
            reversed[dependency].append(node[0])
        else:
            reversed[node[0]]

    # convert back into list of tuples
    return list(dict(reversed).items())


def sort_directed_graph(graph: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
    """Apply topological sort to a directed graph."""
    sorted = []
    unsorted = dict(graph.copy())
    while unsorted:
        acyclic = False
        for node, edges in list(unsorted.items()):
            for edge in edges:
                if edge in unsorted:
                    break
            else:
                acyclic = True
                del unsorted[node]
                sorted.append((node, edges))
        if not acyclic:
            raise exceptions.CyclicDependencyError("Graph is cyclic")
    return sorted
