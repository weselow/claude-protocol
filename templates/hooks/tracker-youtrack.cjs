'use strict';

// The YouTrack tracker, as the hooks see it. Same fields as tracker-beads.cjs,
// which describes each of them.
//
// Agents work YouTrack through its MCP server; the hooks have no MCP client,
// so they ask the REST API themselves: the url and project from
// .claude/protocol.json (youtrack.{url,project}), the token from
// YOUTRACK_TOKEN. A session start never waits on it for long: no token, no
// settings, no network or a refusal each come down to one line.
//
// Not done here on purpose: refusing to close an epic with open children.
// Issues are closed through mcp__youtrack__update_issue, which bash-guard never
// sees; that check would need a hook of its own on the MCP tool.

const { getProjectDir, protocolSettings } = require('./hook-utils.cjs');

const TOKEN_ENV = 'YOUTRACK_TOKEN';
// The whole wait a session start may spend on YouTrack: the lists are asked
// at once, so this is also the most any one of them takes.
const TIMEOUT_MS = 4000;
const LIST_LIMIT = 50;
const FIELDS = 'idReadable,summary,resolved,customFields(name,value(name))';
// An issue id: the project's short name, a dash, a number.
const ISSUE_ID = /^[A-Za-z][A-Za-z0-9_]*-\d+$/;
const TASK_LISTS = [
  { name: 'In Progress', hint: 'resume these', shown: 5, query: 'State: {In Progress}' },
  { name: 'To Verify', hint: 'waiting for review', shown: 5, query: 'State: {To Verify}' },
  { name: 'Ready', hint: 'no "depends on" links', shown: 5, query: '#Unresolved has: -{depends on}' },
];

function detect(projectDir) {
  return protocolSettings(projectDir).tracker === 'youtrack';
}

/**
 * Where to ask and with what, or { problem } — the one line to print instead.
 */
function connection() {
  const settings = protocolSettings(getProjectDir()).youtrack || {};
  const url = typeof settings.url === 'string' ? settings.url.replace(/\/+$/, '') : '';
  const project = typeof settings.project === 'string' ? settings.project : '';
  if (!url || !project) {
    return { problem: 'YouTrack task lists not shown: .claude/protocol.json has no youtrack url or project (rerun the installer with --tracker youtrack).' };
  }
  const token = process.env[TOKEN_ENV];
  if (!token) {
    return { problem: `YouTrack task lists not shown: ${TOKEN_ENV} is not set in this environment.` };
  }
  return { url, project, token };
}

const TICK_MS = 200;

/**
 * An abort signal after TIMEOUT_MS of time the event loop was free. The lists
 * are asked before session-start runs gh and git synchronously; while those
 * block the loop the request cannot even be sent, and that time is not
 * YouTrack's. A tick that comes late counts as at most two ticks, so once the
 * session awaits the answer it still waits TIMEOUT_MS at most.
 */
function freeTimeTimeout() {
  const controller = new AbortController();
  let spent = 0;
  let last = performance.now();
  const timer = setInterval(() => {
    const now = performance.now();
    spent += Math.min(now - last, 2 * TICK_MS);
    last = now;
    if (spent >= TIMEOUT_MS) {
      clearInterval(timer);
      controller.abort(new DOMException('YouTrack did not answer', 'TimeoutError'));
    }
  }, TICK_MS);
  return { signal: controller.signal, clear: () => clearInterval(timer) };
}

/** GET an API path; the parsed body, or throws with what went wrong. */
async function getJson(conn, apiPath, params) {
  const query = new URLSearchParams({ fields: FIELDS, ...params });
  const timeout = freeTimeTimeout();
  try {
    const response = await fetch(`${conn.url}/api/${apiPath}?${query}`, {
      headers: { Authorization: `Bearer ${conn.token}`, Accept: 'application/json' },
      signal: timeout.signal,
    });
    if (!response.ok) {
      const error = new Error(`HTTP ${response.status}`);
      error.status = response.status;
      throw error;
    }
    return await response.json();
  } finally {
    timeout.clear();
  }
}

function describeFailure(err) {
  if (err && err.status) return `HTTP ${err.status}`;
  if (err && (err.name === 'TimeoutError' || err.name === 'AbortError')) {
    return `no answer in ${TIMEOUT_MS / 1000} s`;
  }
  return 'no connection';
}

// ---------------------------------------------------------------------------
// session-start
// ---------------------------------------------------------------------------

async function sessionWarnings() {
  return [];
}

/**
 * The lists, all asked at once, or { problem } when they could not be asked
 * or YouTrack did not answer — then none is shown: missing, not empty.
 */
async function readTaskLists() {
  const conn = connection();
  if (conn.problem) return { problem: conn.problem };
  try {
    const lists = await Promise.all(TASK_LISTS.map(async (list) => {
      const found = await getJson(conn, 'issues', {
        query: `project: ${conn.project} ${list.query}`, $top: String(LIST_LIMIT),
      });
      return { ...list, issues: Array.isArray(found) ? found.filter(isIssue) : [] };
    }));
    return { lists: withoutRepeats(lists) };
  } catch (err) {
    return {
      problem: `WARNING: YouTrack did not answer at ${conn.url} (${describeFailure(err)}) — `
        + 'the task lists are missing, not empty.',
    };
  }
}

function isIssue(issue) {
  return issue && typeof issue.idReadable === 'string';
}

/** An issue in progress or to verify is not also ready to start. */
function withoutRepeats(lists) {
  const busy = new Set(lists.filter(list => list.name !== 'Ready')
    .flatMap(list => list.issues.map(issue => issue.idReadable)));
  return lists.map(list => (list.name === 'Ready'
    ? { ...list, issues: list.issues.filter(issue => !busy.has(issue.idReadable)) }
    : list));
}

function reportTaskLists(answer, output) {
  output.push('## Task Status', '');
  if (answer.problem) {
    output.push(answer.problem, '');
    return;
  }
  for (const list of answer.lists) {
    if (list.issues.length > 0) output.push(...listLines(list), '');
  }
  if (answer.lists.every(list => list.issues.length === 0)) {
    output.push('No YouTrack issues in progress, to verify or ready.', '');
  }
}

function listLines(list) {
  const shown = list.issues.slice(0, list.shown);
  const lines = [`### ${list.name} (${list.hint}):`, ...shown.map(issueLine)];
  const rest = list.issues.length - shown.length;
  if (rest > 0) {
    const more = list.issues.length >= LIST_LIMIT ? `${rest}+` : `${rest}`;
    lines.push(`  ... ${more} more: search_issues "${list.query}"`);
  }
  return lines;
}

function issueLine(issue) {
  const summary = String(issue.summary || '').replace(/\s+/g, ' ').trim();
  return `  ${issue.idReadable} ${summary}`;
}

/**
 * A worktree under .worktrees/ on a branch; its name — <ID>, or bd-<ID> left
 * from beads habits — is the issue's guessed id, '' when it is not one.
 */
function worktreeTask({ path: where, branch }) {
  const match = /\/\.worktrees\/([^/]+)\/?$/.exec(where.replace(/\\/g, '/'));
  if (!match || branch === '') return null;
  const name = match[1].replace(/^bd-/, '');
  return ISSUE_ID.test(name) ? name : '';
}

/**
 * The issues YouTrack knows by exactly these ids, each asked on its own and
 * all at once. Nothing is confirmed without a token or a connection.
 */
async function confirmTasks(guesses) {
  const tasks = new Map();
  const ids = [...new Set(guesses.filter(guess => ISSUE_ID.test(guess)))];
  const conn = connection();
  if (ids.length === 0 || conn.problem) return tasks;

  const found = await Promise.all(ids.map(id =>
    getJson(conn, `issues/${encodeURIComponent(id)}`, {}).catch(() => null)));
  for (const issue of found) {
    if (isIssue(issue) && ids.includes(issue.idReadable)) {
      tasks.set(issue.idReadable, { id: issue.idReadable, status: issueStatus(issue) });
    }
  }
  return tasks;
}

/** 'resolved' for a resolved issue, else its State, else 'unresolved'. */
function issueStatus(issue) {
  if (issue.resolved) return 'resolved';
  const fields = Array.isArray(issue.customFields) ? issue.customFields : [];
  const state = fields.find(field => field && field.name === 'State');
  const name = state && state.value && state.value.name;
  return typeof name === 'string' && name ? name : 'unresolved';
}

function mergedTaskLines(task) {
  if (!task) {
    return [
      '   YouTrack did not confirm which issue it belongs to — look the issue up',
      '   and set it Done if it is still open.',
    ];
  }
  if (task.status === 'resolved') return [];
  return [`   Its issue ${task.id} is still ${task.status}: update_issue ${task.id} State Done`];
}

module.exports = {
  name: 'youtrack',
  missingHint: 'No YouTrack settings found in .claude/protocol.json. Run the installer with --tracker youtrack.',
  detect,
  // The worktree ban guards .beads/, and there is no bd here.
  checkCommand: () => '',
  sessionWarnings,
  readTaskLists,
  reportTaskLists,
  worktreeTask,
  confirmTasks,
  mergedTaskLines,
  showCommand: (id) => `get_issue ${id}`,
  worktreeExample: '.worktrees/{ID}',
  TIMEOUT_MS,
};
