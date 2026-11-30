# Указания исполнителю — в .claude/executor.md

Разделы исполнителя (начало, ход работы, журнал, отчёт, запреты) вынесены из
`beads-workflow.md` / `youtrack-workflow.md` и `pre-code-workflow.md` в
`templates/trackers/<трекер>/<язык>/executor.md`. bootstrap ставит его как
`.claude/executor.md` — вне `rules/`, чтобы Claude Code не грузил его в каждую
сессию. Доставляет хук `memory-pointer.cjs` (SubagentStart) по полю `agent_type`:
всем, кроме code-reviewer, merge-supervisor, Explore, Plan, claude-code-guide,
statusline-setup (имя после последнего двоеточия); пустой `agent_type` — не
выдаёт. Имя файла у обоих трекеров одно, поэтому смена трекера его заменяет,
а `leave_tracker` его не трогает. Сломалось — первым смотреть: приходит ли
`agent_type` в SubagentStart и лежит ли `.claude/executor.md` в основной копии
(из рабочей копии хук читает основную). Не тронуто: `.claude/rules` самого
репозитория, внутренний номер u51 в комментариях хуков.
