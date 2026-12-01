<!-- piece: intro -->
When a bead is due, its size and statuses are `beads-workflow.md`. Here is the
dispatch itself:
<!-- piece: dispatch -->
```bash
bd create "Task" -d "Details"                    # never a vague description
bd comments add {ID} "INVESTIGATION: root cause at file:line, fix is ..."
```
<!-- piece: task_key -->
BEAD_ID
<!-- piece: worktree -->
bd-{id}
<!-- piece: epic -->
**Epic** — `bd ready`, then dispatch the unblocked children; repeat as they
land; `bd close {EPIC_ID}` when all are merged.
<!-- piece: review_status -->
AWAITING REVIEW
<!-- piece: merge -->
When they ask you to, these
are two separate commands, never chained: close only after the merge has gone
through.
<!-- piece: followup -->
Closed beads stay closed. For follow-up:

```bash
bd create "Fix: [desc]" -d "Follow-up to {OLD_ID}: [details]"
bd dep relate {NEW_ID} {OLD_ID}
```
