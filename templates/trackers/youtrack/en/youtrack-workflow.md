<!-- piece: name -->
YouTrack
<!-- piece: persist -->
Issues in YouTrack persist.
<!-- piece: about -->
Tasks live in the YouTrack project `{YOUTRACK_PROJECT}`. Every call below is a
tool of the YouTrack MCP server (`mcp__youtrack__*`); there is no CLI.
<!-- piece: field_values -->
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

<!-- piece: a_task -->
an issue
<!-- piece: A_task -->
An issue
<!-- piece: task -->
issue
<!-- piece: tasks -->
issues
<!-- piece: create_finding -->
`create_issue` with `project: "{YOUTRACK_PROJECT}"`, a summary starting with
`Fix:`, the details in `description` and `customFields: {"Type": "Bug"}`; then
`link_issues` with `linkType: "relates to"` to the issue it was found on. The
link, not just words in the description, ties the finding to its source.
<!-- piece: not_a_task -->
**Not an issue:** a quick fix the user approved (<10 lines, on a branch off
main — `git checkout -b quick-fix-...`, never on main), and research or
discussion with no code changes planned.
<!-- piece: epic_children -->
- >3 files OR >1 domain (DB + API, backend + frontend) → epic with children:
  `create_issue` with `{"Type": "Epic"}`, then each child with
  `parentIssue` set to the epic; order between children with `link_issues`:
  `targetIssueId: {LATER}, linkType: "depends on", issueToLinkId: {EARLIER}`
  — `targetIssueId` is the child that waits, `issueToLinkId` the one it waits for
<!-- piece: plan_check -->
Then `search_issues` with `project: {YOUTRACK_PROJECT} #Unresolved` to confirm
the plan now lives in YouTrack and not just in context. The children ready to
dispatch: `project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}` — an
issue whose dependencies are all closed still has the link, so it does not show
up here; check those by hand.
<!-- piece: statuses -->
`Open` → `In Progress` when work starts → `To Verify` when it is submitted
→ `Done`, set by the user after merging the PR. Awaiting review is the state
`To Verify`, not a comment.

An epic goes `In Progress` with its first child and stays there until every
child is done. Never leave an issue `In Progress` across sessions without a
reason.
<!-- piece: comments_role -->
### Comments carry the role

Comments are posted under the user's account, so the author line says nothing
about who wrote them. Open every comment with the role: `[implementer]`,
`[reviewer]`, `[orchestrator]`, `[merge-supervisor]`.

<!-- piece: banned -->
- Setting `Done` before the user has merged the PR
- Repeating a refused state change — read the error, meet its condition
<!-- piece: worktree_remove -->
