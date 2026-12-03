<div align="center">

# CLAUDE PROTOCOL

**Structure that survives context loss. Every task tracked. Every decision logged.**

[![npm version](https://img.shields.io/npm/v/claude-protocol?style=for-the-badge&logo=npm&logoColor=white&color=CB3837)](https://www.npmjs.com/package/claude-protocol)
[![GitHub stars](https://img.shields.io/github/stars/weselow/claude-protocol?style=for-the-badge&logo=github&color=181717)](https://github.com/weselow/claude-protocol)
[![License](https://img.shields.io/badge/license-MIT-blue?style=for-the-badge)](LICENSE)

<br>

```bash
npx claude-protocol init
```

or inside Claude Code from marketplace:

```
/plugin marketplace add weselow/claude-protocol
/plugin install claude-protocol@claude-protocol
/claude-protocol:init
/claude-protocol:project-discovery
```

Without flags the installer asks what it needs: the language, the task tracker
and shared memory. Flags answer ahead of time:

```
/claude-protocol:init --lang ru
/claude-protocol:init --tracker youtrack --youtrack-url https://youtrack.example.com --youtrack-project ABC
/claude-protocol:init --shared-memory new
```

<br>

![The Claude Protocol](screenshots/kanbanui.png)

<br>

[Why](#why) · [What Changed](#what-changed-in-v3) · [How It Works](#how-it-works) · [Installation](#installation) · [Workflow](#workflow) · [Hooks](#hooks) · [FAQ](#faq)

**[Русская версия](README-ru.md)**

</div>

---

## Why

Claude Code loses context. Plans disappear after compaction. Tasks are forgotten between sessions. Changes go straight to main with no traceability.

Claude Protocol fixes this with four things:

- **Beads** — persistent task tracking. One task = one worktree = one PR. Survives restarts and compaction.
- **Hooks** — enforcement, not instructions. Completion without checklist is blocked. Raw `git worktree add` is blocked, for agents too.
- **Session start** — a hook lists the beads in progress, ready, blocked and stale, so state survives context loss.
- **Memory** — lessons live in `.memory/` in the project and in one shared memory for every project and machine. Agents are told where both are.

Constraints over instructions. What's blocked can't be ignored.

## Origin

This project started as a fork of [The Claude Protocol](https://github.com/AvivK5498/The-Claude-Protocol) by Aviv Kaplan. The original author appears to have stopped development — PRs go unreviewed, and the underlying tools (beads CLI, Claude Code hooks API) have changed significantly.

v3 is a ground-up rewrite. Different architecture, different philosophy. See [decisions.md](docs/decisions-en.md) for full rationale.

## What Changed in v3

### Unreleased

### v3.14.0 (2026-12-03)

- **`/claude-protocol:init` asks before it runs** — the bootstrap cannot ask anything from inside Claude Code, so the command now looks at its flags and the project first and asks what is still unknown in one window: the language (a new project without `--lang`), the task tracker (beads or YouTrack, then the server address and the project code) and shared memory (once per computer, with what it is and what each choice means). It then runs the bootstrap with those answers as flags and shows the full command it ran. After a successful install it offers to study the project with `/claude-protocol:project-discovery` and runs it on "yes".
- **Terminal install asks the language too** — `npx claude-protocol init` without `--lang` on a new project asks English or Russian first, and the questions after it — the task tracker, shared memory and installing bd — come in that language, each with a short note on what the choice means. The shared-memory question now explains the two levels of memory and each option.
- **The right skill name after a plugin install** — the "Next steps" at the end of `/claude-protocol:init` name `/claude-protocol:project-discovery`, the name the plugin gives the skill, not `/project-discovery`.
- **`/claude-protocol:init` no longer offers `--no-rules`** — its argument hint listed a flag the bootstrap does not know, so an install with it stopped at once with "unrecognized arguments". `npx claude-protocol init --no-rules` is not affected: the npx wrapper handles that flag itself.
- **README** — the install commands show the project-discovery step and the flags for language, YouTrack and shared memory.

### v3.13.0 (2026-12-01)

- **`/claude-protocol:upgrade` for plugin installs** — updating the plugin brings new hooks, agents and skills, but not the rules and the `CLAUDE.md` block in a project. The new command upgrades that project half (`--project-only --upgrade`; `--dry-run` and `--force` pass through) and reports what was updated, what was removed (copies in `.claude/.upgrades/<timestamp>/`) and which edited files kept your version. Both plugin commands end with how to turn on auto-update, which is off by default for third-party marketplaces, and the session-start notice of a newer version names `/claude-protocol:upgrade` as the second step.

### v3.12.1 (2026-12-01)

- **`npx claude-protocol` starts on Linux and macOS again** — since v3.8.0 `scripts/cli.js` had CRLF line endings, so its first line read `#!/usr/bin/env node\r` and `env` answered `'node\r': No such file or directory` (Windows was not affected: npm's wrapper reads the first line itself). The file is LF now. `package.json` names the bin as `scripts/cli.js` and the repository as `git+https://….git`, the way npm keeps them, so publishing no longer warns that the bin "was invalid and removed".

### v3.12.0 (2026-12-01)

- **Leaner orchestrator text, no entering worktrees** — the "Agents" section is gone from CLAUDE.md (Claude Code lists agents itself); the CLAUDE.md tracker section and the workflow rule no longer repeat each other (agent sizing lives in the workflow rule, the `bd prime` line and the long `git worktree add` note are gone). The tracker section gains a brief template for implementers (absolute worktree path, push without a PR, a report cap, 3–4 code agents at a time), review by `code-reviewer`, separate merge and close, and "stay out of worktrees: `git -C`, `git show`". init/upgrade add `claudeMdExcludes: ["**/.worktrees/**"]` to `.claude/settings.local.json`, so reading a file in a worktree no longer loads its rules again; it is not in `settings.json`, because a committed setting reaches the worktree and a session started there would load no rules. Shorter descriptions for the bead-review and memory-sort skills.

- **Executor instructions out of the always-loaded rules** — task start, work, worklog and the completion report moved from `beads-workflow.md` / `youtrack-workflow.md` and `pre-code-workflow.md` into `.claude/executor.md`, installed outside `.claude/rules/`. The `memory-pointer` hook hands it to code-writing agents at start (not to code-reviewer, merge-supervisor, Explore, Plan); the orchestrator no longer carries ~3–4 thousand characters of it. It adds a few lessons: start from fresh `origin/main`, stay in your worktree, take down junctions before removing a worktree on Windows. The AGENTS.md block points other tools at it.
- **Rules for the shell and file edits; bash-guard warns about heredoc scripts** — two new rules: `shell-and-files.md` (scripts with backslashes go to a file, line endings, `&&` chains, short output, secrets, long runs) and `shell-windows.md` (Git Bash and PowerShell on Windows only; elsewhere its first line says to skip it). On Windows bash-guard warns, without refusing, when a heredoc holding backslashes is fed to python, node or perl — in any project, with or without a tracker.
- **Code rules load only when code is touched, and lost what did not belong** — `tdd-workflow`, `logging-standard`, `resilience-standard` and `implementation-standard` carry a `paths:` list of source-file masks, so Claude Code loads them when a code file is read or written, not in every session. logging-standard no longer names Sentry, Seq or particular libraries; resilience-standard is cut to triggers and five strategies; implementation-standard no longer tells an implementer to start a reviewer (review is assigned by whoever leads) and gives a short self-check instead; debugging-standard drops repeats and says what to do with a red check your change did not touch; the Russian communication-style keeps six examples instead of twenty; pre-code-workflow takes entry points from the task when working from one, and tells the planner to read the code rules, which a plan comes before.
- **A hanging command is stopped on a loaded machine too** — on Windows, when a command a hook runs (bd or gh behind a `.cmd` wrapper) outlives its time limit, `taskkill` stops it with everything it started. taskkill itself was cut off after 3 s, and on a busy machine it takes nearly that (up to 2.9 s measured with three test runs side by side); cut off, it left the program behind the wrapper running for good. Its limit is now 15 s, a backstop against a taskkill that never answers.
- **One text for the templates of both trackers** — the workflow rule, `executor.md` and the CLAUDE.md block of beads and YouTrack are assembled from a common template in `templates/trackers/common/`; a tracker's file holds only its pieces (commands, statuses, sections of its own), so a rule is edited in one place.

### v3.11.0 (2026-12-01)

- **Hooks with YouTrack** — `templates/hooks/tracker-youtrack.cjs` is the YouTrack adapter of the hooks. The tracker comes from `.claude/protocol.json` first, detection (`.beads/`) second. session-start lists the issues in progress, to verify and ready through the YouTrack REST API (url and project from `.claude/protocol.json`, token from `YOUTRACK_TOKEN`), waiting 4 s at most; no token, no settings or no answer is one line, never a wait. Task worktrees are `.worktrees/<ID>` (a `bd-` prefix is tolerated), and a merged one names its issue's state. bash-guard checks nothing with YouTrack: the `git worktree add` ban and the `bd` checks stay with beads. Not done: refusing to close an epic with open children in YouTrack — issues close through the MCP tool, which bash-guard does not see.
- **Choice of task tracker: beads or YouTrack** — init and upgrade ask which tracker the project uses when it has not chosen one yet (Enter: beads); `--tracker beads|youtrack` answers without the question, with `--youtrack-url` and `--youtrack-project` for YouTrack. Runs nobody can answer (`--all`, CI, `/claude-protocol:init`) keep the project's tracker, beads for a new one. The choice goes to `.claude/protocol.json` (`{"tracker": "youtrack", "youtrack": {"url": ..., "project": ...}}`). With YouTrack bd is neither installed nor initialized, `youtrack-workflow.md` is installed instead of `beads-workflow.md` with the project id filled in, and the run says whether `YOUTRACK_TOKEN` is set and the youtrack MCP server is connected, and how to fix either. The token is never written to any file. Switching a beads project to YouTrack removes `beads-workflow.md` (a copy goes to `.claude/.upgrades/`); `.beads/` is not touched. `--all` now also upgrades projects that have `.claude/protocol.json` and no `.beads/`, and refuses the tracker flags. A tracker found in the project (`.beads/`) but not recorded in `.claude/protocol.json` brings the question "keep it or replace it with another?" (Enter: keep); a run nobody can answer keeps it and records it. A recorded tracker is not asked about again; `--tracker` switches it.
- **YouTrack as a task tracker: the rule and the CLAUDE.md section** — `templates/trackers/youtrack/` (`en/`, `ru/`) holds `youtrack-workflow.md`, the beads rule's counterpart for a YouTrack project worked through its MCP server (`mcp__youtrack__*`): field values written in English and read back in the server's language, statuses, epics as parent issues, comments opening with the author's role (`[implementer]`, `[reviewer]`, `[orchestrator]`, `[merge-supervisor]`), and the CLAUDE.md section beside it.
- **code-reviewer, the bead-review skill and merge-supervisor work with either tracker** — the skill keeps one "Tracker commands" table (beads | YouTrack): reading the task, children of an epic, posting the report, setting a YouTrack issue back to `In Progress` on `changes needed`. code-reviewer gets the four YouTrack tools by name; a project without the YouTrack server keeps a working reviewer, since entries that match nothing are dropped. merge-supervisor comments on either tracker, and the warning about the completion marker names `BEAD` and `TASK`. pre-code-workflow points at the tracker's rule instead of `beads-workflow.md`.
- **bash-guard refuses `git worktree add` in any form** — it no longer parses git's own options (`-C`, `-c`, `--git-dir` and their quoted values), which let some forms through: `git -C $(git rev-parse --show-toplevel) worktree add`, `--git-dir="a b"`, `git.exe`, `GIT_DIR=.git git`, `command git`, an alias `-c alias.w=worktree`. Any command that runs git and has the words `worktree add` in a row is refused, and so is `git config alias.<name> worktree`. Quoted text with a space in it does not count, so `git commit -m "... worktree add ..."`, `git stash push -m` and `git grep "worktree add"` pass; `git -C worktree add file` (that is `git add file` in a directory named worktree) is refused, which costs one turn. Double quotes with `$(...)` or backticks do count, since the shell runs them: `echo "$(git worktree add x)"` is refused, a `cat <<EOF` commit message inside them passes.
- **Installer: the task tracker behind a registry** — the beads rule and the beads part of the CLAUDE.md template moved to `templates/trackers/beads/` (`en/`, `ru/`); `bootstrap.py` reaches the tracker only through its `TRACKERS` entry: the rule, the CLAUDE.md section, the steps (installing bd, importing bd memory, `bd doctor`). Installed files stay byte for byte what they were, and in the same places. New: `.claude/protocol.json` records the project's tracker (`{"tracker": "beads"}`); no file means beads.
- **Agents send the orchestrator short reports** — a code-reviewer working on a bead posts the full report as a bead comment and returns at most 15 lines: verdict, head SHA, one line per finding, where the full report is. An implementer returns nothing after the completion report but decisions to check, one line each. Six full reports of 4–8k characters each once took about 30k characters of one orchestrator's context, while the same text sat in `bd comments`.
- **Hooks: the task tracker behind an adapter, and three checks less noisy** — everything beads-specific in the hooks moved into `templates/hooks/tracker-beads.cjs`; the hooks only know its interface, so a second tracker can plug in later as `tracker-<name>.cjs`. Behaviour with beads stays the same, except: bash-guard no longer blocks `git commit --no-verify` (Claude Code's own instructions already cover it, and the ban never reached agents); bash-guard's checks now apply to agents too, so raw `git worktree add` is refused for them as well — they are the ones creating worktrees; session-start no longer warns about uncommitted changes in the main checkout (it fired on untracked files too and said nothing an agent could act on). validate-completion accepts `TASK <id> COMPLETE` next to `BEAD <id> COMPLETE`.
- **AGENTS.md for Codex, Cursor and other tools** — init, upgrade and the plugin's `/claude-protocol:init` put a marked block into the project's `AGENTS.md`: a short pointer, not a copy of the rules. It tells the tool to read `CLAUDE.md`, every `.claude/rules/*.md` and `.memory/MEMORY.md`, and to write memory by the "Memory: where to write" block in `~/.claude/CLAUDE.md` — in plain words, because Codex does not follow `@` imports. It also says hooks do not run there. Your own text outside the markers is never touched, the file is backed up to `.claude/.upgrades/<timestamp>/` before each change, and a rerun adds nothing. `--no-agents-md` takes the block out and is remembered; `--agents-md` puts it back. An `AGENTS.md` that is a link (say, to `CLAUDE.md`) is left alone. GLM used through Claude Code (a swapped model address) reads `CLAUDE.md` itself and needs no `AGENTS.md`.
- **The CLAUDE.md template: one agent per reviewable piece, a fresh agent per review round** — a task spanning a new page, shared code, a merge flow and a mobile layout is an epic of 3–4 beads, one agent each. Fixes after the first review go to a fresh agent with a short brief (what is done, the open R-findings, the branch and worktree), not back to the same agent, whose context only grows; after 2–3 rounds the final pass goes to a fresh reviewer too. Found when one implementer's context reached 773k tokens over three review rounds.
- **Closing a session offers to move this session's lessons to shared memory; upgrade names `memory-sort`** — the "Memory: where to write" block in `~/.claude/CLAUDE.md` now says: when the user says to close the session and it put entries into project memory that will help in another project, offer to move them to shared memory — only entries from this session; the older memory is the `memory-sort` skill's job. The block updates on the next upgrade. When upgrade imports new facts from bd memory, it ends with one line naming the skill: `/claude-protocol:memory-sort` with the plugin, `/memory-sort` otherwise; nothing new imported — no line.
- **`memory-sort` skill: what in project memory belongs in shared memory** — `/memory-sort` (`/claude-protocol:memory-sort` with the plugin), or just "sort the memory". It reads the project's `.memory/` (the main checkout's, also from a worktree), applies the route test of the "Memory: where to write" block and proposes a numbered "move to shared" list with a reason per file; facts imported from bd are marked. Files holding passwords, tokens or keys are listed apart and never moved. Only what the user confirms moves — file, index line and all — and a fact the shared memory already has is merged or dropped instead of copied. Then the shared memory is committed and pushed. Hundreds of files go in batches of about 30. No shared memory set up — it says so and prints the `--shared-memory` flag.
- **Memory hooks: shared memory pulled at session start, agents told where memory is** — session-start runs `git pull --ff-only` on the shared memory when it is a clone with an upstream, beside the other checks and for at most 5 seconds, never stopping to ask for a password; no network or local commits in the way — one warning line, the session goes on. A new `memory-pointer` hook (SubagentStart) gives each agent one line naming `<project>/.memory/MEMORY.md` and the shared `MEMORY.md`, whichever exist and are not empty — the main checkout's `.memory` also from inside a worktree; nothing when there is no memory. A pointer, not the indexes: what a task needs goes in the bead.
- **A session opened straight in a worktree is told where project memory is** — `autoMemoryDirectory` is set in the main checkout's `settings.local.json` only, so a Claude Code session started inside `.worktrees/bd-*` writes its auto memory somewhere else. session-start now prints one line there: the path to the main checkout's `.memory/MEMORY.md`, and to write lessons into that `.memory` by hand or open the session in the main checkout. Nothing is written: Claude Code asks about this setting in its trust dialog, and a hook setting it silently would go around that question. No line in the main checkout, in a worktree whose own `settings.local.json` already points at that `.memory`, or when the main checkout has no memory or an empty index.
- **Project memory moves into `.memory/` in the project** — bootstrap sets `autoMemoryDirectory` in `.claude/settings.local.json`, copies the old memory from `~/.claude/projects/<key>/memory` (a file that differs is never overwritten: the old one goes beside it as `*.from-old-memory.md`; `MEMORY.md` is merged line by line; the old folder stays), and imports `@.memory/MEMORY.md` in the managed CLAUDE.md block so agents see the index too. A public repository, or one whose visibility `gh` cannot tell, gets `/.memory/` in `.gitignore`; a private one commits it.
- **Shared memory, one per machine** — init and upgrade ask once: connect an existing repository, create a private `<login>/claude-memory` with gh, use a local folder without git, or not now (remembered). The folder is `~/.claude/shared-memory` (`CLAUDE_CONFIG_DIR` respected); a marked block in `~/.claude/CLAUDE.md` says which memory to write to and loads its `MEMORY.md`. Nothing outside the markers is touched, and the file is backed up to `~/.claude/claude-protocol-backups/` before each change. Runs nobody can answer (`--all`, CI, the plugin's `/claude-protocol:init`) ask nothing and print the flag instead: `--shared-memory existing <url> | new | local | never`.
- **bd memory moves into `.memory/` too** — init and upgrade copy each `bd memories` entry into a file of its own (frontmatter `metadata.type: project`, `source: bd`, `bd_key`) with a line in `MEMORY.md`. A second run skips what is already there; a file of the same name that holds something else is never overwritten. When the lines would push `MEMORY.md` past the 200 lines / 25 KB Claude Code loads, they go to `.memory/from-bd.md` and `MEMORY.md` gets one line pointing to it. bd keeps its copy (`bd forget` is never called); no bd or no `.beads` — the step is skipped silently. Every imported key is listed in `.memory/.bd-imported` and never imported again, so a fact moved to shared memory or dropped does not come back on the next upgrade.
- **Rules send lessons to project and shared memory, not to bd** — `debugging-standard`, `pre-code-workflow` and `beads-workflow` now say "search project memory (`.memory/`) and shared memory" and "record the lesson where the "Memory: where to write" block in `~/.claude/CLAUDE.md` says (no shared memory set up — project memory)" instead of `bd memories` / `bd remember`; the worklog table gets two rows, project memory and shared. bd's memory is not wiped and stays as a backup. A finding filed along the way is now linked to its bead with `--deps discovered-from:<bead>`, so findings can be listed by that bead. The bd 1.1.0 minimum stays, for `bd worktree` and `bd prime`.
- **Upgrade removes `bd prime` from `.claude/settings.json` too** — before, only `settings.local.json` was cleaned; the hook dumps all of bd's memory, which Claude Code cuts to 2,000 characters anyway.

### v3.10.0 (2026-09-17)

- **Security fix: arguments passed to `.cmd` wrappers on Windows** — bd and gh
  installed through npm are `.cmd` wrappers, and the hooks can run those only
  through `cmd.exe`. The way arguments were quoted on that path did not hold
  for every argument, so part of one could be read by `cmd.exe` as more than
  an argument. Affected: v3.9.2 and earlier, on Windows, where `bd` or `gh` is
  such a wrapper; `bd.exe`, `gh.exe`, Linux and macOS were not. An argument
  holding a character known to get past that quoting is now not sent at all
  — that call gets no answer, and the refusal is written to
  `beads_orchestrator_errors.log` — and `cmd.exe` runs with delayed variable
  expansion switched off. The hooks never need such arguments. On Windows the
  hooks also no longer start a program of the same name from the project
  directory in place of `git`, `bd`, `gh`, `cmd.exe` or `taskkill`: Claude Code
  already prevented that, other ways of running the hooks did not. Also, a
  command that runs past its time limit is now stopped together with the
  program behind the wrapper — until now only `cmd.exe` was, and a hanging
  `bd` left five processes running after every session start. Waiting for a
  wrapper call now costs about 25 ms more.
- **`npx` installs every skill the plugin carries** — the installer named
  `project-discovery` and nothing else, while the plugin loads every directory
  under `templates/skills`. A second skill would have reached plugin users
  only, and `--project-only` would have left its copy in the project. Both now
  read the same list. An edited skill file is still a question, and a file of
  your own inside a skill directory is still left alone.
- **The merge-supervisor agent, rewritten for current models** — it was
  written for older ones: pinned to Opus, rules in capitals, a list of steps a
  model takes anyway. It now runs on the session's model and reads the beads of
  both branches to learn what each change was for. It handles rebase and
  cherry-pick conflicts as well as merges, keeps each file's line endings,
  leaves lock files to the package manager instead of merging them by hand and
  keeps both sides' entries in changelog sections. When the intent is unclear
  it stops with a question instead of committing a guess. It commits where it
  was asked to and never pushes.
- **The completion check stops a subagent for real** — `validate-completion`
  never once blocked anyone: in `bypassPermissions` mode its block became a
  warning the model never sees, and most of its alarms were false because it
  built the worktree path from the bead id. It now reads the report Claude
  Code hands over, takes the worktree from the report's `Worktree:` line, and
  sends the subagent back in every permission mode when a checklist item is
  unticked, the worktree has uncommitted changes, or the branch is not on
  origin at the worktree's commit. An origin that cannot be reached does not
  block. The comment, status and length checks are gone.
- **Worktrees of merged branches are reported again** — the session-start
  check asked git about a branch literally called `main`, could not see a
  squash-merged pull request, and missed every worktree branch anyway,
  because git lists those with a `+ ` in front. It never fired and never
  said why. The main branch now comes from `origin/HEAD` (origin's copy
  first). Merged branches come from git — counted only when the branch tip
  is a commit made on it, so a fresh branch or an undone commit does not
  count — and from one `gh pr list --state merged` about origin, counted
  only when the pull request went into the main branch and contains the
  worktree's tip (the latest 200 merges are seen). When neither answers,
  the session is told. `git worktree remove`, without `--force`, is
  suggested only for an unlocked worktree git reads as clean — untracked
  files, skip-worktree and assume-unchanged changes and submodules
  included — and the hint says that ignored files such as `.env` go with
  it. The bead id is printed only when bd confirms it.
- **A review skill, and `code-reviewer` built on it** — `bead-review` checks a
  bead's branch, PR or commit range against the task and its acceptance
  criteria, and reports findings R1, R2… pinned to the head SHA, keeping their
  numbers on a re-review. The report also says whether the work still merges
  into the branch it goes to, answers the points the request asked to cover,
  and lists old defects the change only runs into separately, for a bead of
  their own. It comes in the language of the conversation, with the ids and
  keywords left in English. `code-reviewer` now preloads the skill instead of
  carrying a procedure of its own: it no longer demands DEMO blocks that no
  rule asked implementers to write, no longer pins `model: haiku`, and no
  longer assumes the diff is `main...bd-<id>`. Both install through `npx` and
  the plugin alike. An agent copy you never edited is replaced on upgrade; an
  edited one is a question, as before.
- **Task lists are back at session start** — v3.6.0 dropped them from the
  session-start hook on the belief that `bd prime` prints them. It does not:
  `bd prime` prints memories and a command reference, so sessions started
  with no picture of unfinished work. The hook again lists the beads in
  progress, ready, blocked and stale — the first few of each, and how many
  more. bd is asked all four at once, with 30 seconds per query, so a
  database slow to wake is no longer cut off at 10. "No beads" and "bd did
  not answer" now read differently: a list bd left unanswered is named, and
  when it answered none the session gets a warning. The open pull request
  reminder asks about origin by name (`gh pr list --repo`), as the
  merged-worktree check does, so in a fork gh no longer answers about the
  parent repository.

### v3.9.2 (2026-09-07)

- **A new version is announced within a day, not a week** — the update check
  caches its answer so a session start never waits on the network, and the
  window was a week. Two releases went out on one afternoon and every cache
  written that morning kept answering with the version before them. One
  request a day per machine costs nothing and the news arrives while it is
  news.

### v3.9.1 (2026-09-07)

- **An entry already anchored with a slash is not added again** — `.gitignore`
  entries were compared as written, so a project spelling them `/.worktrees/`
  and `/.claude/.upgrades/` got a second, unanchored copy of each appended on
  every install. git reads both spellings as the same path at the repository
  root.

### v3.9.0 (2026-09-07)

- **One source supplies the hooks, whichever order you install in** — the
  plugin and `npx claude-protocol init` wire the same three hooks, and Claude
  Code merges hooks from every source, so a project carrying both ran each one
  twice. Now the copy installed in a project stands down while the plugin is
  active, `npx claude-protocol init` installs only the project half when the
  plugin is already there, and the session-start hook says the leftovers exist
  and names the command that removes them. All three read Claude Code's own
  plugin registry; a registry that is missing, unreadable or shaped
  unfamiliarly, or a plugin switched off in settings, installs and runs exactly
  as before.

- **The plugin loads without a duplicate-hooks error** — `plugin.json` named
  `hooks/hooks.json`, the one file Claude Code loads by itself, so every
  startup reported `Duplicate hooks file detected`. The manifest field is for
  hook files *besides* the standard one. The line is gone and a test keeps it
  from coming back; the hooks themselves were never affected, because the
  automatic load is the one that won.

### v3.8.1 (2026-09-05)

- **The release build runs on the Node 24 action runtime** — `checkout`,
  `setup-node`, `setup-python` and `action-gh-release` were still declaring
  Node 20, which GitHub has deprecated. Nothing in the package changed.

### v3.8.0 (2026-09-05)

- **Install as a plugin** — the repository is now also a Claude Code
  marketplace. The plugin carries the hooks, agents and skill and updates them
  itself; `/claude-protocol:init` lays down the half a plugin cannot carry
  (beads, rules, `CLAUDE.md`) and unwires an earlier `npx` install so no hook
  fires twice. `npx claude-protocol init` is unchanged.
- **The enforcement hooks stand down in a project without `.beads/`** — they
  had nothing to check there, and a plugin at user scope is loaded everywhere.
- **`bd` is asked about, not installed behind your back** — the installer
  prints the command for your machine and waits; `--install-beads` answers yes
  in advance. It then checks the system can actually find `bd`, warns when it
  is older than 1.1.0, and no longer hand-makes an empty `.beads/` when
  `bd init` fails.
- **You are told when a newer claude-protocol is out** — once a week, at
  session start, from a process with a time limit, silent on any failure.
- **`CLAUDE.md` arrives in your language** — `--lang ru` used to install
  Russian rules and English orchestrator instructions, because no Russian
  template existed. There is one now, with English as the fallback wherever a
  translation is missing.
- **Small findings get fixed, not filed** — `beads-workflow.md` used to make a
  bead of everything stumbled on; now the default is to fix it in the same
  branch, with a bead only for what will not fit inside the current work.
- **The hooks stopped losing their arguments on Windows** — commands went
  through `cmd.exe`, which split an argument on spaces, ate quotes and would
  have run whatever followed a `&&`. For some people the hooks did not work at
  all.
- **`--force` no longer destroys a rule you edited** — the flag skipped the one
  place that kept your version. What it overwrites now goes to
  `.claude/.upgrades/<path>.mine` first.
- **A path of the wrong kind stops one file, not the whole install** — a
  directory where our file belongs, or a file where our directory belongs, used
  to end the upgrade mid-way with a stack trace, leaving `settings.json`,
  `CLAUDE.md` and the manifest unwritten.

### v3.7.0 (2026-09-03)

- **The upgrade asks instead of leaving homework** — a file you edited that we
  also changed becomes a question, one at a time, with a diff on request; `K`
  and `T` answer for everything remaining. Whichever version loses is kept
  under `.claude/.upgrades/`.
- **Questions only where someone can answer** — stdin and stdout must both be a
  terminal. Batch runs, CI and an agent driving the CLI keep the silent
  behaviour rather than hanging on input that will never come. `--keep-mine`
  is the counterpart to `--force`.
- **`--dry-run` wrote files** — the flag reached only the cleanup pass, so the
  preview the README tells you to run first modified the project it was
  previewing.

### v3.6.0 (2026-09-03)

- **Hook commands stopped using relative paths** — a hook process inherits the
  working directory of the last Bash call, so `node .claude/hooks/x.cjs` went
  silently missing as soon as work moved into a subdirectory or a worktree.
  Commands now resolve the project root inside Node, and an upgrade rewrites
  stale ones instead of appending duplicates.
- **Five hooks down to three** — `enforce-branch-before-edit` and
  `nudge-claude-md-update` removed, and upgrades clean them out of existing
  installs. `bash-guard` now checks every command in a chain: `cd sub && git
  commit --no-verify` used to slip through.
- **New rule `pre-code-workflow.md`** in both languages, plus
  `repository-scope.md`. Raw `git worktree add` is blocked — it creates a
  shadow `.beads/`.

### v3.5.0 (2026-05-27)

- **New rule `communication-style.md`** — plain language over jargon, in both
  language sets.

### v3.4.0 (2026-05-15)

- **New rule `debugging-standard.md`** — the same error surviving a deliberate
  fix is the trigger to stop repeating and change approach.

### v3.3.0 (2026-04-22)

- **Upgrade mechanism** — new `npx claude-protocol upgrade` command with
  `--dry-run` and `--all <parent>` for batch runs across workspaces. Every
  removal is backed up to `.claude/.upgrades/<timestamp>/`.
- **Memory system removed** — `knowledge.jsonl`, `memory-capture.cjs`, and
  `recall.cjs` are gone. bd's native `bd remember` / `bd memories` takes
  over. Legacy files are cleaned up automatically during upgrade.
- **bd 1.0.2 compatibility** — bd repo moved to gastownhall; install URLs
  updated. Workflow no longer uses the obsolete `inreview` status.
- **Path traversal guard** — upgrade never writes or deletes outside the
  project directory.

Stripped everything that doesn't improve output. Added everything that does.

**Removed:**
- 5 specialized agents (Scout, Detective, Architect, Scribe, Discovery) — duplicated built-in Claude Code capabilities
- Per-tech supervisor generation — 500+ lines of context per stack, Claude already knows these technologies
- Agent personas ("Rex the reviewer") — based on outdated prompting patterns, just fills context
- MCP Provider Delegator, Kanban UI, Web Interface Guidelines — unnecessary infrastructure
- 19 bash hooks — replaced with 3 cross-platform Node.js hooks

**Added:**
- Checklist verification — hook blocks completion if requirements from description aren't checked off
- Session-start dashboard — shows what the task tracker cannot: dirty main checkout, merged PRs awaiting cleanup, worktrees left behind
- Mandatory size check — automatic decision: single bead or epic with children
- Plan-to-beads requirement — all planned tasks must be created as beads before implementation starts
- LEARNED quality enforcement — specific format: problem → solution → context
- Safe install and upgrade — SHA-256 manifest tracks user modifications, `--force` for clean reinstall
- bd command reference in rules — prevents Claude from inventing nonexistent commands

**Changed:**
- Rules are trigger-based ("when you create an API endpoint → add logging") instead of reference documents
- Knowledge base search is mandatory before every investigation
- Dev rules (implementation, logging, TDD) included by default

Full details: [docs/decisions-en.md](docs/decisions-en.md)

## How It Works

### What gets installed

```
.claude/
  agents/
    code-reviewer.md        # Reviews a bead, following bead-review
    merge-supervisor.md     # Conflict resolution protocol
  hooks/                    # 4 Node.js hooks (2 enforcement, session
                            # start, memory pointer), shared utils, the
                            # update checker
  executor.md               # Start, work, completion report — for the agent
                            # writing code; handed over by memory-pointer
  rules/
    beads-workflow.md       # Task lifecycle, bd command reference
    pre-code-workflow.md    # Three gates before any edit
    implementation-standard.md
    communication-style.md
    debugging-standard.md
    logging-standard.md
    tdd-workflow.md
    resilience-standard.md
    shell-and-files.md
    shell-windows.md
  skills/
    project-discovery/      # Extracts project conventions
    bead-review/            # Review procedure and the request form
    memory-sort/            # Moves project memory into shared memory
  settings.json             # Hook configuration
  settings.local.json       # autoMemoryDirectory → .memory
  .manifest.json            # File hashes for safe upgrades
CLAUDE.md                   # Orchestrator instructions
AGENTS.md                   # Pointer to CLAUDE.md for Codex, Cursor and others
.beads/                     # Task database
.memory/                    # Project memory: MEMORY.md + a file per fact
~/.claude/shared-memory/    # Shared memory, one per machine (optional)
```

That is the `npx` install. As a plugin, only `rules/`, `settings.local.json`,
`.manifest.json`, `CLAUDE.md`, `AGENTS.md`, `.beads/` and `.memory/` land in the project —
the hooks, the agents and the skills stay in the plugin, which is what lets them update on their own.

`.claude/settings.local.json` (project memory, rules of worktrees not loaded twice) stays on the machine that ran init and out of git, so every team member runs init; a cloud session has none of it, only the text rule "stay out of worktrees".

### Safe for existing projects — and for upgrades

First install and re-install use the same command: `npx claude-protocol init`.

- **Hooks** — always updated to the latest version (enforcement code). Only files we ship are replaced; a hook of your own is untouched.
- **Rules, agents and skills** — updated only if you haven't modified them. A file you edited becomes a question; the version you don't pick is kept under `.claude/.upgrades/`. Files of your own inside a skill directory are never touched.
- **CLAUDE.md** — only the block between `<!-- claude-protocol:begin -->` and `<!-- claude-protocol:end -->` is ours, and only that block is refreshed. Your overview, tech stack and current state are never touched.
- **AGENTS.md** — the same: only the block between `<!-- claude-protocol:agents-md:begin -->` and `<!-- claude-protocol:agents-md:end -->` is ours. The file is backed up to `.claude/.upgrades/<timestamp>/` before each change.
- **settings.json** — hooks merged by event type. Your existing hooks stay.
- **.gitignore** — missing entries appended. Nothing removed.

Use `--force` to take our version of every file. Rules, agents, skills and the CLAUDE.md block are copied to `.claude/.upgrades/<path>.mine` first, and an earlier copy is never overwritten, so every version you replace is still there. Hooks are replaced outright with no copy — they are enforcement code, replaced on every run anyway.

### What happens at session start

The `session-start` hook first reports what the task tracker cannot know,
then lists the beads themselves — `bd prime` prints memories and a command
reference, not the beads.

First, each only when there is something to say:

- **ACTION REQUIRED** — a branch that was merged while its worktree and bead
  are still open, with the command to close both
- **Open PRs** — yours, still awaiting review
- **An outdated `bd`** — older than the version the rules rely on, with the
  command to update it
- **A newer claude-protocol** — checked at most once a day, in a process of
  its own with a time limit, and silent on any failure
- **Shared memory not updated** — `git pull --ff-only` of the shared memory
  failed: no network, or local commits in the way. The pull runs beside the
  other checks, for at most 5 seconds, and never asks for a password
- **Project memory** — in a session opened inside a worktree: the path to
  the main checkout's `.memory/MEMORY.md`, because such a session keeps its
  auto memory elsewhere

**Task Status** comes last — the beads in progress, ready, blocked and stale
(no activity in 3 days): the first few of each, and how many more. It is
always printed: with no beads it says so, and when bd does not answer it says
that instead, so an empty list and a silent bd never look alike.

### Memory

Two memories, one format: a file per fact with a frontmatter header, and one
line per file in `MEMORY.md`.

- **Project memory** — `.memory/` in the project, for what matters to this
  project only. Bootstrap points `autoMemoryDirectory` at it and imports
  `@.memory/MEMORY.md` in the CLAUDE.md block. A public repository, or one
  whose visibility `gh` cannot tell, gets `/.memory/` in `.gitignore`; a
  private one commits it.
- **Shared memory** — `~/.claude/shared-memory`, for what helps in any
  project: your preferences, shared infrastructure, lessons about tools. One
  per machine, usually a private git repository (`<login>/claude-memory`).
  init asks once; `--shared-memory` answers without the question.
- **Where to write** — a marked block in `~/.claude/CLAUDE.md`: "will this
  help in another project?" Yes — shared; not sure — project. Never
  passwords, tokens or keys. The block is written once shared memory is set
  up; until then lessons go to project memory.

What keeps them in reach:

- **Session start** pulls the shared memory and, in a worktree session,
  names the main checkout's `.memory/MEMORY.md`.
- **`memory-pointer`** gives each agent one line with both `MEMORY.md`
  paths. Not the indexes themselves: what a task needs goes in the bead.
- **init and upgrade** move the old memory from
  `~/.claude/projects/<key>/memory` and every `bd memories` entry into
  `.memory/`. Nothing is overwritten, bd keeps its copy, and an imported
  fact never comes back once moved or dropped.
- **`/memory-sort`** (`/claude-protocol:memory-sort` with the plugin)
  proposes which project-memory files belong in shared memory. Only what
  you confirm moves.
- **Closing a session** — Claude says what it wrote and where, and, once
  shared memory is set up, offers to move this session's lessons that fit
  other projects there.

### Project discovery

After installation, run `/project-discovery` in Claude Code (`/claude-protocol:project-discovery` with the plugin; `/claude-protocol:init` offers to run it for you). It scans your codebase and writes `.claude/rules/project-conventions.md` with:

- Tech stack and frameworks detected
- Naming conventions and patterns
- Testing setup and commands
- Anti-patterns specific to your project

This file is auto-loaded into every agent context. No per-tech supervisor generation needed.

## Installation

### Prerequisites

- Python 3.11+
- Node.js 20+
- git
- [beads CLI](https://github.com/gastownhall/beads#-installation) (`bd`) 1.1.0
  or newer

### Install

```bash
npx claude-protocol init
```

Restart Claude Code. Run `/project-discovery`.

**When `bd` is missing**, the installer prints the command for your machine and
asks before running it — a global program is your decision. A run nobody can
answer (CI, a batch upgrade, an agent driving the CLI) installs nothing and
prints the command instead; `--install-beads` says yes ahead of time. An
installed `bd` the system still cannot find stops the run: the install
directory is not on this shell's PATH, so open a new terminal and try again.

**When `bd` is older than 1.1.0**, the installer warns and keeps going, and the
session-start hook repeats the warning once per session. Nothing is updated for
you — the rules need `bd worktree` and `bd prime`, and an old `bd` fails those
one at a time with no explanation.

### Install as a plugin

The same thing, installed through Claude Code's own plugin system. The plugin
carries the hooks, the agents and the skills (project-discovery,
bead-review and memory-sort), and updates them for you. What a plugin cannot carry is the half
that has to live in the project — the beads database, `.claude/rules/*.md`,
the block in `CLAUDE.md` and project memory (`.memory/` and
`settings.local.json`) — so one command lays that half down.

```
/plugin marketplace add weselow/claude-protocol
/plugin install claude-protocol@claude-protocol
/claude-protocol:init
/claude-protocol:project-discovery
```

`/claude-protocol:init` with no flags asks, before it installs anything, what
it cannot find in the project: the language, the task tracker (for YouTrack,
also its address and project code) and shared memory (once per computer). It
then shows the full command it ran. The same answers as flags:

```
/claude-protocol:init --lang ru --tracker youtrack --youtrack-url https://youtrack.example.com --youtrack-project ABC --shared-memory new
```

After the install it offers to run `/claude-protocol:project-discovery`,
which studies the code and writes the project's rules; "later" is fine — run
it whenever you like.

Choose the scope when installing: **user** for every project you open,
**project** to share it with everyone on the repository through
`.claude/settings.json`, **local** for this repository and only you. The hooks
stand down in any project that has no `.beads/`, so user scope does not police
your unrelated repositories.

**Updating takes two steps.** Update the plugin itself in `/plugin` (or let
auto-update do it, below) — that brings new hooks, agents and skills. Then run
`/claude-protocol:upgrade` in each project: the rules in `.claude/rules/` and
the block in `CLAUDE.md` live in the project and change only with that
command. Files you edited keep your version, with ours saved next to them in
`.claude/.upgrades/`; `--dry-run` shows what would change first.

**Auto-update is off by default** for a third-party marketplace — the plugin
stays at the version you installed until you turn it on in `/plugin` →
**Marketplaces** → **claude-protocol** → **Enable auto-update**. Whether it is
on or off, the session-start hook tells you within a day of a newer version
being out.

**Already installed with `npx`?** Nothing runs twice. Hooks merge from every
source, so the copies in `.claude/hooks/` would fire alongside the plugin's —
instead they stand down while the plugin is the active one, and the
session-start hook says the leftovers are there. `/claude-protocol:init`
removes them: it takes out the copies it installed, unwires them from
`settings.json`, and lists what it took; copies of everything removed go to
`.claude/.upgrades/`. Files you added yourself are left alone. Running `npx
claude-protocol init` in a project that has the plugin installs only the
project half, for the same reason — whichever order you install them in, one
source ends up supplying the hooks.

### Options

| Flag | Description |
|------|-------------|
| `--project-dir PATH` | Target directory (default: current) |
| `--project-name NAME` | Project name for CLAUDE.md (auto-inferred from package.json / pyproject.toml / Cargo.toml / go.mod) |
| `--no-rules` | Skip dev rules (implementation, logging, TDD, resilience) |
| `--lang en\|ru` | Language for the dev rules and CLAUDE.md (default: en) |
| `--force` | Take our version of every file, no questions asked (yours is kept in `.claude/.upgrades/`) |
| `--keep-mine` | Keep your version of every file you edited, no questions asked |
| `--tracker beads\|youtrack` | Task tracker, answered without the question (default: the project's own, else asked, else beads). With `youtrack` also `--youtrack-url URL` and `--youtrack-project ID`; the token is never a flag — set `YOUTRACK_TOKEN` in the environment |
| `--install-beads` | Install the beads CLI without asking (default: ask, and install nothing when nobody can answer) |
| `--project-only` | Install only what a plugin cannot carry — beads, rules, CLAUDE.md, project memory (`.memory/`, `settings.local.json`) — and hand hooks, agents and skills over to the plugin. This is what `/claude-protocol:init` and `/claude-protocol:upgrade` run |
| `--no-agents-md` | Do not keep our block in `AGENTS.md`; an existing block is taken out, the rest of the file stays. Remembered: later upgrades, `--all` included, keep it out |
| `--agents-md` | Put the `AGENTS.md` block back after `--no-agents-md` |
| `--shared-memory CHOICE` | Shared memory for every project on this machine, answered without the question: `existing <url>`, `new` (private `<login>/claude-memory` via gh), `local` (folder without git), `never`. Asked once per machine; the answer is kept in `~/.claude/claude-protocol.json` |

### Local development (before npm publish)

```bash
cd /path/to/claude-protocol && npm link
npx claude-protocol init  # works in any project
```

## Upgrade

Existing projects upgrade safely: only claude-protocol's own artifacts are
cleaned up, and every removal is backed up first.

When a file you edited also changed on our side, the upgrade asks — per file,
with a diff on request, and `K`/`T` to answer for all the rest at once. The
version you do not choose is kept next to the file under `.claude/.upgrades/`,
so nothing you wrote is ever lost. Where no one can answer — batch upgrades,
CI, an agent driving the CLI — your files are kept and ours are saved beside
them. `--force` and `--keep-mine` answer for every file up front.

**CLAUDE.md is different: it is yours, and only a marked block inside it is
ours.** Everything between `<!-- claude-protocol:begin -->` and
`<!-- claude-protocol:end -->` is replaced on upgrade; the project overview,
tech stack and current state around it are never read, never rewritten. A
project installed before the markers existed is asked once — with a diff —
whether to mark the block it already carries. Say no and nothing changes: the
current template lands in `.claude/.upgrades/CLAUDE.md`, exactly as before.

### Preview (recommended first)

```bash
npx claude-protocol@latest upgrade --dry-run
```

Prints the exact list of files, directories, and settings-hook entries that
would change, and writes nothing at all — every line of the preview is
prefixed `[DRY-RUN]`.

### Apply

```bash
npx claude-protocol@latest upgrade
```

Runs the init flow and then strips obsolete artifacts. Every removal is
backed up under `.claude/.upgrades/<UTC-timestamp>/` so you can roll back by
copying files out of the backup directory.

### Batch (multiple projects)

```bash
npx claude-protocol@latest upgrade --all /path/to/parent
```

Iterates every direct subdirectory of the parent that contains a `.beads/`
folder or a `.claude/protocol.json` and upgrades each one, keeping its own
tracker (`--tracker` and the `--youtrack-*` flags are refused with `--all`). Combine with `--dry-run` to audit before
applying.

### Rollback

The backup directory `.claude/.upgrades/<timestamp>/obsolete/` mirrors the
project tree. Copy the file(s) you want back into place. Nothing is ever
hard-deleted.

## Workflow

### Every task goes through beads

```
Plan → Size check → Create beads → bd ready → Dispatch → Worktree → PR → Merge → Close
```

**Size check** runs automatically before creating beads:
- More than 3 files or multiple domains (DB + API + frontend) → epic with children
- More than 50 lines estimated → consider splitting
- Otherwise → single bead

One bead = one worktree = one PR = one reviewable diff.

### Parallel work

```bash
bd dep add TASK-2 TASK-1    # TASK-2 is blocked by TASK-1
bd close TASK-1              # TASK-2 becomes ready
bd ready                     # shows all unblocked tasks
```

Orchestrator dispatches all ready tasks in parallel via `Task()`.

### Quick fix

For changes under 10 lines on a feature branch. Hard blocked on main.

```bash
git checkout -b fix-typo     # must be off main
# edit → commit
```

### Completion verification

A subagent whose last message has a line starting with `BEAD {ID} COMPLETE` is
sent back to work, in every permission mode, unless:
- the `Checklist:` section has items and every one is `[x]`
- the `Worktree:` line names the top directory of a linked git worktree (not
  the main checkout, not a directory inside one)
- that worktree has nothing uncommitted
- its branch is on origin at the worktree's commit (skipped when there is no
  origin or it cannot be reached)

### Reviewing a bead

When an implementer leaves `AWAITING REVIEW`, hand the work to the
`code-reviewer` agent, or run the skill yourself: `/bead-review` after an `npx`
install, `/claude-protocol:bead-review` with the plugin. Both follow one
procedure, the skill's `SKILL.md`: read the project's rules and the bead, pin
the base and head SHAs, read the change and the code around it, run what the
verdict depends on, then report. After an `npx` install the skill is in
`.claude/skills/bead-review/`; the plugin keeps it in its own
`templates/skills/bead-review/`.

The report names the head SHA it checked and ends in `changes needed` or `no
blocking findings`. Findings are numbered R1, R2… and keep their numbers on a
re-review. Defects carry a priority and are kept apart from questions and
optional suggestions, and each one cites `file:line` or a command with its
output. The reviewer changes no code and posts to the PR or the bead only when
asked. It never merges or closes anything: the user closes the bead after
merging. The report comes in the language of the conversation; the finding
numbers, priorities, verdict and the other keywords stay in English, so that a
re-review can match them.

Requests that work:

```
Review bead proj-42, PR #57.
Review proj-42 on main...bd-proj-42 at 3f2c1ab. npm test passes.
Review proj-42, commits 1a2b3c4..3f2c1ab.
Re-review proj-42 at 9e81d04. Previous report above; R1, R3 fixed, R2 disputed.
```

A range that starts with a branch name (`main...bd-proj-42`, and
`main..bd-proj-42` too) is reviewed from the point where the branches split;
otherwise everything `main` gained after the work began would look deleted by
the implementer. A range of two commit SHAs is taken as given.

A lead or an implementer asking for a review can fill in the form in the
skill's `handoff.md`. The skill is called `bead-review`,
not `code-review`, so that it does not replace Claude Code's own
`/code-review`. Apart from one short section, nothing in it is specific to
Claude Code, so an agent that reads the same SKILL.md format, such as Codex,
can follow it too.

## Hooks

| Hook | Event | Enforcement |
|------|-------|-------------|
| bash-guard | PreToolUse (Bash) | Blocks raw `git worktree add`. Requires description on `bd create`. Validates epic close (all children done, PR merged). Every command in a chain is checked, not just the first; agents are checked too. |
| validate-completion | SubagentStop | Holds a completion report (`BEAD <id> COMPLETE` or `TASK <id> COMPLETE`) to the facts: checklist ticked, worktree committed, branch pushed. Blocks in every permission mode. |
| session-start | SessionStart | Beads in progress, ready, blocked and stale; worktrees of merged branches, open PRs, a `bd` older than the rules need, a newer claude-protocol; pulls the shared memory. |
| memory-pointer | SubagentStart | `.claude/executor.md` for agents that write code (not code-reviewer, merge-supervisor, Explore, Plan), and one line for each agent: where the project memory (`.memory/MEMORY.md` of the main checkout) and the shared memory are. Silent when there is neither. |
| update-check | — | Not a hook: the helper `session-start` spawns so the version check gets a time limit of its own. Answer cached for a day; silent on any failure. |
| hook-utils | — | Shared utilities: project-dir resolution, command splitting, deny/ask/block, execCommand, `selectTracker()`. |
| tracker-beads | — | Not a hook: the beads adapter. The task lists, the bash checks, worktree naming and the `bd` version warning live here; the hooks above know only its interface. |

**In a project without `.beads/`, the enforcement hooks stand down.** They act
on a bead lifecycle that is not there, and refusing `git worktree add` in a
repository that never asked for any of this is not their call. It matters for a
plugin installed at user scope, which is loaded for every project you open.

Installed from npm, hook commands resolve `.claude/hooks/` from
`CLAUDE_PROJECT_DIR` rather than a relative path: a hook process inherits the
working directory of the last Bash call, so a relative path stops resolving as
soon as work moves into a subdirectory — and Claude Code reports that as
non-blocking, leaving the hook silently absent. Installed as a plugin, Claude
Code resolves them itself from `hooks/hooks.json` through
`CLAUDE_PLUGIN_ROOT`, and none of that wiring is written into your project.

## Dev Rules

Included by default. Skip with `--no-rules`. Russian version: `npx claude-protocol init --lang ru`.

| Rule | What it does |
|------|-------------|
| pre-code-workflow | Trigger-based: three gates before touching code — entry points and an understanding table, reuse-or-write with `file:line` risks, a 7–15 item plan with an explicit out-of-scope section. Hands off to beads-workflow once the plan is accepted. |
| implementation-standard | Applies while writing code. Metrics (function < 30 lines, class < 200, nesting < 4). Rule of 3 alternatives. Self-review with `/simplify` trigger. |
| communication-style | Trigger-based: fires before every reply. Plain words over jargon, explain a term at first use, numbers instead of adjectives. |
| debugging-standard | Trigger-based: "the same error survived a deliberate fix" → stop repeating, search memory, read the source, then three alternatives. |
| logging-standard | Trigger-based: "creating API endpoint → add logging". Covers external calls, payments, auth, background jobs. Sentry + Seq. |
| tdd-workflow | Trigger-based: "new function → write test first". RED → GREEN → REFACTOR cycle. Clear exceptions (configs, DTOs, migrations). |
| resilience-standard | Trigger-based: "calling external API → what if timeout/5xx?". Covers DB, payments, files, background jobs. Strategies: retry, fallback, circuit breaker, compensation. |
| shell-and-files | Trigger-based: shell commands and script edits. Scripts with backslashes go to a file, not a heredoc; mixed line endings stay as they are; `&&` between dependent steps; find before reading; secrets never printed; long runs awaited with a timeout. |
| shell-windows | Read only under Git Bash or PowerShell on Windows: MSYS path conversion, CRLF from Python text mode and `sed -i`, quotes in `git commit` from PowerShell, .NET ignoring `cd`. |

## FAQ

**Q: `bd init` hangs during installation.**
A: Dolt server is not running. Bootstrap creates `.beads/` manually after 15s timeout. Run `bd init` later when Dolt is available, or use SQLite backend.

**Q: Hooks don't work after installation.**
A: Restart Claude Code. Hooks load from `settings.json` at startup.

**Q: Claude invents commands like `bd export`.**
A: `beads-workflow.md` includes a full command reference table. If Claude still invents commands, it didn't read the rules — check that `.claude/rules/` exists.

**Q: What happens if I run `init` again after updating claude-protocol?**
A: Rules, agents and skills you edited become a question, one file at a time, with a diff on request; the version you do not pick is kept under `.claude/.upgrades/`. Hooks are always updated. In CLAUDE.md only our marked block is refreshed — the rest of the file stays yours. `--force` and `--keep-mine` answer for everything up front.

**Q: Can I use this without Dolt?**
A: Yes. Beads works with SQLite by default. Dolt adds version history and branching for the task database.

**Q: Where does memory live, and how does it get to another machine?**
A: Project memory is `.memory/` in the project: a private repository commits it, a public one ignores it and keeps it local. Shared memory is `~/.claude/shared-memory`. When it is a git repository, it is pushed after each write and pulled at session start; on a new machine connect the same repository: `npx claude-protocol init --shared-memory existing <url>`.

**Q: I answered "not now". How do I set up shared memory later?**
A: The question is not asked again, but the flag works: `npx claude-protocol init --shared-memory new` (or `existing <url>`, `local`). Once shared memory is set up, the flag is ignored.

**Q: Does this work in Codex, Cursor or another tool that reads `AGENTS.md`?**
A: Partly. Our block in `AGENTS.md` tells such a tool to read `CLAUDE.md`, the rules and the project memory, so it gets the same instructions. Hooks are a Claude Code feature and do not run there: no completion-report check, no bash-guard bans, no task list at session start. The rules stay a request the model may skip. GLM used through Claude Code (only the model address is swapped) is a different case: Claude Code reads `CLAUDE.md` and runs the hooks as usual, and `AGENTS.md` is not needed.

**Q: What happened to `bd remember`?**
A: The rules no longer use it. Lessons go to project or shared memory, as the block in `~/.claude/CLAUDE.md` says; that block is written once shared memory is set up, and without it lessons go to project memory. init and upgrade copy every `bd memories` entry into `.memory/`; bd keeps its own copy as a backup.

## Credits

- [The Claude Protocol](https://github.com/AvivK5498/The-Claude-Protocol) by Aviv Kaplan — original project
- [beads](https://github.com/steveyegge/beads) by Steve Yegge — git-native task tracking
- [`/simplify`](https://github.com/anthropics/claude-code-skills) by Boris Cherny — code simplification skill

## License

MIT
