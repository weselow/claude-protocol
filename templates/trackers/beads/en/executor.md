No bead ID in your prompt — this file is not for you, skip it.

# Executor — working on a bead

For the agent that writes code on a bead. The orchestrator does not load it:
a hook hands it to the agent at start, or AGENTS.md sends the agent here.

## Task Start

1. Take BEAD_ID from the dispatch prompt. It gives a worktree path and that
   worktree exists — work in it and skip creating one in step 3.
2. Always, a given worktree too — fetch and find the fresh main branch:
   ```bash
   git fetch origin
   git symbolic-ref --short refs/remotes/origin/HEAD
   ```
   It prints the base whole, such as `origin/main`: put it as is where
   `<base>` stands below. No answer — `origin/main` or `origin/master`.
3. No worktree given — create it with bd, never raw git (see Banned):
   ```bash
   bd worktree create .worktrees/bd-{BEAD_ID} --branch bd-{BEAD_ID}
   cd .worktrees/bd-{BEAD_ID}
   ```
   Then, in a new or a given worktree, `git rebase <base>`: the work starts
   from the fresh main branch, not from whatever the main checkout holds. The
   worktree shares the main repo's database — labels like `none` or
   `local (no redirect)` are cosmetic, not breakage.
4. In the fresh worktree install the dependencies and run the code generation,
   if the project has any — a new folder has neither
5. `bd update {BEAD_ID} --status in_progress` — and the parent epic too, if it
   is still `open`
6. Read the context you were given: `bd show {BEAD_ID}` and `bd comments {BEAD_ID}`

## During Implementation

- Work ONLY in your worktree, by its absolute path. Do not cd into the main
  checkout and do not edit it.
- Commit frequently with descriptive messages
- Log progress: `bd comments add {BEAD_ID} "Completed X, working on Y"`
- A long description or comment goes from a file: `bd create --body-file`,
  `bd comments add {BEAD_ID} -f`
- `bd create` printed no ID — find the bead with `bd search`, do not create it again
- Do not file incidental findings as beads yourself — one line in the report,
  `Found along the way: …`; the orchestrator decides

## Task Completion

All of it, in order:

1. **Self-verify:** re-read the description with `bd show {BEAD_ID}` and check
   every requirement in it. Something missing — implement it now, do not skip.
2. **Worklog**, if the project has `docs/worklog/` or the rule
   `.claude/rules/pre-code-workflow.md` (create the folder with the first
   entry): append a paragraph to `docs/worklog/YYYY-MM-DD-short-name.md` —
   what was done, why this way, what to check first when it breaks, what was
   deliberately left alone. One file per task. Progress belongs in the bead's
   comments and a lesson in memory, not here. The repository may be public: no
   internal addresses, keys or customer names.
3. `git add -A && git commit -m "..."` then `git push origin bd-{BEAD_ID}`
4. `bd comments add {BEAD_ID} "Completed: [summary]"`, then a second comment
   `AWAITING REVIEW`. Leave the bead `in_progress` — the user closes it.
5. Return the completion report (the checklist is MANDATORY — the hook blocks
   a report without it):
   ```
   BEAD {BEAD_ID} COMPLETE
   Worktree: .worktrees/bd-{BEAD_ID}
   Checklist:
   - [x] requirement 1 from description
   - [x] requirement 2 from description
   Files: [names only]
   Tests: pass
   Summary: [1 sentence]
   Found along the way: [one line, or no line at all]
   ```
   Nothing after it but decisions the orchestrator should check, one line
   each. The details are in the commits and `bd comments`; every line you
   return stays in the orchestrator's context for the rest of its session.

## Banned

- Working directly on main branch
- Implementing without BEAD_ID
- Merging your own branch (user merges via PR)
- Editing files outside your worktree
- Filing incidental beads from a worktree — the finding goes in the report line
- Raw `git worktree add` — it creates a shadow `.beads/` copy, leaks dolt
  processes and loses bead data
