## Workflow

How work starts — entry points, understanding, plan — is `pre-code-workflow.md`.
When a bead is due, its size and statuses are `beads-workflow.md`; the
implementer's steps are `.claude/executor.md`. Here is the dispatch itself:

```bash
bd create "Task" -d "Details"                    # never a vague description
bd comments add {ID} "INVESTIGATION: root cause at file:line, fix is ..."
```

The investigation comment is the point: the implementer starts from what you
already found instead of rediscovering it.

**The brief** goes to a `general-purpose` agent (the Agent tool):
`BEAD_ID: {id}`, a few lines of summary, the absolute path of its worktree
(`<project>/.worktrees/bd-{id}`), "push the branch, do not open a PR" (the
report check needs the pushed branch), and the report: the format from
`.claude/executor.md`, at most 5 lines after it. No more than 3–4
code-writing agents at a time.

**Epic** — `bd ready`, then dispatch the unblocked children; repeat as they
land; `bd close {EPIC_ID}` when all are merged.

**Review** — after `AWAITING REVIEW` the branch goes to the `code-reviewer`
agent. Fixes after a review go to a fresh implementer with a short brief: what is
done, the open R-findings, the branch and worktree — not SendMessage to the
same agent, whose context grows with each round. After 2–3 rounds the final
pass goes to a fresh reviewer too.

**Stay out of worktrees.** Do not `cd` into `.worktrees/` or read or edit
files there — `git -C <worktree> ...`, `git show <branch>:<file>`. A file
read there loads that copy's rules all over again (20–100 thousand
characters), and a shell left inside keeps the folder from being removed.

**Merge and close** — merging the PR and closing the bead are two separate
commands, never chained: close only after the merge has gone through.

## Bug Fixes & Follow-Up

Closed beads stay closed. For follow-up:

```bash
bd create "Fix: [desc]" -d "Follow-up to {OLD_ID}: [details]"
bd dep relate {NEW_ID} {OLD_ID}
```
