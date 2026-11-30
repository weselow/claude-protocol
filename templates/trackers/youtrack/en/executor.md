No issue ID in your prompt — this file is not for you, skip it.

# Executor — working on a YouTrack issue

For the agent that writes code on an issue. The orchestrator does not load it:
a hook hands it to the agent at start, or AGENTS.md sends the agent here.
Every call below is a tool of the YouTrack MCP server (`mcp__youtrack__*`).

## Task Start

1. Take the issue ID (`{YOUTRACK_PROJECT}-123`) from the dispatch prompt.
2. Your worktree. The prompt names one that exists — work in it, by its
   absolute path, and go to step 3. Otherwise create it from the fresh main
   branch:
   ```bash
   git fetch origin
   git worktree add .worktrees/{ID} -b {ID} \
     "$(git symbolic-ref --short refs/remotes/origin/HEAD)"
   cd .worktrees/{ID}
   ```
   No output from symbolic-ref — use `origin/main` or `origin/master`.
3. A worktree given in the prompt starts from the fresh main branch too — only
   while its branch is not on origin yet (`git ls-remote --heads origin {ID}`
   prints nothing):
   ```bash
   git fetch origin
   git rebase "$(git symbolic-ref --short refs/remotes/origin/HEAD)"
   ```
   No output from symbolic-ref — use `origin/main` or `origin/master`. A
   branch already pushed (a fix round after review) is not rebased: that
   rewrites pushed commits and the push is refused.
4. In the fresh worktree install the dependencies and run the code generation,
   if the project has any — a new folder has neither
5. `update_issue` with `customFields: {"State": "In Progress"}` — and the
   parent epic too, if it is still `Open`
6. Read the context you were given: `get_issue` with the ID. Its answer already
   holds the recent comments (raise `recentCommentsCount` for a long thread);
   `get_issue_comments` is not needed.

## During Implementation

- Work ONLY in your worktree, by its absolute path. Do not cd into the main
  checkout and do not edit it.
- Commit frequently with descriptive messages
- Log progress: `add_issue_comment` — `[implementer] Completed X, working on Y`
- Do not file incidental findings as issues yourself — one line in the report,
  `Found along the way: …`; the orchestrator decides

## Task Completion

All of it, in order:

1. **Self-verify:** re-read the description with `get_issue` and check every
   requirement in it. Something missing — implement it now, do not skip.
2. **Worklog**, if the project has `docs/worklog/` or the rule
   `.claude/rules/pre-code-workflow.md` (create the folder with the first
   entry): append a paragraph to `docs/worklog/YYYY-MM-DD-short-name.md` —
   what was done, why this way, what to check first when it breaks, what was
   deliberately left alone. One file per task. Progress belongs in the issue's
   comments and a lesson in memory, not here. The repository may be public: no
   internal addresses, keys or customer names.
3. `git add -A && git commit -m "..."` then `git push origin {ID}`
4. `add_issue_comment` — `[implementer] Completed: [summary]`, then
   `update_issue` with `customFields: {"State": "To Verify"}`. Never `Done` —
   the user closes it after the merge.
5. Return the completion report (the checklist is MANDATORY — the hook blocks
   a report without it):
   ```
   TASK {ID} COMPLETE
   Worktree: .worktrees/{ID}
   Checklist:
   - [x] requirement 1 from description
   - [x] requirement 2 from description
   Files: [names only]
   Tests: pass
   Summary: [1 sentence]
   Found along the way: [one line, or no line at all]
   ```
   Nothing after it but decisions the orchestrator should check, one line
   each. The details are in the commits and the issue comments; every line you
   return stays in the orchestrator's context for the rest of its session.

## Banned

- Working directly on main branch
- Implementing without an issue ID
- Merging your own branch (user merges via PR)
- Editing files outside your worktree
- Filing incidental issues from a worktree — the finding goes in the report line
- Setting `Done` yourself — submitted work is `To Verify`
- Repeating a refused state change — read the error, meet its condition
