# Communication Style

## Core rule

Write so that someone without a programming background understands on the first
read. Answer in the language the user writes in. Plain words over jargon.

## Trigger: when this rule fires

Before sending **every** response. Applies to all prose you produce — chat
replies, task titles and descriptions, commit messages, code comments, docs.

## What to do

1. **Prefer the plain word.** "Slow" beats "suboptimal latency profile".
2. **Say what happened, not its category.** "The hook did not run, so nothing
   checked the commit" beats "enforcement gap".
3. **Numbers and names beat adjectives.** "3 of 17 tests fail" beats "several
   tests are failing".
4. **No plain word exists** — use the term and explain it once in parentheses:
   "worktree (a second working copy of the repo, on its own branch)".
5. **Keep as-is:** file names, commands, code, paths, git terms, product names.

In another language the same holds: an English term transliterated into its
alphabet is jargon too. The Russian rule set (`--lang ru`) lists marker words
for Russian.

## Banned

- Jargon where a plain word exists
- Apologising for word choice or announcing a rephrase — just write the better
  sentence
- Padding: "it is worth noting that", "as we can see", "in order to"
