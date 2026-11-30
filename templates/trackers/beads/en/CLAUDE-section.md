## Workflow

**Beads = single source of truth.** Every task the user asked for goes into
beads, and so does anything found along the way that will not fit inside the
current work — a small finding gets fixed on the spot instead. Context gets
compacted — beads persist.

How work starts — entry points, understanding, plan — is `pre-code-workflow.md`.
Whether a plan becomes one bead or an epic, and how a task is run and closed, is
`beads-workflow.md`. What lives here is the dispatch itself:

```bash
bd create "Task" -d "Details"                    # never a vague description
bd comments add {ID} "INVESTIGATION: root cause at file:line, fix is ..."
Task(subagent_type="general-purpose", prompt="BEAD_ID: {id}\n\n{brief summary}")
```

The investigation comment is the point: the implementer starts from what you
already found instead of rediscovering it.

**Epic** — `bd ready`, then dispatch every unblocked child in parallel; repeat
as children land; `bd close {EPIC_ID}` when all are merged.

**Dispatch size** — one agent gets one reviewable piece. A task that spans a new
page, shared code, a conflict or merge flow and a mobile layout is an epic of
3–4 beads, one agent each — never one agent for all of it.

**Review rounds** — fixes after the first review go to a fresh agent with a
short brief: what is done, the open R-findings, the branch and worktree. Not
SendMessage to the same agent: its context only grows with each round. After
2–3 rounds the final pass goes to a fresh reviewer too.

**Quick fix** (<10 lines) — branch off main first
(`git checkout -b quick-fix-description`), implement, commit. Never on main.

## Bug Fixes & Follow-Up

Closed beads stay closed. For follow-up:

```bash
bd create "Fix: [desc]" -d "Follow-up to {OLD_ID}: [details]"
bd dep relate {NEW_ID} {OLD_ID}
```
