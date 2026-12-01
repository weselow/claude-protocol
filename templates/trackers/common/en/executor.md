No {{id}} in your prompt — this file is not for you, skip it.

{{title}}

For the agent that writes code on {{a-task}}. The orchestrator does not load it:
a hook hands it to the agent at start, or AGENTS.md sends the agent here.
{{mcp-note}}

## Task Start

{{take-id}}
2. Your worktree. The prompt names one that exists — work in it, by its
   absolute path{{worktree}}
{{fresh-start}}
   ```bash
   git fetch origin
   git rebase "$(git symbolic-ref --short refs/remotes/origin/HEAD)"
   ```
   No output from symbolic-ref — use `origin/main` or `origin/master`. A
   branch already pushed (a fix round after review) is not rebased: that
   rewrites pushed commits and the push is refused.
4. In the fresh worktree install the dependencies and run the code generation,
   if the project has any — a new folder has neither
{{status-and-context}}

## During Implementation

- Work ONLY in your worktree, by its absolute path. Do not cd into the main
  checkout and do not edit it.
- Commit frequently with descriptive messages
{{progress}}
- Do not file incidental findings as {{task}}s yourself — one line in the report,
  `Found along the way: …`; the orchestrator decides

## Task Completion

All of it, in order:

{{self-verify}}
2. **Worklog**, if the project has `docs/worklog/` or the rule
   `.claude/rules/pre-code-workflow.md` (create the folder with the first
   entry): append a paragraph to `docs/worklog/YYYY-MM-DD-short-name.md` —
   what was done, why this way, what to check first when it breaks, what was
   deliberately left alone. One file per task. Progress belongs in the {{task}}'s
   comments and a lesson in memory, not here. The repository may be public: no
   internal addresses, keys or customer names.
3. `git add -A && git commit -m "..."` then `git push origin {{branch}}`
{{submit}}
5. Return the completion report (the checklist is MANDATORY — the hook blocks
   a report without it):
   ```
{{report-head}}
   Checklist:
   - [x] requirement 1 from description
   - [x] requirement 2 from description
   Files: [names only]
   Tests: pass
   Summary: [1 sentence]
   Found along the way: [one line, or no line at all]
   ```
   Nothing after it but decisions the orchestrator should check, one line
   each. The details are in the commits and {{comments}}; every line you
   return stays in the orchestrator's context for the rest of its session.

## Banned

- Working directly on main branch
- Implementing without {{id-ref}}
- Merging your own branch (user merges via PR)
- Editing files outside your worktree
- Filing incidental {{task}}s from a worktree — the finding goes in the report line
{{banned}}
