<!-- claude-protocol:agents-md:begin · managed block · claude-protocol replaces everything
     between these two markers · keep your own notes outside them -->

## The instructions for this project are in CLAUDE.md

This project is set up for Claude Code, and its instructions live in other
files. Before you start any work, read these files and follow them:

1. `CLAUDE.md` in the project root.
2. Every `.md` file in `.claude/rules/`. A file whose header has a `paths:`
   field — read it when you touch files matching those patterns.
3. `.memory/MEMORY.md`, if it exists — the index of the project's memory. Open
   the entries it lists when they fit the task.
4. Writing code on a task — `.claude/executor.md` too.

Where to write memory: follow the "Memory: where to write" block in
`~/.claude/CLAUDE.md`, if that file has one. Otherwise write to `.memory/` in
this project.

A line that starts with `@` in those files is a Claude Code import: read the
file it names yourself.

Hooks do not run here. In Claude Code they check the completion report, block
dangerous commands and list the open tasks when a session starts. In this tool
none of that happens, so the rules are only a request — keep to them yourself.
In Claude Code itself, ignore this block: the hooks and CLAUDE.md already apply.

<!-- claude-protocol:agents-md:end -->
