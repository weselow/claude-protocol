---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte}"
  - "**/*.{py,rb,php,pl}"
  - "**/*.{cs,fs,vb,java,kt,kts,scala,groovy}"
  - "**/*.{go,rs,swift,dart,ex,exs,erl,clj,hs,lua}"
  - "**/*.{c,cc,cpp,cxx,h,hpp,m,mm}"
  - "**/*.{sh,bash,ps1,psm1,sql}"
---
# Logging Standard

Log with the tools the project already uses; this rule says when and what.

## Triggers: when to add logging

When writing code, **stop and think about logs** if you:

- Create an API endpoint → log entry and result (info)
- Call an external API/service → log request, response, duration_ms (info/error)
- Process a payment or money → log every step (info)
- Write a catch/except → log with context, don't swallow silently (error)
- Do file/S3 operations → log result (info/error)
- Write authorization/authentication → log attempts and result (info/warn)
- Start a background task/job → log start, completion, duration_ms (info)
- Invalidate cache → log key and reason (info)

## Rules

- **Context, not text:** `{ message: "Photo uploaded", context: { size_mb: 4.2, format: "webp" } }` — don't concatenate into a string
- **Always trace_id** to correlate requests across services
- **Measure duration_ms** on any I/O operations
- **NEVER:** passwords, tokens, card numbers, PII — only masked/hashed
- **Levels:** error — someone has to act; warn — degraded but working; info — business events; debug — development only
