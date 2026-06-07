"""Tests for agent-subtask-manager."""

from __future__ import annotations

import pytest

from agent_subtask_manager import (
    DuplicateTaskError,
    SubtaskManager,
    Task,
    TaskNotFoundError,
    TaskStatus,
)

# ---------------------------------------------------------------------------
# TaskStatus
# ---------------------------------------------------------------------------


def test_task_status_values():
    assert TaskStatus.PENDING.value == "pending"
    assert TaskStatus.RUNNING.value == "running"
    assert TaskStatus.DONE.value == "done"
    assert TaskStatus.FAILED.value == "failed"
    assert TaskStatus.SKIPPED.value == "skipped"


def test_task_status_is_str():
    assert isinstance(TaskStatus.DONE, str)


# ---------------------------------------------------------------------------
# Task dataclass
# ---------------------------------------------------------------------------


def test_task_defaults():
    t = Task(task_id="t1", name="Do thing")
    assert t.parent_id is None
    assert t.status == TaskStatus.PENDING
    assert t.metadata == {}


def test_task_is_complete_done():
    t = Task(task_id="t1", name="x", status=TaskStatus.DONE)
    assert t.is_complete


def test_task_is_complete_skipped():
    t = Task(task_id="t1", name="x", status=TaskStatus.SKIPPED)
    assert t.is_complete


def test_task_not_complete_pending():
    t = Task(task_id="t1", name="x", status=TaskStatus.PENDING)
    assert not t.is_complete


def test_task_not_complete_running():
    t = Task(task_id="t1", name="x", status=TaskStatus.RUNNING)
    assert not t.is_complete


def test_task_to_dict():
    t = Task(task_id="t1", name="Hello", parent_id="p1", metadata={"k": "v"})
    d = t.to_dict()
    assert d["task_id"] == "t1"
    assert d["name"] == "Hello"
    assert d["parent_id"] == "p1"
    assert d["status"] == "pending"
    assert d["metadata"] == {"k": "v"}


def test_task_from_dict_round_trip():
    t = Task(
        task_id="abc",
        name="Test",
        parent_id="root",
        status=TaskStatus.RUNNING,
        metadata={"x": 1},
    )
    restored = Task.from_dict(t.to_dict())
    assert restored.task_id == t.task_id
    assert restored.name == t.name
    assert restored.parent_id == t.parent_id
    assert restored.status == t.status
    assert restored.metadata == t.metadata


def test_task_from_dict_unknown_status():
    t = Task.from_dict({"task_id": "x", "status": "mystery"})
    assert t.status == TaskStatus.PENDING


def test_task_repr():
    t = Task(task_id="t1", name="Hi", status=TaskStatus.DONE)
    r = repr(t)
    assert "t1" in r
    assert "done" in r


# ---------------------------------------------------------------------------
# SubtaskManager — add
# ---------------------------------------------------------------------------


def test_add_root_task():
    mgr = SubtaskManager()
    task = mgr.add("t1", "Root")
    assert task.task_id == "t1"
    assert "t1" in mgr


def test_add_child_task():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    child = mgr.add("child", "Child", parent_id="root")
    assert child.parent_id == "root"


def test_add_duplicate_raises():
    mgr = SubtaskManager()
    mgr.add("t1", "A")
    with pytest.raises(DuplicateTaskError) as exc_info:
        mgr.add("t1", "B")
    assert exc_info.value.task_id == "t1"


def test_add_unknown_parent_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.add("child", "C", parent_id="nope")


def test_add_with_metadata():
    mgr = SubtaskManager()
    task = mgr.add("t1", "X", metadata={"priority": "high"})
    assert task.metadata == {"priority": "high"}


def test_len():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    assert len(mgr) == 2


# ---------------------------------------------------------------------------
# SubtaskManager — update_status
# ---------------------------------------------------------------------------


def test_update_status():
    mgr = SubtaskManager()
    mgr.add("t1", "Task")
    task = mgr.update_status("t1", TaskStatus.DONE)
    assert task.status == TaskStatus.DONE


def test_update_status_missing_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.update_status("nope", TaskStatus.DONE)


# ---------------------------------------------------------------------------
# SubtaskManager — remove / clear
# ---------------------------------------------------------------------------


def test_remove_task():
    mgr = SubtaskManager()
    mgr.add("t1", "Task")
    mgr.remove("t1")
    assert "t1" not in mgr
    assert len(mgr) == 0


def test_remove_cascades_to_descendants():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "Child 1", parent_id="root")
    mgr.add("c2", "Child 2", parent_id="root")
    mgr.add("gc1", "GrandChild", parent_id="c1")
    mgr.remove("root")
    assert len(mgr) == 0


def test_remove_child_only():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "Child", parent_id="root")
    mgr.remove("c1")
    assert "root" in mgr
    assert "c1" not in mgr


def test_remove_missing_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.remove("nope")


def test_clear():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    mgr.clear()
    assert len(mgr) == 0


# ---------------------------------------------------------------------------
# SubtaskManager — get / root_tasks / children / ancestors / descendants
# ---------------------------------------------------------------------------


def test_get_existing():
    mgr = SubtaskManager()
    mgr.add("t1", "Task")
    assert mgr.get("t1") is not None


def test_get_missing():
    mgr = SubtaskManager()
    assert mgr.get("nope") is None


def test_root_tasks():
    mgr = SubtaskManager()
    mgr.add("r1", "Root 1")
    mgr.add("r2", "Root 2")
    mgr.add("c1", "Child", parent_id="r1")
    roots = mgr.root_tasks()
    assert [t.task_id for t in roots] == ["r1", "r2"]


def test_children():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.add("c2", "C2", parent_id="root")
    kids = mgr.children("root")
    assert [t.task_id for t in kids] == ["c1", "c2"]


def test_children_empty():
    mgr = SubtaskManager()
    mgr.add("leaf", "Leaf")
    assert mgr.children("leaf") == []


def test_children_unknown_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.children("nope")


def test_ancestors_root_has_none():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    assert mgr.ancestors("root") == []


def test_ancestors_three_levels():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("mid", "Mid", parent_id="root")
    mgr.add("leaf", "Leaf", parent_id="mid")
    ancestors = mgr.ancestors("leaf")
    assert [t.task_id for t in ancestors] == ["root", "mid"]


def test_descendants_leaf():
    mgr = SubtaskManager()
    mgr.add("leaf", "Leaf")
    assert mgr.descendants("leaf") == []


def test_descendants_bfs_order():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.add("c2", "C2", parent_id="root")
    mgr.add("gc1", "GC1", parent_id="c1")
    desc = [t.task_id for t in mgr.descendants("root")]
    # BFS: children before grandchildren
    assert desc.index("c1") < desc.index("gc1")
    assert desc.index("c2") < desc.index("gc1")


def test_all_tasks_insertion_order():
    mgr = SubtaskManager()
    mgr.add("z", "Z")
    mgr.add("a", "A")
    mgr.add("m", "M")
    assert [t.task_id for t in mgr.all_tasks()] == ["z", "a", "m"]


# ---------------------------------------------------------------------------
# SubtaskManager — is_complete / completion_ratio
# ---------------------------------------------------------------------------


def test_is_complete_leaf_done():
    mgr = SubtaskManager()
    mgr.add("t1", "Task")
    mgr.update_status("t1", TaskStatus.DONE)
    assert mgr.is_complete("t1")


def test_is_complete_leaf_pending():
    mgr = SubtaskManager()
    mgr.add("t1", "Task")
    assert not mgr.is_complete("t1")


def test_is_complete_parent_with_all_done_children():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.add("c2", "C2", parent_id="root")
    mgr.update_status("root", TaskStatus.DONE)
    mgr.update_status("c1", TaskStatus.DONE)
    mgr.update_status("c2", TaskStatus.SKIPPED)
    assert mgr.is_complete("root")


def test_is_complete_parent_with_pending_child():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.update_status("root", TaskStatus.DONE)
    assert not mgr.is_complete("root")  # c1 still pending


def test_completion_ratio_empty():
    mgr = SubtaskManager()
    assert mgr.completion_ratio() == 1.0


def test_completion_ratio_all_pending():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    assert mgr.completion_ratio() == 0.0


def test_completion_ratio_half():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    mgr.update_status("a", TaskStatus.DONE)
    assert mgr.completion_ratio() == pytest.approx(0.5)


def test_completion_ratio_subtree():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.add("c2", "C2", parent_id="root")
    mgr.add("other", "Other")
    mgr.update_status("root", TaskStatus.DONE)
    mgr.update_status("c1", TaskStatus.DONE)
    mgr.update_status("c2", TaskStatus.DONE)
    # subtree ratio = 3/3 = 1.0 even though "other" is pending
    assert mgr.completion_ratio("root") == pytest.approx(1.0)


def test_completion_ratio_skipped_counts_as_complete():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.update_status("a", TaskStatus.SKIPPED)
    assert mgr.completion_ratio() == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# SubtaskManager — pending / failed / running
# ---------------------------------------------------------------------------


def test_pending_tasks():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    mgr.update_status("a", TaskStatus.DONE)
    pending = mgr.pending_tasks()
    assert len(pending) == 1
    assert pending[0].task_id == "b"


def test_failed_tasks():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.add("b", "B")
    mgr.update_status("b", TaskStatus.FAILED)
    assert len(mgr.failed_tasks()) == 1


def test_running_tasks():
    mgr = SubtaskManager()
    mgr.add("a", "A")
    mgr.update_status("a", TaskStatus.RUNNING)
    assert len(mgr.running_tasks()) == 1


def test_pending_tasks_scoped_to_subtree():
    mgr = SubtaskManager()
    mgr.add("root", "Root")
    mgr.add("c1", "C1", parent_id="root")
    mgr.add("other", "Other")  # outside subtree
    pending = mgr.pending_tasks("root")
    assert all(t.task_id in {"root", "c1"} for t in pending)
    assert "other" not in [t.task_id for t in pending]


# ---------------------------------------------------------------------------
# SubtaskManager — serialisation
# ---------------------------------------------------------------------------


def test_round_trip():
    mgr = SubtaskManager()
    mgr.add("root", "Root task", metadata={"priority": "high"})
    mgr.add("c1", "Child 1", parent_id="root")
    mgr.update_status("c1", TaskStatus.DONE)

    restored = SubtaskManager.from_dict(mgr.to_dict())
    assert len(restored) == 2
    assert restored.get("c1").status == TaskStatus.DONE  # type: ignore[union-attr]
    assert restored.get("root").metadata == {"priority": "high"}  # type: ignore[union-attr]


def test_repr():
    mgr = SubtaskManager()
    mgr.add("t1", "T")
    assert "SubtaskManager" in repr(mgr)
    assert "1" in repr(mgr)


def test_from_dict_unknown_parent_reset_to_root():
    # A task referencing a parent that never appears is demoted to a root task
    # instead of producing a dangling reference.
    data = {
        "tasks": [
            {"task_id": "orphan", "name": "Orphan", "parent_id": "ghost"},
        ]
    }
    mgr = SubtaskManager.from_dict(data)
    assert mgr.get("orphan").parent_id is None  # type: ignore[union-attr]
    assert [t.task_id for t in mgr.root_tasks()] == ["orphan"]


def test_from_dict_forward_parent_reference_reset_to_root():
    # Child listed before its parent: parent isn't known yet, so child becomes
    # a root (no cycles, no dangling references).
    data = {
        "tasks": [
            {"task_id": "child", "name": "Child", "parent_id": "parent"},
            {"task_id": "parent", "name": "Parent"},
        ]
    }
    mgr = SubtaskManager.from_dict(data)
    assert mgr.get("child").parent_id is None  # type: ignore[union-attr]
    assert mgr.get("parent").parent_id is None  # type: ignore[union-attr]


def test_from_dict_preserves_order():
    data = {
        "tasks": [
            {"task_id": "b", "name": "B"},
            {"task_id": "a", "name": "A"},
            {"task_id": "c", "name": "C"},
        ]
    }
    mgr = SubtaskManager.from_dict(data)
    assert [t.task_id for t in mgr.all_tasks()] == ["b", "a", "c"]


def test_completion_ratio_unknown_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.completion_ratio("nope")


def test_is_complete_unknown_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.is_complete("nope")


def test_status_tasks_unknown_parent_raises():
    mgr = SubtaskManager()
    with pytest.raises(TaskNotFoundError):
        mgr.pending_tasks("nope")
    with pytest.raises(TaskNotFoundError):
        mgr.failed_tasks("nope")
    with pytest.raises(TaskNotFoundError):
        mgr.running_tasks("nope")


def test_contains_non_string_returns_false():
    mgr = SubtaskManager()
    mgr.add("t1", "T")
    assert 123 not in mgr
    assert None not in mgr
