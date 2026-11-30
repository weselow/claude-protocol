# Выбор трекера при установке: beads или YouTrack (0bm.2)

В реестр `TRACKERS` (`bootstrap.py`) добавлен `YoutrackTracker`: bd не ставится,
ставится `youtrack-workflow.md` и раздел CLAUDE.md с подставленным
`{YOUTRACK_PROJECT}` (метод `render`), а `prepare`/`health_check` только
говорят, задан ли `YOUTRACK_TOKEN` и виден ли MCP-сервер youtrack в
`.mcp.json` или `~/.claude.json`. Выбор делает `_choose_tracker`: флаг
`--tracker`, потом `.claude/protocol.json`, потом вопрос, иначе beads. Смена
трекера — `leave_tracker`: правило прежнего трекера убирается через
`_cleanup_file` (только если оно в манифесте, с копией в `.claude/.upgrades/`),
`.beads/` не трогается. Запись `protocol.json` отделена от записи манифеста.

Сломалось — проверять первым: что лежит в `.claude/protocol.json` и есть ли
`youtrack.url`/`youtrack.project` (без них запуск останавливается); подключённый
через плагин или claude.ai сервер youtrack установщик не видит и печатает
подсказку — это ожидаемо. Не тронуто: хуки (`tracker-beads.cjs` ставится и при
YouTrack — задача 0bm.3), агенты и навык bead-review (0bm.4), строка
«Bootstrapping beads orchestration» в начале вывода.
