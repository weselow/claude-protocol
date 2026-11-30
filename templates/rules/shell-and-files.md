# Shell and file edits

When: shell commands and editing files with a script.

- A script with backslashes or several lines goes neither through a heredoc nor through substitution: a temporary file you run, or the file-editing tool.
- Mixed or CRLF line endings: never normalise them across the file. After an edit compare `git diff --stat` with `--ignore-cr-at-eol`: a difference means broken line endings.
- Dependent steps only through `&&`. `| tail` or `| head` before `&&` loses the exit code; do not cut a live process's output with `head`.
- Find first (`grep -l`, a table of contents), then read what you need; filter a large log.
- Never print files holding passwords or keys: put the value straight into a variable.
- Wait for a long run with a timeout, not by ending the turn with "waiting"; delete the old result file before a new run.
