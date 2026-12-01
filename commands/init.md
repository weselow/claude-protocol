---
description: Install the project half of Claude Protocol (beads, rules, CLAUDE.md) and hand the hooks, agents and skills over to this plugin
argument-hint: "[--lang ru] [--no-rules] [--tracker beads|youtrack --youtrack-url <url> --youtrack-project <id>] [--install-beads] [--shared-memory new|local|never|existing <url>]"
---

Install Claude Protocol into the current project.

The plugin already carries the hooks, the agents and the skills
(project-discovery, bead-review and memory-sort) — Claude Code loads those itself. What it
cannot carry is the part that has to live in the project: the beads database,
`.claude/rules/*.md`, the block in `CLAUDE.md` and the pointer block in
`AGENTS.md` for Codex, Cursor and other tools. That is what this command
installs.

Run the bootstrap from the plugin, in the project root:

```bash
python "${CLAUDE_PLUGIN_ROOT}/bootstrap.py" --project-dir . --project-only --with-rules $ARGUMENTS
```

Use `python3` instead of `python` on macOS and Linux.

Two things to pass on to the user when it finishes:

- If the output has a **Handed over to the plugin** section, this project had
  an older install from `npx claude-protocol init`. Those files are removed and
  the hook entries unwired, because hooks merge from every source and each one
  would otherwise fire twice. Copies of everything removed are under
  `.claude/.upgrades/`.
- The task tracker cannot be asked from inside Claude Code: without
  `--tracker` a new project gets beads, an installed one keeps its own. If the
  user wants YouTrack, re-run with `--tracker youtrack --youtrack-url <url>
  --youtrack-project <id>`; then pass on what the output says about
  `YOUTRACK_TOKEN` and the youtrack MCP server. Never put the token in a file
  of the project.
- If `bd` was missing, the bootstrap prints the command to install it and stops
  without installing anything. Re-run with `--install-beads` to allow it, or
  install `bd` first.
- If the output says **Shared memory is not set up**, nobody could answer the
  question from inside Claude Code. Ask the user which they want — connect an
  existing repository (its url), create a new private one with gh, a local
  folder without git, or not now — and re-run with
  `--shared-memory existing <url> | new | local | never`.

Do not edit files by hand to work around a failure — report what the bootstrap
said.

Always end with this line to the user, whatever the outcome: auto-update of
plugins from third-party marketplaces is off by default; to turn it on, go to
`/plugin` → **Marketplaces** → **claude-protocol** → **Enable auto-update**.
Whether it is on cannot be checked from here — do not say it is on or off.
