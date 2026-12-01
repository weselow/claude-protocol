<!-- piece: name -->
Beads
<!-- piece: persist -->
Beads persist.
<!-- piece: about -->
This rule is the workflow, not a bd tutorial — commands are in
`bd <cmd> --help`.
<!-- piece: field_values -->
<!-- piece: a_task -->
a bead
<!-- piece: A_task -->
A bead
<!-- piece: task -->
bead
<!-- piece: tasks -->
beads
<!-- piece: create_finding -->
```bash
bd create "Fix: [what]" -d "[details]" --deps discovered-from:{CURRENT_BEAD}
```

The `discovered-from` link, not just words in the description, ties the
finding to the bead it came from, so findings can be listed by that bead.
<!-- piece: not_a_task -->
**Not a bead:** a quick fix the user approved (<10 lines, on a branch off main
— `git checkout -b quick-fix-...`, never on main), and research or discussion
with no code changes planned.
<!-- piece: epic_children -->
- >3 files OR >1 domain (DB + API, backend + frontend) → epic with children
  (`--type epic`, then children with `--parent` and `--deps`)
<!-- piece: plan_check -->
Then `bd list` to confirm the
plan now lives in beads and not just in context, and `bd ready` → dispatch.
<!-- piece: statuses -->
`open` → `in_progress` when work starts → comment `AWAITING REVIEW` when it is
submitted, **still `in_progress`** → the user closes it after merging the PR.

An epic goes `in_progress` with its first child and stays there until every
child is done. Never leave a bead `in_progress` across sessions without a reason.
<!-- piece: comments_role -->
<!-- piece: banned -->
- Raw `git worktree add` — only `bd worktree create`
<!-- piece: worktree_remove -->
. `bd worktree remove` does not work on Windows:
  `git worktree remove --force` + `git worktree prune`.
