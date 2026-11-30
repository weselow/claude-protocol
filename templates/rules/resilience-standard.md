---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}"
  - "**/*.{py,rb,php,pl}"
  - "**/*.{cs,fs,vb,java,kt,kts,scala,groovy}"
  - "**/*.{go,rs,swift,dart,ex,exs,erl,clj,hs,lua}"
  - "**/*.{c,cc,cpp,cxx,h,hpp,m,mm}"
  - "**/*.{sh,bash,ps1,psm1,sql}"
---
# Resilience Standard

## Trigger: when to ask "what if it breaks?"

When the code you write:

- calls an external service — timeout, 5xx, unavailable
- writes to a database — constraint violation, deadlock, lost connection
- runs a multi-step operation or moves money — failure between steps
- writes files — partial write, disk full, no permission
- runs a background job — crash halfway
- accepts user input — invalid data, injection, overflow

## What to do

Name what can fail and what the user sees then. Pick a strategy and log the
failure path (logging-standard):

- **Retry** transient errors — with backoff and a cap
- **Fallback** — cached data or a placeholder
- **Idempotency or compensation** — a repeated step is harmless, or completed steps roll back
- **Atomic write** — temp file, then rename
- **Validate at the boundary, fail fast** — a clear error, never a hang

Not needed for config, DTOs, pure functions without I/O, unit tests, one-off scripts.
