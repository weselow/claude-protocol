<!-- piece: id -->
bead ID
<!-- piece: title -->
# Executor — working on a bead
<!-- piece: a-task -->
a bead
<!-- piece: mcp-note -->
<!-- piece: take-id -->
1. Take BEAD_ID from the dispatch prompt.
<!-- piece: worktree -->
. Otherwise create it with bd, never raw git (see Banned):
   ```bash
   bd worktree create .worktrees/bd-{BEAD_ID} --branch bd-{BEAD_ID}
   cd .worktrees/bd-{BEAD_ID}
   ```
   It shares the main repo's database — labels like `none` or
   `local (no redirect)` are cosmetic, not breakage.
<!-- piece: fresh-start -->
3. Start from the fresh main branch — only while your branch is not on origin
   yet (`git ls-remote --heads origin bd-{BEAD_ID}` prints nothing):
<!-- piece: status-and-context -->
5. `bd update {BEAD_ID} --status in_progress` — and the parent epic too, if it
   is still `open`
6. Read the context you were given: `bd show {BEAD_ID}` and `bd comments {BEAD_ID}`
<!-- piece: progress -->
- Log progress: `bd comments add {BEAD_ID} "Completed X, working on Y"`
- A long description or comment goes from a file: `bd create --body-file`,
  `bd comments add {BEAD_ID} -f`
- `bd create` printed no ID — find the bead with `bd search`, do not create it again
<!-- piece: task -->
bead
<!-- piece: self-verify -->
1. **Self-verify:** re-read the description with `bd show {BEAD_ID}` and check
   every requirement in it. Something missing — implement it now, do not skip.
<!-- piece: branch -->
bd-{BEAD_ID}
<!-- piece: submit -->
4. `bd comments add {BEAD_ID} "Completed: [summary]"`, then a second comment
   `AWAITING REVIEW`. Leave the bead `in_progress` — the user closes it.
<!-- piece: report-head -->
   BEAD {BEAD_ID} COMPLETE
   Worktree: .worktrees/bd-{BEAD_ID}
<!-- piece: comments -->
`bd comments`
<!-- piece: id-ref -->
BEAD_ID
<!-- piece: banned -->
- Raw `git worktree add` — it creates a shadow `.beads/` copy, leaks dolt
  processes and loses bead data
