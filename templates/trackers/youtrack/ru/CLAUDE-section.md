<!-- piece: rule_file -->
youtrack-workflow.md
<!-- piece: intro -->
Здесь только сама раздача, через инструменты MCP
YouTrack:
<!-- piece: dispatch -->
```
create_issue      project: "{YOUTRACK_PROJECT}", summary, description   # никогда не расплывчато
                  customFields: {"Type": "Task"}
add_issue_comment issueId, "[ведущий] INVESTIGATION: причина в файл:строка, чинится так ..."
```
<!-- piece: task_key -->
TASK_ID
<!-- piece: worktree -->
{id}
<!-- piece: epic -->
**Эпик** — дети заводятся с `parentIssue` на эпик, порядок между ними —
`link_issues` (`targetIssueId: {LATER}, linkType: "depends on",
issueToLinkId: {EARLIER}`). Раздать незаблокированных детей
(`project: {YOUTRACK_PROJECT} #Unresolved has: -{depends on}`; детей, у которых
все зависимости закрыты, запрос не покажет); повторять по мере готовности; эпик
в `Done`, когда все влиты.
<!-- piece: review_status -->
To Verify
<!-- piece: merge -->
слить PR и перевести задачу в `Done` — два отдельных шага:
`Done` только после того, как слияние прошло.
<!-- piece: followup -->
Закрытая задача остаётся закрытой. Для продолжения — новая задача со связью
со старой:

```
create_issue  project: "{YOUTRACK_PROJECT}", summary: "Fix: [что]",
              description: "Продолжение {OLD_ID}: [подробности]", customFields: {"Type": "Bug"}
link_issues   targetIssueId: {OLD_ID}, linkType: "relates to", issueToLinkId: {NEW_ID}
```
