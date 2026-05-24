# agent-subtask-manager

Parent/child task hierarchy with status tracking and completion rollup.

Build a tree of named tasks, track their status at each level, and query how complete any subtree is — useful for structured planning loops in AI agents.

## Install

```bash
pip install agent-subtask-manager
```

## Quick start

```python
from agent_subtask_manager import SubtaskManager, TaskStatus

mgr = SubtaskManager()
mgr.add("plan",   "Research plan")
mgr.add("search", "Web search",    parent_id="plan")
mgr.add("scrape", "Scrape pages",  parent_id="plan")
mgr.add("write",  "Write report")

mgr.update_status("search", TaskStatus.DONE)
mgr.update_status("scrape", TaskStatus.DONE)

print(mgr.is_complete("plan"))       # False — plan itself still pending
mgr.update_status("plan", TaskStatus.DONE)
print(mgr.is_complete("plan"))       # True  — plan + all children done

print(mgr.completion_ratio())        # 0.75  — 3 of 4 tasks done
print(mgr.completion_ratio("plan"))  # 1.0   — plan subtree complete
```

## API

### `SubtaskManager`

| Method | Description |
|---|---|
| `add(task_id, name, *, parent_id, metadata)` | Add a task (raises `DuplicateTaskError`) |
| `update_status(task_id, status)` | Change task status |
| `remove(task_id)` | Remove task + all descendants |
| `clear()` | Remove all tasks |
| `get(task_id)` | Get `Task` or `None` |
| `root_tasks()` | Top-level tasks (no parent) |
| `children(parent_id)` | Direct children of a task |
| `ancestors(task_id)` | Chain from root to parent |
| `descendants(task_id)` | All descendants, BFS order |
| `all_tasks()` | All tasks, insertion order |
| `pending_tasks(parent_id=None)` | PENDING tasks in a subtree |
| `failed_tasks(parent_id=None)` | FAILED tasks in a subtree |
| `running_tasks(parent_id=None)` | RUNNING tasks in a subtree |
| `is_complete(task_id)` | Task + all descendants are DONE/SKIPPED |
| `completion_ratio(task_id=None)` | Fraction of (sub)tree that is done |
| `to_dict()` / `from_dict(data)` | Serialise/restore |

### `TaskStatus`

`PENDING` · `RUNNING` · `DONE` · `FAILED` · `SKIPPED`

DONE and SKIPPED both count as complete for `is_complete` and `completion_ratio`.

## License

MIT
