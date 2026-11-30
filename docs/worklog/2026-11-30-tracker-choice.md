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
YouTrack — задача 0bm.3), агенты и навык bead-review (0bm.4).

После рецензии: выбор трекера без `protocol.json` сначала смотрит на папку
данных трекера (`data_dir`, у beads — `.beads/`); раунд 3 (решение
пользователя): найденный, но не записанный трекер вызывает вопрос «оставляем
или заменим» (Enter — оставить, без человека — оставить и записать,
`_replace_found_tracker`), записанный не спрашивается; флаги
`--youtrack-*` у проекта не на YouTrack — ошибка, с `--all` все флаги трекера
отклоняет `parser.error` (пакет оставляет каждому его трекер); проверка токена
и MCP при YouTrack печатается только в `prepare`, `health_check` молчит. Поле
`skills` из реестра убрано: навыки общие для всех трекеров.
