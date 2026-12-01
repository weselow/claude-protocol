<!-- piece: tracker -->
beads
<!-- piece: mcp-note -->
<!-- piece: take-id -->
1. Возьми из задания BEAD_ID.
<!-- piece: worktree -->
   абсолютному пути. Иначе создай её через bd, не сырым git (см. Запреты):
   ```bash
   bd worktree create .worktrees/bd-{BEAD_ID} --branch bd-{BEAD_ID}
   cd .worktrees/bd-{BEAD_ID}
   ```
   База данных задач (bd) у копии общая с главным репозиторием — надписи
   вроде `none` или `local (no redirect)` косметические, не поломка.
3. Начни от свежей основной ветки — только пока твоей ветки ещё нет на origin
   (`git ls-remote --heads origin bd-{BEAD_ID}` ничего не печатает):
<!-- piece: status-and-context -->
5. `bd update {BEAD_ID} --status in_progress` — и родительский epic тоже, если
   он ещё `open`
6. Прочти переданный контекст: `bd show {BEAD_ID}` и `bd comments {BEAD_ID}`
<!-- piece: progress -->
- Пиши о ходе работы: `bd comments add {BEAD_ID} "Сделано X, делаю Y"`
- Длинное описание или комментарий — из файла: `bd create --body-file`,
  `bd comments add {BEAD_ID} -f`
- `bd create` не напечатал номер — найди задачу через `bd search`, не заводи заново
<!-- piece: self-verify -->
1. **Самопроверка:** перечитай описание через `bd show {BEAD_ID}` и сверься с
   каждым требованием. Чего-то нет — доделай сейчас, не пропускай.
<!-- piece: branch -->
bd-{BEAD_ID}
<!-- piece: submit -->
4. `bd comments add {BEAD_ID} "Completed: [итог]"`, затем второй комментарий
   `AWAITING REVIEW`. Статус оставь `in_progress` — закрывает пользователь.
<!-- piece: report-head -->
   BEAD {BEAD_ID} COMPLETE
   Worktree: .worktrees/bd-{BEAD_ID}
<!-- piece: details -->
   по одной строке на каждое. Подробности — в коммитах и `bd comments`: каждая
   возвращённая строка остаётся в контексте ведущего до конца его сессии.
<!-- piece: no-id-ban -->
- Реализовывать без BEAD_ID
<!-- piece: banned -->
- Сырой `git worktree add` — создаёт теневую копию `.beads/`, плодит процессы
  dolt и теряет данные задач
