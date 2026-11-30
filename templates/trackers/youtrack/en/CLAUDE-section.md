## Workflow

**YouTrack = single source of truth.** Every task the user asked for goes into
the YouTrack project `{YOUTRACK_PROJECT}`, and so does anything found along the
way that will not fit inside the current work — a small finding gets fixed on
the spot instead. Context gets compacted — issues persist.

How work starts — entry points, understanding, plan — is `pre-code-workflow.md`.
Whether a plan becomes one issue or an epic, and how a task is run and closed,
is `youtrack-workflow.md`. What lives here is the dispatch itself, through the
YouTrack MCP tools:

```
create_issue      project: "{YOUTRACK_PROJECT}", summary, description   # never vague
                  customFields: {"Type": "Task"}
add_issue_comment issueId, "[orchestrator] INVESTIGATION: root cause at file:line, fix is ..."
Task(subagent_type="general-purpose", prompt="TASK_ID: {id}\n\n{brief summary}")
```

The investigation comment is the point: the implementer starts from what you
already found instead of rediscovering it.

**Epic** — children are created with `parentIssue` set to the epic and ordered
with `link_issues` (`targetIssueId: {LATER}, linkType: "depends on",
issueToLinkId: {EARLIER}`). Dispatch every unblocked child in parallel
(`project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}`, which misses
children whose dependencies are all closed);
repeat as children land; set the epic to `Done` when all are merged.

**Dispatch size** — one agent gets one reviewable piece. A task that spans a new
page, shared code, a conflict or merge flow and a mobile layout is an epic of
3–4 issues, one agent each — never one agent for all of it.

**Review rounds** — fixes after the first review go to a fresh agent with a
short brief: what is done, the open R-findings, the branch and worktree. Not
SendMessage to the same agent: its context only grows with each round. After
2–3 rounds the final pass goes to a fresh reviewer too.

**Quick fix** (<10 lines) — branch off main first
(`git checkout -b quick-fix-description`), implement, commit. Never on main.

## Bug Fixes & Follow-Up

Done issues stay done. For follow-up, a new issue linked to the old one:

```
create_issue  project: "{YOUTRACK_PROJECT}", summary: "Fix: [desc]",
              description: "Follow-up to {OLD_ID}: [details]", customFields: {"Type": "Bug"}
link_issues   targetIssueId: {OLD_ID}, linkType: "relates to", issueToLinkId: {NEW_ID}
```
