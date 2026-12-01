# Блок CLAUDE.md трекеров из общего шаблона

Блок, который вставляется в CLAUDE.md проекта (`CLAUDE-section.md`), теперь
один общий текст на язык — `templates/trackers/common/<язык>/CLAUDE-section.md`,
а у beads и YouTrack остались только куски: `intro`, `dispatch`, `task_key`,
`worktree`, `epic`, `review_status`, `merge`, `followup`. Различия вынесены
целыми кусками; в русском тексте слова не подставляются по одному. Сборка дала
прежний текст байт в байт для beads (en, ru) и YouTrack (ru); у YouTrack (en)
сведён один перенос: строка `**Review** — after \`To Verify\` ...` теперь
переносится как у beads (`code-reviewer` / `agent. Fixes after ...`), смысл не
менялся. Сломалось — первым смотреть: `TemplateError` при установке (имя куска
или метки в тексте), затем `test_the_assembled_claude_md_is_unchanged` (отпечаток
CLAUDE.md для beads). Не тронуто: оболочки `templates/CLAUDE*.md`, шаблоны
workflow и executor (их переводят соседние задачи эпика), хуки, README.
