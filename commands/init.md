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

## 1. Ask what is not known yet — before running anything

The bootstrap cannot ask questions from inside Claude Code: with nobody at a
terminal it takes the defaults. So ask first, and pass the answers as flags.

Find out what is already decided. Each item is known when **either** the flag
is in `$ARGUMENTS` **or** the file says so; only the unknown ones are asked.

| What | Flag | Already decided when |
|------|------|----------------------|
| Language of the rules and `CLAUDE.md` | `--lang en\|ru` | `.claude/.manifest.json` in the project has a `"lang"` key (the project was installed before; an upgrade keeps its language) |
| Task tracker | `--tracker beads\|youtrack` | `.claude/protocol.json` has a `"tracker"` key, or the project has a `.beads/` folder (it keeps beads) |
| Shared memory | `--shared-memory ...` | `claude-protocol.json` in the Claude config folder (`$CLAUDE_CONFIG_DIR`, else `~/.claude`) has a `"shared_memory"` object with a `"choice"` — any of `existing`, `new`, `local`, `never`. It is asked once per machine, not per project |

A missing file means "not decided". Read the files; do not create or edit them.

Ask everything unknown in **one** AskUserQuestion window — one question per
item, nothing for what is known. Nothing unknown — ask nothing and go to step 2.
Write the questions in the language the user writes in.

- **Language** — English or Russian: the language of the rules and the block
  in `CLAUDE.md`. Answer → `--lang en` or `--lang ru`.
- **Task tracker** — beads (a local task database in the repository, the
  default) or YouTrack (tasks live on a YouTrack server). Answer beads →
  `--tracker beads`. Answer YouTrack → right after the window, ask in a plain
  message for two things: the server address (for example
  `https://youtrack.example.com`) and the project code (the short prefix of
  its issues, for example `ABC`); then `--tracker youtrack --youtrack-url
  <address> --youtrack-project <code>`. Never ask for the token and never put
  it in a flag or a file: it goes in the `YOUTRACK_TOKEN` environment
  variable, and the bootstrap output says how.
- **Shared memory** — the explanation goes in the question, the option texts
  in the option descriptions. In English:

  > Claude Code memory has two levels. Project memory (`.memory/`) holds only
  > what this project needs. Shared memory (`~/.claude/shared-memory`) holds
  > what helps in any project: your preferences and corrections, shared servers
  > and services, lessons about tools. Claude decides where to write by the
  > rule in `~/.claude/CLAUDE.md`, and reads shared memory at the start of
  > every session in every project. This is asked once per computer.
  >
  > 1. **Connect an existing repository** — you already have shared memory
  >    (from another computer, say). It is cloned here; Claude pushes new
  >    entries to the repository, so every computer has the same memory.
  > 2. **Create a new private repository `<login>/claude-memory`** — the
  >    first computer; needs gh signed in to GitHub. The memory lives in the
  >    repository and another computer connects to it with option 1.
  > 3. **A local folder only, no git** — the memory stays on this computer,
  >    with no copy and no sync. It can be turned into a repository later.
  > 4. **Not now** — Claude writes to project memory only; the question is not
  >    asked again, the `--shared-memory` flag brings it back.

  In Russian:

  > У памяти Claude Code два уровня. Память проекта (`.memory/`) — только то,
  > что нужно этому проекту. Общая память (`~/.claude/shared-memory`) — то,
  > что пригодится в любом проекте: ваши предпочтения и поправки, общие
  > серверы и сервисы, уроки по инструментам. Куда писать, Claude решает сам
  > по правилу в `~/.claude/CLAUDE.md`; общую память он читает в начале
  > каждой сессии в любом проекте. Вопрос задаётся один раз на компьютер.
  >
  > 1. **Подключить существующий репозиторий** — у вас уже есть общая память
  >    (например, с другого компьютера). Её склонируют сюда; новые записи
  >    Claude будет отправлять в репозиторий, на всех компьютерах память одна.
  > 2. **Создать новый закрытый репозиторий `<логин>/claude-memory`** —
  >    первый компьютер; нужен gh со входом в GitHub. Память хранится в
  >    репозитории, её можно подключить на другом компьютере вариантом 1.
  > 3. **Только локальная папка, без git** — память остаётся на этом
  >    компьютере, без копии и синхронизации. Позже её можно превратить в
  >    репозиторий.
  > 4. **Не сейчас** — Claude пишет только в память проекта; вопрос больше не
  >    задаётся, вернуть можно флагом `--shared-memory`.

  Answers → `--shared-memory existing <url>` (ask for the repository url in
  a plain message right after the window), `new`, `local`, `never`.

The user skipped a question or dismissed the window — pass no flag for it: the
bootstrap then takes its default (English, beads) and leaves shared memory
for next time.

## 2. Run the bootstrap

In the project root, with the flags collected in step 1 added after
`$ARGUMENTS`:

```bash
python "${CLAUDE_PLUGIN_ROOT}/bootstrap.py" --project-dir . --project-only --with-rules $ARGUMENTS
```

Use `python3` instead of `python` on macOS and Linux.

Show the user the **full command you ran**, with every flag, in a code block —
so they can see what was chosen and repeat it in another project.

What to pass on to the user when it finishes:

- If the output has a **Handed over to the plugin** section, this project had
  an older install from `npx claude-protocol init`. Those files are removed and
  the hook entries unwired, because hooks merge from every source and each one
  would otherwise fire twice. Copies of everything removed are under
  `.claude/.upgrades/`.
- With YouTrack, pass on what the output says about `YOUTRACK_TOKEN` and the
  youtrack MCP server. Never put the token in a file of the project.
- If `bd` was missing, the bootstrap prints the command to install it and stops
  without installing anything. Re-run with `--install-beads` to allow it, or
  install `bd` first.
- If the output still says **Shared memory is not set up** (the question was
  skipped), say that it can be set up later by running this command again with
  `--shared-memory existing <url> | new | local | never`.

Do not edit files by hand to work around a failure — report what the bootstrap
said.

## 3. Offer project discovery

Only after the bootstrap finished without an error. Ask with AskUserQuestion,
in the user's language: "Study the project now and write down its rules
(project-discovery)?" — options **Yes** and **Later**. The skill reads the
code and writes `.claude/rules/project-conventions.md`: the stack, naming,
how tests run, what to avoid in this project.

- **Yes** — run the skill `claude-protocol:project-discovery` (the Skill
  tool).
- **Later** — say it can be run any time as `/claude-protocol:project-discovery`.

## Last line

Always end with this line to the user, whatever the outcome: auto-update of
plugins from third-party marketplaces is off by default; to turn it on, go to
`/plugin` → **Marketplaces** → **claude-protocol** → **Enable auto-update**.
Whether it is on cannot be checked from here — do not say it is on or off.
