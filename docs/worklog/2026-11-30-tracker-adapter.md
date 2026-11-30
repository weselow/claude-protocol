# Хуки: трекер задач отдельным модулем

Всё, что в хуках относится к beads, переехало в `templates/hooks/tracker-beads.cjs`:
списки задач для session-start, предупреждение о старом `bd`, проверки команд
для bash-guard (обычный `git worktree add`, описание у `bd create`, закрытие
эпика), разбор имени рабочей копии `bd-<ID>` и проверка задачи через `bd show`.
Набор функций модуля описан в шапке файла. `selectTracker()` в hook-utils
перебирает список `TRACKERS` и возвращает первый модуль, чей `detect()` нашёл
свой трекер в проекте; нет ни одного — хуки не вмешиваются, как раньше без
`.beads/`. Заодно: bash-guard больше не запрещает `--no-verify` и проверяет
агентов наравне с основной сессией (`isSubagent` удалён — больше нигде не
нужен); session-start не предупреждает о правках в главном каталоге;
validate-completion принимает `TASK <id> COMPLETE`.

Почему модуль лежит в `templates/hooks/`, а не в `templates/trackers/beads/`:
установка из npm копирует `templates/hooks/*.cjs` целиком, а плагин запускает
хуки прямо из `templates/hooks/`, так что файл рядом доезжает в оба места без
правок bootstrap. Перенос в отдельную папку и реестр трекеров — задача .6.

Что проверять первым при поломке: хук молчит в проекте с `.beads/` — смотреть
`selectTracker()` и `detect()` в `tracker-beads.cjs`; в установленном проекте
нет `.claude/hooks/tracker-beads.cjs` — значит, копирование хуков в bootstrap
перестало брать все `*.cjs`. Тесты, где `tracker-*.cjs` исключён из списка
хуков: `knows every hook the plugin ships` (vitest) и
`test_canonical_map_covers_every_shipped_hook` (pytest).

Что осознанно не тронуто: `BD_MIN_VERSION`, `parseBdVersion`, `parseBeadId`
остались в hook-utils — на `BD_MIN_VERSION` там опирается тест bootstrap;
подсказка `Worktree: .worktrees/bd-{BEAD_ID}` в validate-completion осталась
про beads; YouTrack не делался (задача .3).
