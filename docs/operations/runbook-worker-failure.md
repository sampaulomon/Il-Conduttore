# Runbook: worker failure recovery (INT-613, #127)

Principle: completed results are durable before the worker is
considered finished. A terminated worker must not corrupt, duplicate
or resurrect completed work.

## Steps

1. Snapshot: record the set of completed task ids and their result
   digests before killing a worker.
2. Terminate the worker mid-task (SIGKILL, not a graceful stop).
3. Restart/re-dispatch: the interrupted task is re-run from its
   last durable checkpoint; completed tasks are not re-run.
4. Verify: re-list completed tasks and compare digests to the
   snapshot — identical set, identical digests, no duplicates.
5. Confirm the interrupted task reaches exactly one terminal state.

## Pass criteria

Completed results byte-identical after worker termination, and the
interrupted task recovered exactly once. Record digests compared and
the exercise result on #127.
