#!/usr/bin/env node
'use strict';

// PreToolUse: Bash — the tracker's checks on each command of a chain.
// For beads: no raw `git worktree add`, a description on `bd create`, no
// closing an epic with open children or an unmerged branch.
//
// They apply to subagents too. Agents are the ones creating worktrees, so
// letting them past every check left the worktree ban guarding nobody; and an
// agent is not meant to file or close tasks at all.

const {
  readStdinJSON, getField, deny, selectTracker, splitCommandSegments, runHook,
} = require('./hook-utils.cjs');

runHook('bash-guard', () => {
  const input = readStdinJSON();

  // As a plugin this runs in every project it is enabled for. A repository
  // that tracks no work with us has nothing to check.
  const tracker = selectTracker();
  if (!tracker) process.exit(0);

  // Get command — prefer env var (original behavior), fall back to stdin
  let toolInput;
  try {
    toolInput = process.env.CLAUDE_TOOL_INPUT
      ? JSON.parse(process.env.CLAUDE_TOOL_INPUT)
      : getField(input, 'tool_input') || {};
  } catch {
    toolInput = getField(input, 'tool_input') || {};
  }

  // Every command in the chain gets its own turn. Reading only the first word
  // of the whole line saw `cd` in `cd .. && git worktree add x` and let the
  // guarded command through untouched.
  for (const segment of splitCommandSegments(toolInput.command || '')) {
    const reason = tracker.checkCommand(segment);
    if (reason) deny(reason);
  }

  // Allow everything else
  process.exit(0);
});
