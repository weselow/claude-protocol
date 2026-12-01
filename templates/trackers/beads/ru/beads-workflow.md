<!-- piece: name -->
Beads
<!-- piece: persist -->
Задачи в beads остаются.
<!-- piece: about -->
Это правило про порядок работы, а не учебник по bd: команды — в
`bd <команда> --help`.
<!-- piece: field_values -->
<!-- piece: create_finding -->
```bash
bd create "Fix: [что]" -d "[детали]" --deps discovered-from:{ТЕКУЩАЯ_ЗАДАЧА}
```

Находку с задачей, на которой её нашли, связывает `discovered-from`, а не
слова в описании — по связи можно искать.
<!-- piece: epic_children -->
- >3 файлов ИЛИ >1 области (база + API, бэкенд + фронтенд) → epic с детьми
  (`--type epic`, дети через `--parent` и `--deps`)
<!-- piece: rule_of_thumb -->
Ориентир: 1 задача = 1 PR = 1 обозримый дифф = 1 агент. Задача, где есть новая
страница, общий код, слияние версий и вид на телефоне, — эпик из 3–4 задач,
никогда не один агент на всё. Дальше `bd list` — убедиться, что
план теперь живёт в beads, а не только в контексте, и `bd ready` → раздача.
<!-- piece: statuses -->
`open` → `in_progress` при начале работы → комментарий `AWAITING REVIEW` при
сдаче, **статус остаётся `in_progress`** → пользователь закрывает после слияния PR.

Epic переходит в `in_progress` вместе с первым ребёнком и остаётся там, пока не
готовы все. Не оставляй задачу в `in_progress` между сессиями без причины.
<!-- piece: comments_role -->
<!-- piece: banned -->
- Сырой `git worktree add` — только `bd worktree create`
<!-- piece: worktree_remove -->
. `bd worktree remove` на Windows не работает:
  `git worktree remove --force` + `git worktree prune`.
