# YouTrack Workflow

## YouTrack = single source of truth. Nothing lives only in your head.

Context gets compacted. Sessions restart. Issues in YouTrack persist.

Tasks live in the YouTrack project `{YOUTRACK_PROJECT}`. Every call below is a
tool of the YouTrack MCP server (`mcp__youtrack__*`); there is no CLI.

### Field values: write in English, read localized

YouTrack takes field values by their English names and returns them in the
language of the server. Write the left column, expect the right one back:

| Write (`update_issue`, `create_issue`) | Read (`get_issue`, `search_issues`) |
|---|---|
| State: `Open` | `Открыта` |
| State: `In Progress` | `В обработке` |
| State: `To Verify` | `Подлежит проверке` |
| State: `Done` | `Готово` |
| Type: `Task` | `Задание` |
| Type: `Bug` | `Ошибка` |
| Type: `Epic` | `Веха` |

A value you write that the project does not know — or a project whose states
are different — call `get_issue_fields_schema` with `{YOUTRACK_PROJECT}` once,
and work from the names it lists for the rest of the session.

**A state can carry a condition.** YouTrack workflows refuse some transitions
until something is in place: `Duplicate` needs a `duplicates` link to the
original issue first ("duplicates is required"). On a refusal, read the error
text and meet the condition — do not repeat the same call.

### When to create an issue

An issue is for what the user asked for, and for what will not fit inside the
current work. An issue costs: describe it, start it, create a worktree, open a
PR, wait for the merge, close it. For a three-line change that costs more than
the change itself.

Something you stumble on along the way has two outcomes, never a third.

**Fix it now, in the current branch**, when all of it holds:

- under 10 lines
- in a file you are already editing for the current issue
- one line in the commit message is enough for a reviewer to follow it

A fix unrelated to the current work goes in its own commit, so it stays visible
apart from the main change.

**Create an issue** when any of it holds:

- behaviour visible from the outside changes — that is a decision, not a fix
- database schema, a migration, a dependency, an external interface
- it needs tests of its own
- you would have to drop the current work to understand the cause

`create_issue` with `project: "{YOUTRACK_PROJECT}"`, a summary starting with
`Fix:`, the details in `description` and `customFields: {"Type": "Bug"}`; then
`link_issues` with `linkType: "relates to"` to the issue it was found on. The
link, not just words in the description, ties the finding to its source.

Never leave it silent: either the change is in a commit, or there is an issue.

**Stop signal:** about to file a third incidental issue during one task — stop.
Two of the three were probably meant to be done on the spot.

**Not an issue:** a quick fix the user approved (<10 lines, feature branch), and
research or discussion with no code changes planned.

### After planning — size check, then create issues

Plan finalized and confirmed, BEFORE implementation:

- >3 files OR >1 domain (DB + API, backend + frontend) → epic with children:
  `create_issue` with `{"Type": "Epic"}`, then each child with
  `parentIssue` set to the epic; order between children with `link_issues`:
  `targetIssueId: {LATER}, linkType: "depends on", issueToLinkId: {EARLIER}`
  — `targetIssueId` is the child that waits, `issueToLinkId` the one it waits for
- "and then", "after that", multiple steps in the description → several issues
- >50 lines estimated → consider splitting
- Otherwise → one issue

Rule of thumb: 1 issue = 1 PR = 1 reviewable diff. Then `search_issues` with
`project: {YOUTRACK_PROJECT} #Unresolved` to confirm the plan now lives in
YouTrack and not just in context. The children ready to dispatch:
`project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}` — an issue whose
dependencies are all closed still has the link, so it does not show up here;
check those by hand.

### Status discipline

`Open` → `In Progress` when work starts → `To Verify` when it is submitted
→ `Done`, set by the user after merging the PR. Awaiting review is the state
`To Verify`, not a comment.

An epic goes `In Progress` with its first child and stays there until every
child is done. Never leave an issue `In Progress` across sessions without a
reason.

### Comments carry the role

Comments are posted under the user's account, so the author line says nothing
about who wrote them. Open every comment with the role: `[implementer]`,
`[reviewer]`, `[orchestrator]`, `[merge-supervisor]`.

## Task Start

1. Parse the issue ID (`{YOUTRACK_PROJECT}-123`) from the dispatch prompt
2. Create a worktree with plain git:
   ```bash
   git worktree add .worktrees/{ID} -b {ID}
   cd .worktrees/{ID}
   ```
3. `update_issue` with `customFields: {"State": "In Progress"}` — and the
   parent epic too, if it is still `Open`
4. Read the context you were given: `get_issue` with the ID. Its answer already
   holds the recent comments (raise `recentCommentsCount` for a long thread);
   `get_issue_comments` is not needed.

## During Implementation

- Work ONLY in your worktree: `.worktrees/{ID}/`
- Commit frequently with descriptive messages
- Log progress: `add_issue_comment` — `[implementer] Completed X, working on Y`
- Do not file incidental findings as issues yourself — one line in the report,
  `Found along the way: …`; the orchestrator decides

## Task Completion

All of it, in order:

1. **Self-verify:** re-read the description with `get_issue` and check every
   requirement in it. Something missing — implement it now, do not skip.
2. `git add -A && git commit -m "..."` then `git push origin {ID}`
3. `add_issue_comment` — `[implementer] Completed: [summary]`, then
   `update_issue` with `customFields: {"State": "To Verify"}`. Never `Done` —
   the user closes it after the merge.
4. Return the completion report (the checklist is MANDATORY — the hook blocks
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

After the merge the worktree goes with `git worktree remove .worktrees/{ID}`.

## Banned

- Working directly on main branch
- Implementing without an issue ID
- Merging your own branch (user merges via PR)
- Editing files outside your worktree
- Filing incidental issues from a worktree — the finding goes in the report line
- Setting `Done` yourself — submitted work is `To Verify`
- Repeating a refused state change — read the error, meet its condition
