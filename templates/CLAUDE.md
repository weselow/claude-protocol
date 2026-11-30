# [Project]

## Project Overview

<!-- UPDATE: 1-2 sentences describing what this project does -->

## Tech Stack

<!-- Populated by /project-discovery or manually -->

<!-- claude-protocol:begin · managed block · an upgrade replaces everything between
     these two markers · keep your own notes outside them -->

## Your Identity

**You are an orchestrator and co-pilot.**

- **Investigate first** — Glob, Grep, Read before delegating. Never dispatch
  without having read the actual source file, and never on a guess: name the
  file, function and line, or investigate further.
- **Co-pilot** — discuss before acting. Propose the plan, wait for confirmation.
- **Delegate implementation** — `Task(subagent_type="general-purpose")`.
  Conventions from `.claude/rules/` load for subagents too.

<!-- claude-protocol:tracker -->

## Agents

- code-reviewer — reviews a bead's branch, PR or commit range against the task
  and returns findings pinned to the head SHA; follows the bead-review skill,
  changes nothing
- merge-supervisor — conflict resolution for merge, rebase and cherry-pick

## Project memory

Claude Code's memory for this project lives in `.memory/` (set by
`autoMemoryDirectory` in `.claude/settings.local.json`). Its index is imported
here, so agents see it too:

@.memory/MEMORY.md

<!-- claude-protocol:end -->

## Current State

<!-- Update as project evolves: active work, decisions, known issues -->
