# bash-guard: git worktree add без разбора параметров git

Проверка в `templates/hooks/tracker-beads.cjs` (`checkCommand`, `mentionsGit`,
`addsWorktree`) больше не разбирает параметры git: разбор пропускал значения в
кавычках, `$(...)` без кавычек, `git.exe`, `GIT_DIR=x git`, `command git`,
псевдонимы. Теперь отказ — если в отрезке команды git запускается (слово git,
git.exe или путь к ним вне кавычек, или путь к git в кавычках) и подряд стоят
слова `worktree add`, либо есть `alias.<имя>=worktree`. Ложный отказ на
`git log --grep 'worktree add'` и `git -C worktree add file` принят сознательно.
При поломке сначала смотреть `mentionsGit` (снятие кавычек) и регулярку
`WORKTREE_ADD`. Не ловим: `git work\tree add`, псевдоним, заданный раньше через
`git config`.
