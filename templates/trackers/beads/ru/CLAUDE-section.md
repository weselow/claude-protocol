<!-- piece: rule_file -->
beads-workflow.md
<!-- piece: intro -->
Здесь только сама раздача:
<!-- piece: dispatch -->
```bash
bd create "Задача" -d "Подробности"              # никогда не расплывчато
bd comments add {ID} "INVESTIGATION: причина в файл:строка, чинится так ..."
```
<!-- piece: task_key -->
BEAD_ID
<!-- piece: worktree -->
bd-{id}
<!-- piece: epic -->
**Эпик** — `bd ready`, затем раздать незаблокированных детей; повторять по
мере готовности; `bd close {EPIC_ID}`, когда все влиты.
<!-- piece: review_status -->
AWAITING REVIEW
<!-- piece: merge -->
две отдельные команды, не в одной цепочке: закрывай, только
когда слияние прошло.
<!-- piece: followup -->
Закрытая задача остаётся закрытой. Для продолжения:

```bash
bd create "Fix: [что]" -d "Продолжение {OLD_ID}: [подробности]"
bd dep relate {NEW_ID} {OLD_ID}
```
