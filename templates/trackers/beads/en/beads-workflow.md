# Beads Workflow

## Beads = single source of truth. Nothing lives only in your head.

Context gets compacted. Sessions restart. Beads persist.

This rule is the workflow, not a bd tutorial — commands are in
`bd <cmd> --help`.

### When to create a bead

A bead is for what the user asked for, and for what will not fit inside the
current work. A bead costs: describe it, start it, create a worktree, open a
PR, wait for the merge, close it. For a three-line change that costs more than
the change itself.

Something you stumble on along the way has two outcomes, never a third.

**Fix it now, in the current branch**, when all of it holds:

- under 10 lines
- in a file you are already editing for the current bead
- one line in the commit message is enough for a reviewer to follow it

A fix unrelated to the current work goes in its own commit, so it stays visible
apart from the main change.

**Create a bead** when any of it holds:

- behaviour visible from the outside changes — that is a decision, not a fix
- database schema, a migration, a dependency, an external interface
- it needs tests of its own
- you would have to drop the current work to understand the cause

```bash
bd create "Fix: [what]" -d "[details]" --deps discovered-from:{CURRENT_BEAD}
```

The `discovered-from` link, not just words in the description, ties the
finding to the bead it came from, so findings can be listed by that bead.

Never leave it silent: either the change is in a commit, or there is a bead.

**Stop signal:** about to file a third incidental bead during one task — stop.
Two of the three were probably meant to be done on the spot.

**Not a bead:** a quick fix the user approved (<10 lines, on a branch off main
— `git checkout -b quick-fix-...`, never on main), and research or discussion
with no code changes planned.

### After planning — size check, then create beads

Plan finalized and confirmed, BEFORE implementation:

- >3 files OR >1 domain (DB + API, backend + frontend) → epic with children
  (`--type epic`, then children with `--parent` and `--deps`)
- "and then", "after that", multiple steps in the description → several beads
- >50 lines estimated → consider splitting
- Otherwise → one bead

Rule of thumb: 1 bead = 1 PR = 1 reviewable diff = 1 agent. A task with a new
page, shared code, a merge flow and a mobile layout is an epic of 3–4 beads,
never one agent for all of it. Then `bd list` to confirm the
plan now lives in beads and not just in context, and `bd ready` → dispatch.

### Status discipline

`open` → `in_progress` when work starts → comment `AWAITING REVIEW` when it is
submitted, **still `in_progress`** → the user closes it after merging the PR.

An epic goes `in_progress` with its first child and stays there until every
child is done. Never leave a bead `in_progress` across sessions without a reason.

## The executor's part

Start, work and the completion report of the agent writing the code are in
`.claude/executor.md`. A hook hands that file to the agent at start, so it is
not in the orchestrator's context.

## Banned

- Working directly on main branch
- Merging a bead's branch yourself (user merges via PR)
- Raw `git worktree add` — only `bd worktree create`
- Removing a worktree after the merge with the shell inside it, or on Windows
  before taking down its junctions with `cmd /c rmdir <link>` (else it deletes
  the main checkout's libraries). `bd worktree remove` does not work on Windows:
  `git worktree remove --force` + `git worktree prune`.
