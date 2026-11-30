import { describe, it, expect, beforeAll, afterAll, beforeEach, afterEach } from 'vitest';
import http from 'http';
import fs from 'fs';
import os from 'os';
import path from 'path';

// The YouTrack adapter talks to the REST API, so these tests run it in this
// process against a local server that answers like YouTrack does.

const youtrack = require('../../templates/hooks/tracker-youtrack.cjs');

let server;
let baseUrl;
const requests = [];
let respond = () => [200, []];

beforeAll(async () => {
  server = http.createServer((req, res) => {
    requests.push({ url: decodeURIComponent(req.url.replace(/\+/g, ' ')), auth: req.headers.authorization });
    const [status, body] = respond(new URL(req.url, 'http://x'));
    if (status === 'hang') return;
    res.writeHead(status, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(body));
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  baseUrl = `http://127.0.0.1:${server.address().port}`;
});

afterAll(() => new Promise(resolve => {
  server.closeAllConnections();
  server.close(resolve);
}));

const saved = {};
beforeEach(() => {
  requests.length = 0;
  respond = () => [200, []];
  for (const name of ['CLAUDE_PROJECT_DIR', 'YOUTRACK_TOKEN']) saved[name] = process.env[name];
});
afterEach(() => {
  for (const [name, value] of Object.entries(saved)) {
    if (value === undefined) delete process.env[name];
    else process.env[name] = value;
  }
});

/** A project on YouTrack, with the environment pointing at it. */
function useProject({ url = baseUrl, project = 'DEMO', token = 'secret' } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'tracker-youtrack-'));
  fs.mkdirSync(path.join(dir, '.claude'));
  fs.writeFileSync(path.join(dir, '.claude', 'protocol.json'),
    JSON.stringify({ tracker: 'youtrack', youtrack: { url, project } }));
  process.env.CLAUDE_PROJECT_DIR = dir;
  if (token) process.env.YOUTRACK_TOKEN = token;
  else delete process.env.YOUTRACK_TOKEN;
  return dir;
}

function issue(id, summary, extra = {}) {
  return { idReadable: id, summary, resolved: null, customFields: [], ...extra };
}

async function report() {
  const output = [];
  youtrack.reportTaskLists(await youtrack.readTaskLists(), output);
  return output.join('\n');
}

describe('tracker-youtrack: the task lists', () => {
  // session-start asks for the lists, then runs gh and git synchronously for
  // as long as they take. That time is not YouTrack's: a live server must
  // still be heard once the loop is free again.
  it('does not count time the event loop was blocked against YouTrack', async () => {
    useProject();
    respond = () => [200, [issue('DEMO-7', 'Live issue')]];

    const answer = youtrack.readTaskLists();
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, youtrack.TIMEOUT_MS + 500);
    const output = [];
    youtrack.reportTaskLists(await answer, output);

    expect(output.join('\n')).toContain('DEMO-7 Live issue');
  }, youtrack.TIMEOUT_MS * 3);


  it('lists the issues in progress, to verify and ready, asked with the token', async () => {
    useProject();
    respond = (url) => {
      const query = url.searchParams.get('query');
      if (query.includes('{In Progress}')) return [200, [issue('DEMO-1', 'Doing it')]];
      if (query.includes('{To Verify}')) return [200, [issue('DEMO-2', 'Check me')]];
      return [200, [issue('DEMO-1', 'Doing it'), issue('DEMO-3', 'Next up')]];
    };

    const text = await report();

    expect(text).toContain('DEMO-1 Doing it');
    expect(text).toContain('DEMO-2 Check me');
    expect(text).toContain('DEMO-3 Next up');
    // In progress is not ready to start a second time.
    expect(text.match(/DEMO-1/g)).toHaveLength(1);
    expect(requests).toHaveLength(3);
    expect(requests.every(r => r.auth === 'Bearer secret')).toBe(true);
    const queries = requests.map(r => r.url).join('\n');
    expect(queries).toContain('project: DEMO State: {In Progress}');
    expect(queries).toContain('project: DEMO State: {To Verify}');
    expect(queries).toContain('project: DEMO #Unresolved has: -{depends on}');
  });

  it('says so when there are no issues at all', async () => {
    useProject();
    expect(await report()).toContain('No YouTrack issues in progress, to verify or ready');
  });

  it('says in one line that the token is missing, and asks nothing', async () => {
    useProject({ token: '' });

    const text = await report();

    expect(requests).toHaveLength(0);
    expect(text).toContain('YOUTRACK_TOKEN');
    expect(text.split('\n').filter(line => line.includes('YOUTRACK_TOKEN'))).toHaveLength(1);
  });

  it('says in one line that the settings lack the url or project', async () => {
    useProject({ url: '' });

    const text = await report();

    expect(requests).toHaveLength(0);
    expect(text).toContain('.claude/protocol.json');
  });

  it('does not wait for a server that does not answer', async () => {
    useProject();
    respond = () => ['hang'];
    const started = Date.now();

    const text = await report();

    expect(Date.now() - started).toBeLessThan(youtrack.TIMEOUT_MS + 2000);
    expect(text).toMatch(/YouTrack did not answer/);
    expect(text).toContain('missing, not empty');
  }, 15000);

  it('says the lists are missing when nobody listens at the url', async () => {
    const closed = http.createServer();
    await new Promise(resolve => closed.listen(0, '127.0.0.1', resolve));
    const url = `http://127.0.0.1:${closed.address().port}`;
    await new Promise(resolve => closed.close(resolve));
    useProject({ url });

    expect(await report()).toMatch(/YouTrack did not answer/);
  });

  it('names the status when YouTrack refuses the token', async () => {
    useProject();
    respond = () => [401, { error: 'Unauthorized' }];

    expect(await report()).toMatch(/YouTrack did not answer.*401/);
  });
});

describe('tracker-youtrack: worktrees and merged tasks', () => {
  it('reads the issue id from .worktrees/<ID>, with or without bd-', () => {
    expect(youtrack.worktreeTask({ path: '/r/.worktrees/DEMO-12', branch: 'DEMO-12' })).toBe('DEMO-12');
    expect(youtrack.worktreeTask({ path: '/r/.worktrees/bd-DEMO-12', branch: 'bd-DEMO-12' })).toBe('DEMO-12');
    expect(youtrack.worktreeTask({ path: '/r/.worktrees/spike', branch: 'spike' })).toBe('');
    expect(youtrack.worktreeTask({ path: '/r/.worktrees/DEMO-12', branch: '' })).toBeNull();
    expect(youtrack.worktreeTask({ path: '/r/elsewhere', branch: 'DEMO-12' })).toBeNull();
  });

  it('confirms the issues YouTrack knows, with their state', async () => {
    useProject();
    respond = (url) => {
      if (url.pathname.endsWith('/DEMO-1')) {
        return [200, issue('DEMO-1', 'a', { customFields: [{ name: 'State', value: { name: 'To Verify' } }] })];
      }
      if (url.pathname.endsWith('/DEMO-2')) return [200, issue('DEMO-2', 'b', { resolved: 1700000000000 })];
      return [404, { error: 'Not found' }];
    };

    const tasks = await youtrack.confirmTasks(['DEMO-1', 'DEMO-2', 'DEMO-9', 'not an id']);

    expect([...tasks.keys()].sort()).toEqual(['DEMO-1', 'DEMO-2']);
    expect(tasks.get('DEMO-1').status).toBe('To Verify');
    expect(youtrack.mergedTaskLines(tasks.get('DEMO-1')).join('\n')).toContain('DEMO-1 is still To Verify');
    expect(youtrack.mergedTaskLines(tasks.get('DEMO-2'))).toEqual([]);
    expect(youtrack.mergedTaskLines(undefined).join('\n')).toContain('YouTrack did not confirm');
    expect(requests.some(r => r.url.includes('not an id'))).toBe(false);
  });

  it('confirms nothing without a token', async () => {
    useProject({ token: '' });
    expect((await youtrack.confirmTasks(['DEMO-1'])).size).toBe(0);
    expect(requests).toHaveLength(0);
  });
});

describe('tracker-youtrack: the rest of the interface', () => {
  it('lets every command through bash-guard', () => {
    expect(youtrack.checkCommand('git worktree add .worktrees/DEMO-1 -b DEMO-1')).toBe('');
    expect(youtrack.checkCommand('bd close x')).toBe('');
  });

  it('speaks YouTrack in messages', async () => {
    expect(youtrack.name).toBe('youtrack');
    expect(youtrack.showCommand('DEMO-1')).toBe('get_issue DEMO-1');
    expect(youtrack.worktreeExample).toBe('.worktrees/{ID}');
    expect(await youtrack.sessionWarnings()).toEqual([]);
  });

  it('is detected by .claude/protocol.json only', () => {
    const dir = useProject();
    expect(youtrack.detect(dir)).toBe(true);
    expect(youtrack.detect(fs.mkdtempSync(path.join(os.tmpdir(), 'tracker-youtrack-none-')))).toBe(false);
  });
});
