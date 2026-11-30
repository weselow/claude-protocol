'use strict';

// The beads tracker, as the hooks see it.
//
// The hooks know a tracker only through the fields exported at the bottom;
// hook-utils' selectTracker() picks one. A second tracker is a second file
// next to this one, tracker-<name>.cjs, with the same fields:
//
//   name                 'beads'
//   missingHint          what session-start says in a project-installed copy
//                        that finds no tracker here
//   detect(projectDir)   true when this project tracks its work here
//   checkCommand(segment)
//                        bash-guard: the reason to refuse one command of a
//                        chain, or '' to let it through. Applies to agents too.
//   sessionWarnings()    session-start: a promise of lines about the tracker
//                        itself
//   readTaskLists()      session-start: a promise of the lists to show
//   reportTaskLists(lists, output)
//   worktreeTask(entry)  session-start: the task id a worktree's name points
//                        at ('' for none), or null when it is not a task
//                        worktree; entry is { path, branch }
//   confirmTasks(ids)    a promise of a Map of id -> task for the ids the
//                        tracker confirms; a task has at least id and status
//   mergedTaskLines(task)
//                        what to say about the task of a merged worktree
//   showCommand(id)      the command that shows a task, for messages
//   worktreeExample      a task worktree path, for messages
//
// sessionWarnings, readTaskLists and confirmTasks ask the tracker itself, so
// they return promises: Node has no synchronous HTTP, and a tracker behind a
// REST API could not answer otherwise. checkCommand stays synchronous —
// bash-guard decides before the command runs.

const fs = require('fs');
const path = require('path');
const {
  execCommand, execCommandJSON, execCommandJSONAsync,
  parseBdVersion, versionBelow, BD_MIN_VERSION,
} = require('./hook-utils.cjs');

// What a bead id is made of: letters, digits, '.', '_' and '-', and a letter
// may be of any alphabet — bd takes its prefix from the directory name.
const BEAD_ID = /^[\p{L}\p{N}._-]+$/u;
// A cold embedded dolt takes 5-20 s a call (reported from another project),
// and execCommand's 10 s default dropped a list without a word. The output
// grows with the beads, whole descriptions included, hence the larger buffer.
const BD_LIST_OPTIONS = { timeout: 30000, maxBuffer: 64 * 1024 * 1024 };
// The most beads a list is asked for; `bd blocked` takes no limit.
const LIST_LIMIT = 50;
// name and hint make the heading, `shown` is how many beads are printed, and
// `note` adds what matters about a bead in that list.
const TASK_LISTS = [
  {
    name: 'In Progress', hint: 'resume these', shown: 5,
    args: ['list', '--status', 'in_progress'], limited: true,
  },
  { name: 'Ready', hint: 'no blockers', shown: 5, args: ['ready'], limited: true },
  { name: 'Blocked', shown: 3, args: ['blocked'], note: blockedBy },
  {
    name: 'Stale', hint: 'no activity in 3 days', shown: 3,
    args: ['stale', '--days', '3'], limited: true, note: staleStatus,
  },
];

function detect(projectDir) {
  return fs.existsSync(path.join(projectDir, '.beads'));
}

// ---------------------------------------------------------------------------
// bash-guard
// ---------------------------------------------------------------------------

function checkCommand(segment) {
  if (mentionsGit(segment) && addsWorktree(segment)) return WORKTREE_ADD_REASON;
  const words = segment.split(/\s+/).filter(Boolean);
  if (words[0] === 'bd') return checkBd(segment, words.slice(1));
  return '';
}

// git itself: git, git.exe, or a path to either.
const GIT_PROGRAM = /^(?:.*[\/\\])?git(?:\.exe)?$/i;
// The words `worktree add` in a row, either of them maybe in quotes.
const WORKTREE_ADD = /(?:^|[\s"'])worktree["']?\s+["']?add(?=["'\s]|$)/;
// An alias that stands for worktree: git -c alias.w=worktree w add, or one
// set for later: git config alias.w worktree.
const WORKTREE_ALIAS = /alias\.[^=\s]+[=\s]+["']?worktree(?![\w-])/;
// Quoted text, read left to right, so the apostrophe in "O'Brien" opens nothing.
const QUOTED = /"([^"]*)"|'([^']*)'/g;
// Double-quoted text the shell runs commands from: $(...) or backticks.
const RUNS_COMMAND = /\$\(|`/;
// The body of `cat <<EOF` — the way a commit message goes into "$(...)".
const CAT_HEREDOC =
  /\bcat\s+<<-?[ \t]*(['"]?)(\w+)\1[^\n]*\n[\s\S]*?\n[ \t]*\2[ \t]*(?=\n|$)/g;

/**
 * Double-quoted text holding $(...) or backticks: the commands the shell
 * runs from it, with `cat <<EOF` bodies left out; null for other quoted text.
 */
function substitutedCommands(dq) {
  return dq !== undefined && RUNS_COMMAND.test(dq)
    ? ` ${dq.replace(CAT_HEREDOC, ' ')} `
    : null;
}

/**
 * Whether git runs in this command: as its first word, after GIT_DIR=x,
 * `command` or `env`, inside $(...). Quoted text does not count — that is
 * `echo "git worktree add"` — unless the quotes hold just a path to git.
 */
function mentionsGit(segment) {
  const unquoted = segment.replace(QUOTED, (m, dq, sq) =>
    substitutedCommands(dq) ?? (GIT_PROGRAM.test(dq ?? sq) ? ' git ' : ' '));
  return unquoted.split(/[\s()`$]+/).some(word => GIT_PROGRAM.test(word));
}

/**
 * Raw `git worktree add` creates a shadow .beads/ (process leak, data loss).
 * git's own options are not parsed: -C, -c, --git-dir and their quoted values
 * come in too many forms, and a missed form let the command through. Any
 * command running git with the words `worktree add` in a row is refused.
 * Quoted text with a space in it is left out: `git commit -m "... worktree
 * add ..."`, `git grep "worktree add"` pass. Not so for double quotes with
 * $(...) or backticks, which the shell runs: `echo "$(git worktree add x)"`
 * is refused, a `cat <<EOF` commit message inside them passes. `git -C worktree add file` is
 * refused, which costs one turn. `git worktree remove`/`prune`/`list` and
 * names with "add" in them pass.
 */
function addsWorktree(segment) {
  const unquoted = segment.replace(QUOTED, (m, dq) =>
    substitutedCommands(dq) ?? (/\s/.test(m) ? ' x ' : m));
  return WORKTREE_ADD.test(unquoted)
    || WORKTREE_ALIAS.test(segment);
}

const WORKTREE_ADD_REASON =
  'git worktree add is blocked — use `bd worktree create` instead.\n\n' +
  'Raw `git worktree add` creates a shadow .beads/ copy (process leak, data loss).\n' +
  'For removing worktrees, raw `git worktree remove` is allowed ' +
  '(bd worktree remove is broken on Windows, see u51).';

/** bd validation: descriptions on create, epic integrity on close. */
function checkBd(segment, args) {
  const subCmd = args[0] || '';
  if ((subCmd === 'create' || subCmd === 'new')
      && !segment.includes('-d ') && !segment.includes('--description ')
      && !segment.includes('--description=')) {
    return 'bd create requires description (-d or --description) for supervisor context.';
  }
  if (subCmd === 'close') return checkEpicClose(segment);
  return '';
}

/** Epic close: branch must be merged, children must be done. */
function checkEpicClose(segment) {
  if (/--force/.test(segment)) return '';

  const closeMatch = segment.match(/bd\s+close\s+([A-Za-z0-9._-]+)/);
  if (!closeMatch) return '';
  const closeId = closeMatch[1];
  return unmergedBranch(closeId) || incompleteChildren(closeId);
}

function unmergedBranch(closeId) {
  const branch = `bd-${closeId}`;
  if (!execCommand('git', ['remote', 'get-url', 'origin'])) return '';
  if (!execCommand('git', ['ls-remote', '--heads', 'origin', branch])) return '';
  const mergedPr = execCommand('gh', [
    'pr', 'list', '--head', branch, '--state', 'merged',
    '--json', 'number', '--jq', '.[0].number',
  ]);
  if (mergedPr) return '';
  return `Cannot close bead '${closeId}' — branch '${branch}' has no merged PR. ` +
    `Create and merge a PR first, or use 'bd close ${closeId} --force' to override.`;
}

function incompleteChildren(closeId) {
  const beadData = execCommandJSON('bd', ['show', closeId, '--json']);
  const issueType = beadData && beadData[0] ? (beadData[0].issue_type || '') : '';
  if (issueType !== 'epic') return '';

  const allBeads = execCommandJSON('bd', ['list', '--json']);
  if (!Array.isArray(allBeads)) return '';

  const prefix = closeId + '.';
  const incomplete = allBeads.filter(
    b => b.id && b.id.startsWith(prefix) && b.status !== 'done' && b.status !== 'closed'
  );
  if (incomplete.length === 0) return '';
  const list = incomplete.map(b => `${b.id} (${b.status})`).join(', ');
  return `Cannot close epic '${closeId}' - has ${incomplete.length} incomplete children: ${list}. ` +
    'Mark all children as done first.';
}

// ---------------------------------------------------------------------------
// session-start
// ---------------------------------------------------------------------------

/**
 * A bd older than the rules rely on does not announce itself: it fails one
 * command at a time with "unknown command" in the middle of a task. One line
 * here is the explanation. Silent when bd cannot be read at all — an
 * unreadable version is not evidence of an old one.
 *
 * Also teaches execCommand whether bd is a .cmd wrapper, so the list queries
 * go the right way on the first try: call it before readTaskLists.
 */
async function sessionWarnings() {
  const found = parseBdVersion(execCommand('bd', ['version']) || '');
  if (!versionBelow(found, BD_MIN_VERSION)) return [];
  return [
    `WARNING: bd ${found} is older than ${BD_MIN_VERSION}, which the rules rely on`,
    '   (bd worktree, bd prime).',
    '   Update it: npm install -g @beads/bd@latest',
    '',
  ];
}

/**
 * The lists, all asked at once: warm, each call takes up to a few seconds,
 * and one after another they added up. A list bd did not answer comes back
 * with `beads: null`, which is not the same as an empty one.
 */
function readTaskLists() {
  return Promise.all(TASK_LISTS.map(async (list) => {
    const found = await execCommandJSONAsync('bd', listQuery(list), BD_LIST_OPTIONS);
    const beads = Array.isArray(found)
      ? found.filter(bead => bead && typeof bead.id === 'string')
      : null;
    return { ...list, beads };
  }));
}

function listQuery(list) {
  const limit = list.limited ? ['--limit', String(LIST_LIMIT)] : [];
  return [...list.args, ...limit, '--json'];
}

/**
 * The lists that have beads in them, then what the rest amounts to. Empty
 * lists and lists bd did not answer look the same on the page unless someone
 * says which is which, and silence from bd used to read as an empty board.
 */
function reportTaskLists(lists, output) {
  output.push('## Task Status', '');
  for (const list of lists) {
    if (list.beads && list.beads.length > 0) output.push(...listLines(list), '');
  }

  const unanswered = lists.filter(list => !list.beads);
  if (unanswered.length === lists.length) {
    warnBdSilent(output);
  } else if (unanswered.length > 0) {
    const names = unanswered.map(list => list.name).join(', ');
    const which = unanswered.length === 1 ? `the ${names} list` : `the ${names} lists`;
    output.push(`WARNING: bd did not answer for ${which} — missing, not empty.`, '');
  } else if (lists.every(list => list.beads.length === 0)) {
    output.push('No beads in progress, ready, blocked or stale.');
    output.push('   Create one with: bd create "Task title" -d "Description"', '');
  }
}

function warnBdSilent(output) {
  output.push('WARNING: bd answered none of the task-list queries, so the lists are');
  output.push('   missing — which says nothing about whether there are beads. Check');
  output.push('   that bd works here: bd list --status in_progress');
  output.push('');
}

function listLines(list) {
  const title = list.hint ? `${list.name} (${list.hint})` : list.name;
  const shown = list.beads.slice(0, list.shown);
  const lines = [`### ${title}:`, ...shown.map(bead => beadLine(bead, list.note))];
  const rest = list.beads.length - shown.length;
  if (rest > 0) {
    // A list as long as the limit may well go on.
    const more = list.limited && list.beads.length >= LIST_LIMIT ? `${rest}+` : `${rest}`;
    lines.push(`  ... ${more} more: bd ${list.args.join(' ')}`);
  }
  return lines;
}

function beadLine(bead, note) {
  const priority = Number.isInteger(bead.priority) ? ` [P${bead.priority}]` : '';
  const title = String(bead.title || '').replace(/\s+/g, ' ').trim();
  const extra = note ? note(bead) : '';
  return `  ${bead.id}${priority} ${title}${extra ? ` — ${extra}` : ''}`;
}

function blockedBy(bead) {
  const ids = Array.isArray(bead.blocked_by)
    ? bead.blocked_by.filter(id => typeof id === 'string')
    : [];
  return ids.length > 0 ? `blocked by ${ids.join(', ')}` : '';
}

function staleStatus(bead) {
  return typeof bead.status === 'string' ? bead.status : '';
}

/** A .worktrees/bd-* worktree on a branch; bd-<id> names its bead's guessed id. */
function worktreeTask({ path: where, branch }) {
  if (!where.includes('.worktrees/bd-') || branch === '') return null;
  return branch.startsWith('bd-') ? branch.slice('bd-'.length) : '';
}

/**
 * The beads bd knows by exactly these ids, one `bd show` for all of them.
 *
 * A worktree's name is only a guess at its bead's id: in a project whose ids
 * carry a prefix, bd-219 is not the id of anything. And `bd show` answers a
 * partial id with whatever bead it matches, so a bead counts only when its id
 * comes back unchanged.
 *
 * A branch name may also hold what no id does. Such a guess is not asked
 * about, so one odd name does not cost the others their answer.
 */
async function confirmTasks(guesses) {
  const ids = guesses.filter(guess => BEAD_ID.test(guess));
  const beads = new Map();
  if (ids.length === 0) return beads;

  const found = execCommandJSON('bd', ['show', '--json', '--', ...ids]);
  for (const bead of (Array.isArray(found) ? found : [])) {
    if (bead && ids.includes(bead.id) && typeof bead.status === 'string') {
      beads.set(bead.id, bead);
    }
  }
  return beads;
}

function mergedTaskLines(bead) {
  if (!bead) {
    return [
      '   bd did not confirm which bead it belongs to — look the bead up and',
      '   close it if it is still open.',
    ];
  }
  if (bead.status === 'closed') return [];
  return [`   Its bead ${bead.id} is still ${bead.status}: bd close "${bead.id}"`];
}

module.exports = {
  name: 'beads',
  missingHint: "No .beads directory found. Run 'bd init' to initialize.",
  detect,
  checkCommand,
  sessionWarnings,
  readTaskLists,
  reportTaskLists,
  worktreeTask,
  confirmTasks,
  mergedTaskLines,
  showCommand: (id) => `bd show ${id}`,
  worktreeExample: '.worktrees/bd-{BEAD_ID}',
};
