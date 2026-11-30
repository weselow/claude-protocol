#!/usr/bin/env node
'use strict';

// SubagentStart: what an agent needs before its first step — and nothing more.
//
// 1. The executor's instructions (.claude/executor.md), to the agents that
//    write code. They live outside .claude/rules/ so the orchestrator does not
//    carry them in every session; read-only agents (reviewer, explorer,
//    planner) and the merge agent have their own instructions and get none.
// 2. One line telling the agent where the memory is. An agent does not see
//    the main session's memory. It gets a pointer, not the indexes: what a
//    task needs the orchestrator puts in the task's description and comments,
//    and a full index for every agent is up to 10,000 characters a start.
//
// Nothing at all when there is neither.

const fs = require('fs');
const path = require('path');
const {
  readStdinJSON, getProjectDir, runHook, projectMemoryIndex, sharedMemoryIndex,
  mainCheckoutRoot,
} = require('./hook-utils.cjs');

// Agent types that do not write code on a task. Plugin agents arrive with the
// plugin's name in front (`claude-protocol:code-reviewer`); the part after the
// last colon is compared.
const NOT_EXECUTORS = new Set([
  'code-reviewer', 'merge-supervisor', 'explore', 'plan',
  'claude-code-guide', 'statusline-setup',
]);

runHook('memory-pointer', () => {
  const input = readStdinJSON();
  const projectDir = getProjectDir();
  const parts = [
    isExecutor(input.agent_type) ? executorText(projectDir) : '',
    memoryLine(projectMemoryIndex(projectDir), sharedMemoryIndex()),
  ].filter(Boolean);
  if (parts.length === 0) return;
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: 'SubagentStart', additionalContext: parts.join('\n\n') },
  }));
});

/** True for an agent that may write code on a task; false when unknown. */
function isExecutor(agentType) {
  if (typeof agentType !== 'string' || !agentType.trim()) return false;
  const name = agentType.trim().split(':').pop().toLowerCase();
  return !NOT_EXECUTORS.has(name);
}

/** .claude/executor.md of the project — the main checkout's from a worktree. */
function executorText(projectDir) {
  for (const root of new Set([projectDir, mainCheckoutRoot(projectDir)])) {
    try {
      const text = fs.readFileSync(path.join(root, '.claude', 'executor.md'), 'utf8').trim();
      if (text) return text;
    } catch {
      // Not installed here: try the main checkout, then say nothing.
    }
  }
  return '';
}

/** The pointer for whichever indexes exist, or '' for none. */
function memoryLine(project, shared) {
  const where = [
    project && `project memory — ${project}`,
    shared && `shared memory — ${shared}`,
  ].filter(Boolean);
  if (where.length === 0) return '';
  const text = where.join('; ');
  return `${text[0].toUpperCase()}${text.slice(1)}. Stuck on something unclear — look there first.`;
}
