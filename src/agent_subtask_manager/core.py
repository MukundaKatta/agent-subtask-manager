"""Parent/child task hierarchy with status tracking and completion rollup.

:class:`SubtaskManager` lets you build a tree of named tasks, track their
status, and query completion at any level of the hierarchy.

Example::

    from agent_subtask_manager import SubtaskManager, TaskStatus

    mgr = SubtaskManager()
    mgr.add("plan",    "Research plan")
    mgr.add("search",  "Web search",   parent_id="plan")
    mgr.add("scrape",  "Scrape pages", parent_id="plan")
    mgr.add("write",   "Write report")

    mgr.update_status("search", TaskStatus.DONE)
    mgr.update_status("scrape", TaskStatus.DONE)

    print(mgr.is_complete("plan"))        # False (plan itself still pending)
    mgr.update_status("plan", TaskStatus.DONE)
    print(mgr.is_complete("plan"))        # True  (plan and all children done)

    print(mgr.completion_ratio())         # 0.75  (3 of 4 tasks done)
    print(mgr.completion_ratio("plan"))   # 1.0   (plan subtree all done)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    """Status of a single task."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


# Tasks with these statuses count as "complete" for rollup purposes.
_COMPLETE_STATUSES = {TaskStatus.DONE, TaskStatus.SKIPPED}


class DuplicateTaskError(ValueError):
    """Raised when adding a task whose ID already exists."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        super().__init__(f"Task {task_id!r} already exists.")


class TaskNotFoundError(KeyError):
    """Raised when referencing a task ID that does not exist."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        super().__init__(f"Task {task_id!r} not found.")


@dataclass
class Task:
    """A single node in the task hierarchy.

    Attributes:
        task_id:   Unique identifier.
        name:      Human-readable label.
        parent_id: ID of the parent task, or ``None`` for root tasks.
        status:    Current :class:`TaskStatus`.
        metadata:  Arbitrary key/value data attached to the task.
    """

    task_id: str
    name: str
    parent_id: str | None = None
    status: TaskStatus = TaskStatus.PENDING
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_complete(self) -> bool:
        """``True`` if this task's status is DONE or SKIPPED."""
        return self.status in _COMPLETE_STATUSES

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable dict."""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "parent_id": self.parent_id,
            "status": self.status.value,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Task:
        """Reconstruct a :class:`Task` from a plain dict."""
        try:
            status = TaskStatus(data.get("status", TaskStatus.PENDING.value))
        except ValueError:
            status = TaskStatus.PENDING
        return cls(
            task_id=str(data["task_id"]),
            name=str(data.get("name", "")),
            parent_id=data.get("parent_id"),
            status=status,
            metadata=dict(data.get("metadata") or {}),
        )

    def __repr__(self) -> str:
        return (
            f"Task(id={self.task_id!r}, name={self.name!r},"
            f" status={self.status.value!r})"
        )


class SubtaskManager:
    """Manage a tree of tasks with parent/child relationships.

    Example::

        mgr = SubtaskManager()
        mgr.add("root", "Root task")
        mgr.add("child-a", "Child A", parent_id="root")
        mgr.add("child-b", "Child B", parent_id="root")
        mgr.update_status("root", TaskStatus.DONE)
        mgr.update_status("child-a", TaskStatus.DONE)
        # subtree = root + child-a + child-b; 2 of 3 done
        print(mgr.completion_ratio("root"))  # 0.6666666666666666
    """

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._order: list[str] = []  # insertion order

    # ------------------------------------------------------------------
    # Mutation
    # ------------------------------------------------------------------

    def add(
        self,
        task_id: str,
        name: str,
        *,
        parent_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Task:
        """Add a new task to the hierarchy.

        Args:
            task_id:   Unique identifier (must not exist).
            name:      Human-readable label.
            parent_id: Parent task ID.  Must already exist if supplied.
            metadata:  Optional key/value data.

        Returns:
            The newly created :class:`Task`.

        Raises:
            DuplicateTaskError: If *task_id* already exists.
            TaskNotFoundError:  If *parent_id* is given but not found.
        """
        if task_id in self._tasks:
            raise DuplicateTaskError(task_id)
        if parent_id is not None and parent_id not in self._tasks:
            raise TaskNotFoundError(parent_id)
        task = Task(
            task_id=task_id,
            name=name,
            parent_id=parent_id,
            metadata=dict(metadata or {}),
        )
        self._tasks[task_id] = task
        self._order.append(task_id)
        return task

    def update_status(self, task_id: str, status: TaskStatus) -> Task:
        """Update the status of a task.

        Args:
            task_id: ID of the task to update.
            status:  New :class:`TaskStatus`.

        Returns:
            The updated :class:`Task`.

        Raises:
            TaskNotFoundError: If *task_id* is not found.
        """
        task = self._get_or_raise(task_id)
        task.status = status
        return task

    def remove(self, task_id: str) -> None:
        """Remove a task and all its descendants.

        Args:
            task_id: Task to remove.

        Raises:
            TaskNotFoundError: If *task_id* is not found.
        """
        self._get_or_raise(task_id)
        # Collect task + all descendants via BFS
        to_remove: list[str] = []
        queue: deque[str] = deque([task_id])
        while queue:
            tid = queue.popleft()
            to_remove.append(tid)
            queue.extend(t.task_id for t in self._tasks.values() if t.parent_id == tid)
        for tid in to_remove:
            del self._tasks[tid]
            self._order.remove(tid)

    def clear(self) -> None:
        """Remove all tasks."""
        self._tasks.clear()
        self._order.clear()

    # ------------------------------------------------------------------
    # Queries — single task
    # ------------------------------------------------------------------

    def get(self, task_id: str) -> Task | None:
        """Return the :class:`Task` with *task_id*, or ``None``."""
        return self._tasks.get(task_id)

    def is_complete(self, task_id: str) -> bool:
        """Return ``True`` if *task_id* and all its descendants are complete.

        A task is complete when its status is DONE or SKIPPED.

        Raises:
            TaskNotFoundError: If *task_id* is not found.
        """
        root = self._get_or_raise(task_id)
        if not root.is_complete:
            return False
        return all(t.is_complete for t in self.descendants(task_id))

    # ------------------------------------------------------------------
    # Queries — tree traversal
    # ------------------------------------------------------------------

    def root_tasks(self) -> list[Task]:
        """Return top-level tasks (no parent) in insertion order."""
        return [t for t in self._iter_ordered() if t.parent_id is None]

    def children(self, parent_id: str) -> list[Task]:
        """Return direct children of *parent_id* in insertion order.

        Raises:
            TaskNotFoundError: If *parent_id* is not found.
        """
        self._get_or_raise(parent_id)
        return [t for t in self._iter_ordered() if t.parent_id == parent_id]

    def ancestors(self, task_id: str) -> list[Task]:
        """Return ancestors of *task_id* from root down (root-first).

        Raises:
            TaskNotFoundError: If *task_id* is not found.
        """
        task = self._get_or_raise(task_id)
        chain: list[Task] = []
        current = task
        while current.parent_id is not None:
            parent = self._tasks.get(current.parent_id)
            if parent is None:
                break
            chain.append(parent)
            current = parent
        chain.reverse()
        return chain

    def descendants(self, task_id: str) -> list[Task]:
        """Return all descendants of *task_id* in BFS order (children first).

        Raises:
            TaskNotFoundError: If *task_id* is not found.
        """
        self._get_or_raise(task_id)
        result: list[Task] = []
        queue: deque[str] = deque([task_id])
        while queue:
            tid = queue.popleft()
            for child in self.children(tid):
                result.append(child)
                queue.append(child.task_id)
        return result

    def all_tasks(self) -> list[Task]:
        """Return all tasks in insertion order."""
        return list(self._iter_ordered())

    def pending_tasks(self, parent_id: str | None = None) -> list[Task]:
        """Return PENDING tasks, optionally limited to a subtree."""
        return self._by_status(TaskStatus.PENDING, parent_id)

    def failed_tasks(self, parent_id: str | None = None) -> list[Task]:
        """Return FAILED tasks, optionally limited to a subtree."""
        return self._by_status(TaskStatus.FAILED, parent_id)

    def running_tasks(self, parent_id: str | None = None) -> list[Task]:
        """Return RUNNING tasks, optionally limited to a subtree."""
        return self._by_status(TaskStatus.RUNNING, parent_id)

    # ------------------------------------------------------------------
    # Aggregations
    # ------------------------------------------------------------------

    def completion_ratio(self, task_id: str | None = None) -> float:
        """Fraction of tasks that are DONE or SKIPPED.

        Args:
            task_id: If given, restrict to the subtree rooted at *task_id*.
                     Includes the root task itself.

        Returns:
            A float in [0.0, 1.0], or 1.0 if there are no tasks.

        Raises:
            TaskNotFoundError: If *task_id* is given but not found.
        """
        if task_id is not None:
            root = self._get_or_raise(task_id)
            tasks = [root, *self.descendants(task_id)]
        else:
            tasks = list(self._tasks.values())

        if not tasks:
            return 1.0
        done = sum(1 for t in tasks if t.is_complete)
        return done / len(tasks)

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialise the manager to a plain dict."""
        return {"tasks": [self._tasks[tid].to_dict() for tid in self._order]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SubtaskManager:
        """Reconstruct a :class:`SubtaskManager` from a plain dict."""
        mgr = cls()
        for task_data in data.get("tasks", []):
            task = Task.from_dict(task_data)
            # Skip invalid parent references silently
            if task.parent_id is not None and task.parent_id not in mgr._tasks:
                task = Task(
                    task_id=task.task_id,
                    name=task.name,
                    parent_id=None,
                    status=task.status,
                    metadata=task.metadata,
                )
            mgr._tasks[task.task_id] = task
            mgr._order.append(task.task_id)
        return mgr

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._tasks)

    def __contains__(self, task_id: object) -> bool:
        return task_id in self._tasks

    def __repr__(self) -> str:
        return f"SubtaskManager(tasks={len(self._tasks)})"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_or_raise(self, task_id: str) -> Task:
        task = self._tasks.get(task_id)
        if task is None:
            raise TaskNotFoundError(task_id)
        return task

    def _iter_ordered(self):  # type: ignore[return]
        for tid in self._order:
            yield self._tasks[tid]

    def _by_status(self, status: TaskStatus, parent_id: str | None) -> list[Task]:
        if parent_id is not None:
            root = self._get_or_raise(parent_id)
            pool = [root, *self.descendants(parent_id)]
        else:
            pool = list(self._tasks.values())
        return [t for t in pool if t.status == status]
