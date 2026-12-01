## Workflow

How work starts — entry points, understanding, plan — is `pre-code-workflow.md`.
{{intro}}

{{dispatch}}

The investigation comment is the point: the implementer starts from what you
already found instead of rediscovering it.

**The brief** goes to a `general-purpose` agent (the Agent tool):
`{{task_key}}: {id}`, a few lines of summary, the absolute path of its worktree
(`<project>/.worktrees/{{worktree}}`), "push the branch, do not open a PR" (the
report check needs the pushed branch), and the report: its usual format, at
most 5 lines after it. No more than 3–4
code-writing agents at a time.

{{epic}}

**Review** — after `{{review_status}}` the branch goes to the `code-reviewer`
agent. Fixes after a review go to a fresh implementer with a short brief: what is
done, the open R-findings, the branch and worktree — not SendMessage to the
same agent, whose context grows with each round. After 2–3 rounds the final
pass goes to a fresh reviewer too.

**Stay out of worktrees.** Do not `cd` into `.worktrees/` or read or edit
files there — `git -C <worktree> ...`, `git show <branch>:<file>`. A file
read there loads that copy's rules all over again (20–100 thousand
characters), and a shell left inside keeps the folder from being removed.

**Merge and close** — the user merges and closes. When they ask you to,
{{merge}}

## Bug Fixes & Follow-Up

{{followup}}
