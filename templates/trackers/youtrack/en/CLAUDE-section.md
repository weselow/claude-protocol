## Workflow

How work starts — entry points, understanding, plan — is `pre-code-workflow.md`.
When an issue is due, its size and statuses are `youtrack-workflow.md`; the
implementer's steps are `.claude/executor.md`. Here is the dispatch itself,
through the YouTrack MCP tools:

```
create_issue      project: "{YOUTRACK_PROJECT}", summary, description   # never vague
                  customFields: {"Type": "Task"}
add_issue_comment issueId, "[orchestrator] INVESTIGATION: root cause at file:line, fix is ..."
```

The investigation comment is the point: the implementer starts from what you
already found instead of rediscovering it.

**The brief** goes to a `general-purpose` agent (the Agent tool):
`TASK_ID: {id}`, a few lines of summary, the absolute path of its worktree
(`<project>/.worktrees/{id}`), "push the branch, do not open a PR" (the
report check needs the pushed branch), and the report: the format from
`.claude/executor.md`, at most 5 lines after it. No more than 3–4
code-writing agents at a time.

**Epic** — children are created with `parentIssue` set to the epic and ordered
with `link_issues` (`targetIssueId: {LATER}, linkType: "depends on",
issueToLinkId: {EARLIER}`). Dispatch the unblocked children
(`project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}`, which misses
children whose dependencies are all closed); repeat as they land; set the
epic to `Done` when all are merged.

**Review** — after `To Verify` the branch goes to the `code-reviewer` agent.
Fixes after a review go to a fresh implementer with a short brief: what is
done, the open R-findings, the branch and worktree — not SendMessage to the
same agent, whose context grows with each round. After 2–3 rounds the final
pass goes to a fresh reviewer too.

**Stay out of worktrees.** Do not `cd` into `.worktrees/` or read or edit
files there — `git -C <worktree> ...`, `git show <branch>:<file>`. A file
read there loads that copy's rules all over again (20–100 thousand
characters), and a shell left inside keeps the folder from being removed.

**Merge and close** — merging the PR and setting the issue `Done` are two
separate steps: `Done` only after the merge has gone through.

## Bug Fixes & Follow-Up

Done issues stay done. For follow-up, a new issue linked to the old one:

```
create_issue  project: "{YOUTRACK_PROJECT}", summary: "Fix: [desc]",
              description: "Follow-up to {OLD_ID}: [details]", customFields: {"Type": "Bug"}
link_issues   targetIssueId: {OLD_ID}, linkType: "relates to", issueToLinkId: {NEW_ID}
```
