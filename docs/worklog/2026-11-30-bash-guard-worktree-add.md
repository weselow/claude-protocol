# bash-guard: git worktree add без разбора параметров git

Проверка в `templates/hooks/tracker-beads.cjs` (`checkCommand`, `mentionsGit`,
`addsWorktree`) больше не разбирает параметры git: разбор пропускал значения в
кавычках, `$(...)` без кавычек, `git.exe`, `GIT_DIR=x git`, `command git`,
псевдонимы. Теперь отказ — если в отрезке команды git запускается (слово git,
git.exe или путь к ним вне кавычек, или путь к git в кавычках) и подряд стоят
слова `worktree add`, либо есть `alias.<имя>=worktree` или
`alias.<имя> worktree` (`git config`). Текст в кавычках, где есть пробел
(сообщение коммита, `git stash -m`, шаблон `git grep`/`git log --grep`), перед
поиском `worktree add` выбрасывается (`QUOTED_TEXT`), поэтому такие команды
проходят. Ложный отказ на `git -C worktree add file` принят сознательно.
При поломке сначала смотреть `mentionsGit` (снятие кавычек) и регулярки
`WORKTREE_ADD`, `QUOTED_TEXT`. Не ловим: `git work\tree add`, псевдоним,
заданный раньше через `git config` (само создание ловится).
