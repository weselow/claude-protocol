<!-- piece: intro -->
When an issue is due, its size and statuses are `youtrack-workflow.md`. Here is
the dispatch itself, through the YouTrack MCP tools:
<!-- piece: dispatch -->
```
create_issue      project: "{YOUTRACK_PROJECT}", summary, description   # never vague
                  customFields: {"Type": "Task"}
add_issue_comment issueId, "[orchestrator] INVESTIGATION: root cause at file:line, fix is ..."
```
<!-- piece: task_key -->
TASK_ID
<!-- piece: worktree -->
{id}
<!-- piece: epic -->
**Epic** — children are created with `parentIssue` set to the epic and ordered
with `link_issues` (`targetIssueId: {LATER}, linkType: "depends on",
issueToLinkId: {EARLIER}`). Dispatch the unblocked children
(`project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}`, which misses
children whose dependencies are all closed); repeat as they land; set the
epic to `Done` when all are merged.
<!-- piece: review_status -->
To Verify
<!-- piece: merge -->
When they ask you to,
merging the PR and setting the issue `Done` are two separate steps: `Done`
only after the merge has gone through.
<!-- piece: followup -->
Done issues stay done. For follow-up, a new issue linked to the old one:

```
create_issue  project: "{YOUTRACK_PROJECT}", summary: "Fix: [desc]",
              description: "Follow-up to {OLD_ID}: [details]", customFields: {"Type": "Bug"}
link_issues   targetIssueId: {OLD_ID}, linkType: "relates to", issueToLinkId: {NEW_ID}
```
