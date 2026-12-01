<!-- piece: tracker -->
YouTrack
<!-- piece: mcp-note -->
Все вызовы ниже — инструменты сервера MCP YouTrack (`mcp__youtrack__*`).
<!-- piece: take-id -->
1. Возьми из задания номер задачи (`{YOUTRACK_PROJECT}-123`).
<!-- piece: worktree -->
   абсолютному пути, и переходи к шагу 3. Иначе создай её сразу от свежей
   основной ветки:
   ```bash
   git fetch origin
   git worktree add .worktrees/{ID} -b {ID} \
     "$(git symbolic-ref --short refs/remotes/origin/HEAD)"
   cd .worktrees/{ID}
   ```
   symbolic-ref ничего не напечатал — подставь `origin/main` или
   `origin/master`.
3. Копию из задания тоже начни от свежей основной ветки — только пока её ветки
   ещё нет на origin (`git ls-remote --heads origin {ID}` ничего не печатает):
<!-- piece: status-and-context -->
5. `update_issue` с `customFields: {"State": "In Progress"}` — и родительский
   эпик тоже, если он ещё `Open`
6. Прочти переданный контекст: `get_issue` с номером задачи. В его ответе уже
   есть последние комментарии (для длинного обсуждения увеличь
   `recentCommentsCount`); `get_issue_comments` не нужен.
<!-- piece: progress -->
- Пиши о ходе работы: `add_issue_comment` — `[исполнитель] Сделано X, делаю Y`
<!-- piece: self-verify -->
1. **Самопроверка:** перечитай описание через `get_issue` и сверься с каждым
   требованием. Чего-то нет — доделай сейчас, не пропускай.
<!-- piece: branch -->
{ID}
<!-- piece: submit -->
4. `add_issue_comment` — `[исполнитель] Сделано: [итог]`, затем `update_issue`
   с `customFields: {"State": "To Verify"}`. Никогда не `Done` — закрывает
   пользователь после слияния.
<!-- piece: report-head -->
   TASK {ID} COMPLETE
   Worktree: .worktrees/{ID}
<!-- piece: details -->
   по одной строке на каждое. Подробности — в коммитах и комментариях задачи:
   каждая возвращённая строка остаётся в контексте ведущего до конца его сессии.
<!-- piece: no-id-ban -->
- Реализовывать без номера задачи
<!-- piece: banned -->
- Ставить `Done` самому — сданная работа в статусе `To Verify`
- Повторять отклонённую смену статуса — прочти ошибку, выполни её условие
