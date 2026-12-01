import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { execFileSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

const HOOK_PATH = path.resolve(__dirname, '../../templates/hooks/bash-guard.cjs');

// The hook stands down where work is not tracked in beads, so a test that
// expects it to act has to say which project it is acting on. Leaving that to
// whatever directory the suite happens to run in is how it used to pass by
// accident.
const BEADS_PROJECT = fs.mkdtempSync(path.join(os.tmpdir(), 'bash-guard-beads-'));
fs.mkdirSync(path.join(BEADS_PROJECT, '.beads'), { recursive: true });
const PLAIN_PROJECT = fs.mkdtempSync(path.join(os.tmpdir(), 'bash-guard-plain-'));

/**
 * Run the bash-guard hook as a subprocess with given stdin JSON.
 * Returns { stdout, stderr, exitCode }.
 */
function runHook(stdinData, env = {}) {
  const input = JSON.stringify(stdinData);
  try {
    const stdout = execFileSync('node', [HOOK_PATH], {
      input,
      encoding: 'utf8',
      timeout: 5000,
      env: { ...process.env, CLAUDE_PROJECT_DIR: BEADS_PROJECT, ...env },
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    return { stdout, exitCode: 0 };
  } catch (err) {
    return { stdout: err.stdout || '', stderr: err.stderr || '', exitCode: err.status };
  }
}

function makeInput(command) {
  return {
    tool_name: 'Bash',
    tool_input: { command },
  };
}

// Moved from beads to YouTrack: .beads/ is still there, protocol.json decides.
const YOUTRACK_PROJECT = fs.mkdtempSync(path.join(os.tmpdir(), 'bash-guard-youtrack-'));
fs.mkdirSync(path.join(YOUTRACK_PROJECT, '.claude'), { recursive: true });
fs.mkdirSync(path.join(YOUTRACK_PROJECT, '.beads'), { recursive: true });
fs.writeFileSync(path.join(YOUTRACK_PROJECT, '.claude', 'protocol.json'),
  JSON.stringify({ tracker: 'youtrack', youtrack: { url: 'https://yt.example', project: 'DEMO' } }));

describe('bash-guard with YouTrack', () => {
  // The worktree ban guards .beads/; the YouTrack rule creates worktrees with
  // plain git, and bd has nothing to check there.
  it('lets git worktree add and bd commands through', () => {
    const env = { CLAUDE_PROJECT_DIR: YOUTRACK_PROJECT };
    expect(runHook(makeInput('git worktree add .worktrees/DEMO-1 -b DEMO-1'), env).stdout).toBe('');
    expect(runHook(makeInput('bd create "no description"'), env).stdout).toBe('');
  });
});

describe('bash-guard hook', () => {
  describe('git safety', () => {
    // Claude Code's own instructions already say not to skip hooks, and the
    // ban never reached agents anyway: it is gone.
    it('allows git commit --no-verify', () => {
      const result = runHook(makeInput('git commit --no-verify -m "skip hooks"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    it('allows normal git commit', () => {
      const result = runHook(makeInput('git commit -m "normal commit"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe(''); // exit(0) with no output = allow
    });

    it('allows git status', () => {
      const result = runHook(makeInput('git status'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });
  });

  describe('git worktree guard', () => {
    it('denies git worktree add', () => {
      const result = runHook(makeInput('git worktree add ../foo -b mybranch'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('bd worktree create');
    });

    it('denies git worktree add with extra flags and paths', () => {
      const result = runHook(makeInput('git worktree add --detach .worktrees/bd-1 HEAD'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toContain('deny');
    });

    it('allows git worktree remove', () => {
      const result = runHook(makeInput('git worktree remove --force .worktrees/bd-1'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    it('allows git worktree prune', () => {
      const result = runHook(makeInput('git worktree prune'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    // Options git takes before the subcommand. Agents reach for `git -C <abs
    // path>` because their working directory resets between calls.
    it.each([
      'git -C .. worktree add ../y',
      'git -C "M:/my dir" worktree add ../y',
      'git -c core.autocrlf=false worktree add ../y',
      'git --git-dir=.git worktree add ../y',
      'git --work-tree . worktree add ../y',
      'git --no-pager -P worktree add ../y',
      'git -C .. -c a=b --no-optional-locks worktree add ../y',
    ])('denies git worktree add behind global options: %s', (command) => {
      const result = runHook(makeInput(command));
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('bd worktree create');
    });

    // The hook does not read git's options: any command with git in it that
    // has the words `worktree add` in a row is refused. Forms the old option
    // parser let through.
    it.each([
      'git --git-dir="a b" worktree add ../y',
      'git -c user.name="A B" worktree add ../y',
      'git -c core.sshCommand="ssh -i key" worktree add ../y',
      'git --work-tree="M:/my dir" worktree add ../y',
      'git -C "M:/my dir" -c user.name="A B" worktree add ../y',
      'git -C $(git rev-parse --show-toplevel) worktree add ../y',
      'git -C "$(git rev-parse --show-toplevel)" worktree add ../y',
      'git -C "a\\" b" worktree add ../y',
      'git.exe worktree add ../y',
      'GIT.EXE worktree add ../y',
      '/usr/bin/git worktree add ../y',
      'C:\\Git\\cmd\\git.exe worktree add ../y',
      '"C:/Program Files/Git/cmd/git.exe" worktree add ../y',
      'GIT_DIR=.git git worktree add ../y',
      'command git worktree add ../y',
      'env GIT_DIR=.git git worktree add ../y',
      'git   worktree    add ../y',
      'git "worktree" \'add\' ../y',
      'git -c alias.w=worktree w add ../y',
      'git -c alias.w="worktree add" w ../y',
      'git config alias.w worktree',
      'git config --global alias.w worktree',
      'git config --global alias.wt "worktree add"',
      'cd .. && git.exe -C x worktree add ../y',
      // Quotes are read left to right: the apostrophe inside "O'Brien" opens nothing.
      'git -c user.name="O\'Brien" worktree add ../x \'y\'',
      // The shell runs $(...) and backticks inside double quotes.
      'echo "$(git worktree add ../x)"',
      'x="$(git worktree add ../x)"',
      'echo "`git worktree add ../x`"',
    ])('denies git worktree add written as: %s', (command) => {
      const result = runHook(makeInput(command));
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('bd worktree create');
    });

    // The price of not parsing git's options: a refusal costs one turn.
    it.each([
      // -C takes the next word as a directory: this is `git add file`.
      'git -C worktree add file',
    ])('refuses, knowingly, %s', (command) => {
      const result = runHook(makeInput(command));
      expect(result.stdout).toContain('deny');
    });

    it.each([
      'git -C .. worktree remove --force ../y',
      'git -C "M:/my dir" worktree list',
      'git -C .. worktree prune',
      'git worktree remove add',
      'git checkout -b worktree-add',
      'git commit -m "worktree: add a note"',
      'git add worktree',
      'echo worktree add',
      'git -c alias.w=log w',
      // Quoted text with a space in it is a message or a pattern, not words.
      "git log --grep 'worktree add'",
      'git commit -m "fix(bash-guard): refuse git worktree add without parsing"',
      'git stash push -m "worktree add wip"',
      'git grep -n "worktree add"',
      'git commit -m "$(cat <<\'EOF\'\nfix: refuse git worktree add\nEOF\n)"',
      'git commit -m "$(cat <<EOF\nfix: refuse git worktree add\nEOF\n)"',
      'git commit -m "O\'Brien: worktree add note"',
    ])('allows %s', (command) => {
      const result = runHook(makeInput(command));
      expect(result.stdout).toBe('');
    });

    it('allows git worktree list', () => {
      const result = runHook(makeInput('git worktree list'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    it('does not match "add" appearing elsewhere (e.g. branch named add)', () => {
      const result = runHook(makeInput('git worktree remove add-feature'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    it('does not block plain git add', () => {
      const result = runHook(makeInput('git add -A'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });
  });

  describe('bd create validation', () => {
    it('denies bd create without description', () => {
      const result = runHook(makeInput('bd create --title="My task"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('description');
    });

    it('allows bd create with -d flag', () => {
      const result = runHook(makeInput('bd create --title="Task" -d "Description here"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).not.toContain('deny');
    });

    it('allows bd create with --description flag', () => {
      const result = runHook(makeInput('bd create --title="Task" --description "Full desc"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).not.toContain('deny');
    });

    it('allows bd create with --description= flag', () => {
      const result = runHook(makeInput('bd create --title="Task" --description="Full desc"'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).not.toContain('deny');
    });
  });

  describe('non-git non-bd commands', () => {
    it('allows arbitrary commands', () => {
      const result = runHook(makeInput('npm test'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });

    it('allows ls', () => {
      const result = runHook(makeInput('ls -la'));
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toBe('');
    });
  });

  describe('CLAUDE_TOOL_INPUT env var', () => {
    it('reads command from env var when present', () => {
      const result = runHook(
        { tool_name: 'Bash' },
        { CLAUDE_TOOL_INPUT: JSON.stringify({ command: 'git worktree add ../x' }) }
      );
      expect(result.exitCode).toBe(0);
      expect(result.stdout).toContain('deny');
    });
  });

  describe('command chains', () => {
    it('denies git worktree add hidden behind cd', () => {
      const result = runHook(makeInput('cd .. && git worktree add ../foo -b mybranch'));
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('bd worktree create');
    });

    it('denies bd create without description later in a chain', () => {
      const result = runHook(makeInput('git status && bd create "Task"'));
      expect(result.stdout).toContain('deny');
      expect(result.stdout).toContain('description');
    });

    it('checks every command, not just the first guarded one', () => {
      const result = runHook(makeInput('git status && echo ok && bd create "Task"'));
      expect(result.stdout).toContain('deny');
    });

    it('allows a chain where every command is fine', () => {
      const result = runHook(makeInput('cd packages/db && git status && ls'));
      expect(result.stdout).toBe('');
    });

    it('does not deny a command quoted inside another one', () => {
      const result = runHook(makeInput('echo "git worktree add is blocked" && git status'));
      expect(result.stdout).toBe('');
    });
  });

});

// ---------------------------------------------------------------------------
// Projects that do not use beads
// ---------------------------------------------------------------------------
// As a plugin this hook runs in every project it is enabled for. Refusing
// `git worktree add` in a repository that never asked for any of this is not
// our call, and the bd checks have nothing to check there.

describe('a project without .beads', () => {
  it('is left alone for raw git worktree add', () => {
    const result = runHook(makeInput('git worktree add ../wt -b feature'),
                           { CLAUDE_PROJECT_DIR: PLAIN_PROJECT });

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe('');
  });

  it('is left alone for bd create without a description', () => {
    const result = runHook(makeInput('bd create "no description"'),
                           { CLAUDE_PROJECT_DIR: PLAIN_PROJECT });

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe('');
  });

  it('does not change what happens in a beads project', () => {
    const result = runHook(makeInput('git worktree add ../wt -b feature'));

    expect(result.stdout).toContain('deny');
  });
});

// One end-to-end check that the stand-down really reaches a shipped hook: the
// mechanism itself lives in runHook and is covered in hook-utils.test.js, but
// only this proves bash-guard goes through it.
describe('bash-guard under an active plugin', () => {
  function configDirNaming(project) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bg-registry-'));
    fs.mkdirSync(path.join(dir, 'plugins'), { recursive: true });
    fs.writeFileSync(
      path.join(dir, 'plugins', 'installed_plugins.json'),
      JSON.stringify({
        version: 2,
        plugins: {
          'claude-protocol@claude-protocol': [
            { scope: 'project', projectPath: project },
          ],
        },
      }),
    );
    return dir;
  }

  const denied = makeInput('git worktree add ../wt -b feature');

  it('lets the plugin copy do the denying', () => {
    const result = runHook(denied, {
      CLAUDE_CONFIG_DIR: configDirNaming(BEADS_PROJECT),
      CLAUDE_PLUGIN_ROOT: path.join(os.tmpdir(), 'pretend-plugin'),
    });

    expect(result.stdout).toContain('deny');
  });

  it('stands down as the project copy, so nothing is denied twice', () => {
    const result = runHook(denied, {
      CLAUDE_CONFIG_DIR: configDirNaming(BEADS_PROJECT),
    });

    expect(result.exitCode).toBe(0);
    expect(result.stdout).toBe('');
  });

  it('still denies where the plugin is active for another project', () => {
    const other = fs.mkdtempSync(path.join(os.tmpdir(), 'bg-other-'));

    const result = runHook(denied, { CLAUDE_CONFIG_DIR: configDirNaming(other) });

    expect(result.stdout).toContain('deny');
  });
});

// ---------------------------------------------------------------------------
// Subagents
// ---------------------------------------------------------------------------
// Agents are the ones creating worktrees, so letting them past every check
// left the worktree ban guarding nobody. The bd checks apply to them too: an
// agent is not meant to file or close beads at all.

describe('bash-guard for a subagent', () => {
  /** Input whose tool_use_id sits in a subagent transcript of the session. */
  function subagentInput(command) {
    const session = fs.mkdtempSync(path.join(os.tmpdir(), 'bg-session-'));
    fs.mkdirSync(path.join(session, 'subagents'));
    fs.writeFileSync(path.join(session, 'subagents', 'agent-a1.jsonl'),
                     '{"type":"tool_use","id":"toolu_agent_1"}\n');
    return {
      ...makeInput(command),
      transcript_path: `${session}.jsonl`,
      tool_use_id: 'toolu_agent_1',
    };
  }

  it('denies raw git worktree add', () => {
    const result = runHook(subagentInput('git worktree add .worktrees/x -b x'));

    expect(result.stdout).toContain('deny');
    expect(result.stdout).toContain('bd worktree create');
  });

  it('denies bd create without a description', () => {
    const result = runHook(subagentInput('bd create "no description"'));

    expect(result.stdout).toContain('deny');
  });

  it('allows ordinary git work', () => {
    const result = runHook(subagentInput('git commit -m "x" && git push origin HEAD'));

    expect(result.stdout).toBe('');
  });
});

// ---------------------------------------------------------------------------
// Heredoc with backslashes fed to an interpreter
// ---------------------------------------------------------------------------
// Git Bash on Windows has turned \n in such scripts into a real newline and
// \1 into a control byte. A warning, never a refusal, and only on Windows.

describe('bash-guard on a heredoc script with backslashes', () => {
  const script = "python - <<'EOF'\nprint('a\\nb')\nEOF";

  it.runIf(process.platform === 'win32')('warns without refusing on Windows', () => {
    const out = JSON.parse(runHook(makeInput(script)).stdout);

    expect(out.hookSpecificOutput.additionalContext).toContain('heredoc');
    expect(out.hookSpecificOutput.permissionDecision).toBeUndefined();
  });

  it.runIf(process.platform === 'win32')('warns in a project with no tracker too', () => {
    const result = runHook(makeInput(script), { CLAUDE_PROJECT_DIR: PLAIN_PROJECT });

    expect(result.stdout).toContain('additionalContext');
  });

  it.runIf(process.platform !== 'win32')('stays silent off Windows', () => {
    expect(runHook(makeInput(script)).stdout).toBe('');
  });

  it('stays silent for a heredoc with no interpreter', () => {
    expect(runHook(makeInput("cat > a.txt <<'EOF'\na\\nb\nEOF")).stdout).toBe('');
  });

  it('stays silent for an interpreter heredoc with no backslash', () => {
    expect(runHook(makeInput("python - <<'EOF'\nprint(1)\nEOF")).stdout).toBe('');
  });

  it('still denies a guarded command next to the heredoc', () => {
    const result = runHook(makeInput(`git worktree add x -b x && ${script}`));

    expect(result.stdout).toContain('"deny"');
  });
});
