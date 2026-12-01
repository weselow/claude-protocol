# {{name}} Workflow

## {{name}} = single source of truth. Nothing lives only in your head.

Context gets compacted. Sessions restart. {{persist}}

{{about}}

{{field_values}}
### When to create {{a_task}}

{{A_task}} is for what the user asked for, and for what will not fit inside the
current work. {{A_task}} costs: describe it, start it, create a worktree, open a
PR, wait for the merge, close it. For a three-line change that costs more than
the change itself.

Something you stumble on along the way has two outcomes, never a third.

**Fix it now, in the current branch**, when all of it holds:

- under 10 lines
- in a file you are already editing for the current {{task}}
- one line in the commit message is enough for a reviewer to follow it

A fix unrelated to the current work goes in its own commit, so it stays visible
apart from the main change.

**Create {{a_task}}** when any of it holds:

- behaviour visible from the outside changes — that is a decision, not a fix
- database schema, a migration, a dependency, an external interface
- it needs tests of its own
- you would have to drop the current work to understand the cause

{{create_finding}}

Never leave it silent: either the change is in a commit, or there is {{a_task}}.

**Stop signal:** about to file a third incidental {{task}} during one task — stop.
Two of the three were probably meant to be done on the spot.

{{not_a_task}}

### After planning — size check, then create {{tasks}}

Plan finalized and confirmed, BEFORE implementation:

{{epic_children}}
- "and then", "after that", multiple steps in the description → several {{tasks}}
- >50 lines estimated → consider splitting
- Otherwise → one {{task}}

Rule of thumb: 1 {{task}} = 1 PR = 1 reviewable diff = 1 agent. A task with a new
page, shared code, a merge flow and a mobile layout is an epic of 3–4 {{tasks}},
never one agent for all of it.
{{plan_check}}

### Status discipline

{{statuses}}

{{comments_role}}
## The executor's part

Start, work and the completion report of the agent writing the code are in
`.claude/executor.md`. A hook hands that file to the agent at start, so it is
not in the orchestrator's context.

## Banned

- Working directly on main branch
- Merging {{a_task}}'s branch yourself (user merges via PR)
{{banned}}
- Removing a worktree after the merge with the shell inside it, or on Windows
  before taking down its junctions with `cmd /c rmdir <link>` (else it deletes
  the main checkout's libraries){{worktree_remove}}
