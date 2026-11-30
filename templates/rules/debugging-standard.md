# Debugging Standard

## Core rule

Don't fight an error by repeating the same action. If your fix didn't work — don't try the same thing again. Step back, new plan.

## Trigger: when this rule fires

**The same error returns after a deliberate attempt to fix it.** Not "it failed twice in a row" (that happens with flaky tests, network, race conditions), but "I applied a fix and the error is still there".

## What to do when the trigger fires

1. **Memory:** search project memory (`.memory/`) and shared memory for keywords from the error — maybe it was already solved, here or in another project
2. **Project:** read the source at the failure point; re-read the docs of the library/API in use
3. **Web (only if the above didn't help):** search the error wording + context (language, framework, version)
4. **Alternatives:** at least three fixes; pick the simplest that works, not the first that came to mind
5. **After the fix:** record the specific cause and fix as a lesson in memory, so it is found next time

**A red check unrelated to your change** (a test you did not touch): run it once more and compare with the branch before your change; still red — record it as a separate finding and stop looking for the cause in your change.

## Banned

- Repeating the same action hoping for a different result
- Swallowing the error with `try/catch` without understanding the cause (see `logging-standard.md`)
- Going to the web before reading project code and memory
