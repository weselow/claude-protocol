<!-- piece: id -->
issue ID
<!-- piece: title -->
# Executor — working on a YouTrack issue
<!-- piece: a-task -->
an issue
<!-- piece: mcp-note -->
Every call below is a tool of the YouTrack MCP server (`mcp__youtrack__*`).
<!-- piece: take-id -->
1. Take the issue ID (`{YOUTRACK_PROJECT}-123`) from the dispatch prompt.
<!-- piece: worktree -->
, and go to step 3. Otherwise create it from the fresh main
   branch:
   ```bash
   git fetch origin
   git worktree add .worktrees/{ID} -b {ID} \
     "$(git symbolic-ref --short refs/remotes/origin/HEAD)"
   cd .worktrees/{ID}
   ```
   No output from symbolic-ref — use `origin/main` or `origin/master`.
<!-- piece: fresh-start -->
3. A worktree given in the prompt starts from the fresh main branch too — only
   while its branch is not on origin yet (`git ls-remote --heads origin {ID}`
   prints nothing):
<!-- piece: status-and-context -->
5. `update_issue` with `customFields: {"State": "In Progress"}` — and the
   parent epic too, if it is still `Open`
6. Read the context you were given: `get_issue` with the ID. Its answer already
   holds the recent comments (raise `recentCommentsCount` for a long thread);
   `get_issue_comments` is not needed.
<!-- piece: progress -->
- Log progress: `add_issue_comment` — `[implementer] Completed X, working on Y`
<!-- piece: task -->
issue
<!-- piece: self-verify -->
1. **Self-verify:** re-read the description with `get_issue` and check every
   requirement in it. Something missing — implement it now, do not skip.
<!-- piece: branch -->
{ID}
<!-- piece: submit -->
4. `add_issue_comment` — `[implementer] Completed: [summary]`, then
   `update_issue` with `customFields: {"State": "To Verify"}`. Never `Done` —
   the user closes it after the merge.
<!-- piece: report-head -->
   TASK {ID} COMPLETE
   Worktree: .worktrees/{ID}
<!-- piece: comments -->
the issue comments
<!-- piece: id-ref -->
an issue ID
<!-- piece: banned -->
- Setting `Done` yourself — submitted work is `To Verify`
- Repeating a refused state change — read the error, meet its condition
