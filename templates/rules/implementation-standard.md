---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}"
  - "**/*.{py,rb,php,pl}"
  - "**/*.{cs,fs,vb,java,kt,kts,scala,groovy}"
  - "**/*.{go,rs,swift,dart,ex,exs,erl,clj,hs,lua}"
  - "**/*.{c,cc,cpp,cxx,h,hpp,m,mm}"
  - "**/*.{sh,bash,ps1,psm1,sql}"
---
# IMPLEMENTATION STANDARD

Applies once you are writing code. How work *starts* — understanding, reuse or
write, plan — is `pre-code-workflow.md`.

## Code Metrics

- Cyclomatic Complexity < 10
- Function length < 30 lines
- Class length < 200 lines
- Parameters < 5 (use object for >5)
- Nesting < 4 levels

## Rule of 3 Alternatives (for architectural decisions)

1. Come up with 3 solutions
2. Pick the simplest that works
3. Avoid the first thing that comes to mind

## Verification Cycle

After each code block: lint → compile → test → run. Not at the end of the task —
after each block, so a failure points at the last thing you wrote.

## Before handing the work in

Review is assigned by whoever leads the work, not by the implementer. Before
handing in, go over your own diff:

- Is any error swallowed silently?
- Is input checked where it enters (injection, XSS)?
- Are the metrics above met, with no duplication worth extracting?
- Are logging and tests in place where their rules call for them?
- Does the code follow the project's conventions?

More than 3 files or 50 lines changed — make one more pass just to simplify.

## Banned

- Backward compatibility that nobody asked for
- Leaving code "for reference" — deleted means deleted
- Rushing: better to spend the time and write it well than redo it later
- Guessing when uncertain — ask, and state your recommendation with the question
