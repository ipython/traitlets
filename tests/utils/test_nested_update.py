from __future__ import annotations

from traitlets.utils.nested_update import nested_update


def test_nested_update_flat() -> None:
    assert nested_update({"a": 1, "b": 2}, {"b": 3, "c": 4}) == {"a": 1, "b": 3, "c": 4}


def test_nested_update_recursive() -> None:
    assert nested_update(
        {"x": {"a": 1, "b": 2}, "y": 5, "z": 6},
        {"x": {"b": 3, "c": 4}, "z": 7, "0": 8},
    ) == {"x": {"a": 1, "b": 3, "c": 4}, "y": 5, "z": 7, "0": 8}


def test_nested_update_replaces_dict_with_non_dict() -> None:
    target: dict[str, object] = {"x": {"a": 1}, "y": {"b": 2}}
    result = nested_update(target, {"x": 42, "y": None})
    assert result is target
    assert result == {"x": 42, "y": None}


def test_nested_update_replaces_non_dict_with_dict() -> None:
    target: dict[str, object] = {"x": 1}
    result = nested_update(target, {"x": {"a": 2}})
    assert result is target
    assert result == {"x": {"a": 2}}
