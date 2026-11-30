# Оболочка на Windows

Только когда оболочка — Git Bash или PowerShell на Windows, иначе пропусти.

- Git Bash переводит аргументы вида `/x` в пути Windows — `MSYS_NO_PATHCONV=1`.
- Python в текстовом режиме пишет CRLF — `newline=''` или запись байтами.
- `sed -i` снимает CR — не для CRLF-файлов.
- PowerShell портит кавычки в `git commit -m` — коммить из Git Bash, проверяй `git log -1`.
- .NET (`[IO.File]`) не видит `cd` — полные пути.
