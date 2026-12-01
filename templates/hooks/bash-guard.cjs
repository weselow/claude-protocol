#!/usr/bin/env node
'use strict';

// PreToolUse: Bash — the tracker's checks on each command of a chain.
// For beads: no raw `git worktree add`, a description on `bd create`, no
// closing an epic with open children or an unmerged branch.
//
// On Windows it also warns, without refusing, about a script with backslashes
// fed to an interpreter through a heredoc — in any project, tracker or not.
//
// They apply to subagents too. Agents are the ones creating worktrees, so
// letting them past every check left the worktree ban guarding nobody; and an
// agent is not meant to file or close tasks at all.

const {
  readStdinJSON, getField, deny, warn, selectTracker, splitCommandSegments, runHook,
  interpreterHeredocWithBackslash,
} = require('./hook-utils.cjs');

const HEREDOC_WARNING =
  'Backslashes in a heredoc can be altered on the way to the interpreter in Git Bash ' +
  'on Windows (\\n turning into a real newline, \\1 into a control byte). ' +
  'Check the result, and next time write the script to a file and run the file.';

function commandOf(input) {
  try {
    if (process.env.CLAUDE_TOOL_INPUT) return JSON.parse(process.env.CLAUDE_TOOL_INPUT).command || '';
  } catch { /* fall back to stdin */ }
  return (getField(input, 'tool_input') || {}).command || '';
}

runHook('bash-guard', () => {
  const input = readStdinJSON();
  // Prefer the env var (original behavior), fall back to stdin.
  const command = commandOf(input);

  // Only Git Bash on Windows mangles them; elsewhere the warning would be noise.
  const heredocWarning = process.platform === 'win32' && interpreterHeredocWithBackslash(command);

  // As a plugin this runs in every project it is enabled for. A repository
  // that tracks no work with us has nothing to check — but the warning above
  // is about the shell, not the tracker, so it still goes out.
  const tracker = selectTracker();

  // Every command in the chain gets its own turn. Reading only the first word
  // of the whole line saw `cd` in `cd .. && git worktree add x` and let the
  // guarded command through untouched.
  if (tracker) {
    for (const segment of splitCommandSegments(command)) {
      const reason = tracker.checkCommand(segment);
      if (reason) deny(reason);
    }
  }

  if (heredocWarning) warn(HEREDOC_WARNING);
  // Allow everything else
  process.exit(0);
});
