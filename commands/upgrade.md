---
description: Bring this project's rules and CLAUDE.md up to date after the plugin itself was updated
argument-hint: "[--dry-run] [--force]"
---

Update the project half of Claude Protocol in the current project.

Updating the plugin refreshes what it carries — the hooks, the agents and the
skills. The part that lives in the project — `.claude/rules/*.md`, the block in
`CLAUDE.md`, the pointer block in `AGENTS.md` and the rest — stays as it was
until this command runs.

Run the bootstrap from the plugin, in the project root:

```bash
python "${CLAUDE_PLUGIN_ROOT}/bootstrap.py" --project-dir . --project-only --with-rules --upgrade $ARGUMENTS
```

Use `python3` instead of `python` on macOS and Linux. With `--dry-run` it
prints what would change and writes nothing.

What to pass on to the user when it finishes, from the output:

- **What was updated** — the files the output lists as updated or added.
- **What was removed** — obsolete files from older versions. Copies of each are
  under `.claude/.upgrades/<timestamp>/`.
- **Where the user's version was kept** — files the user had edited are not
  overwritten, because nobody can answer the per-file question from inside
  Claude Code. Name each such file and say that the new version is saved next
  to it under `.claude/.upgrades/`. To take the new version of all of them,
  re-run with `--force`; the user's copies then go to `.claude/.upgrades/`
  with a `.mine` ending.
- If the output has a **Handed over to the plugin** section, the project still
  had hooks from an older `npx claude-protocol` install; they are removed and
  unwired so nothing fires twice, with copies under `.claude/.upgrades/`.
- If the output says **Shared memory is not set up**, ask the user which they
  want — connect an existing repository (its url), create a new private one
  with gh, a local folder without git, or not now — and re-run with
  `--shared-memory existing <url> | new | local | never`.

Do not edit files by hand to work around a failure — report what the bootstrap
said.

Always end with this line to the user, whatever the outcome: auto-update of
plugins from third-party marketplaces is off by default; to turn it on, go to
`/plugin` → **Marketplaces** → **claude-protocol** → **Enable auto-update**.
Whether it is on cannot be checked from here — do not say it is on or off.
