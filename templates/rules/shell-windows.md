# Shell on Windows

Only when the shell is Git Bash or PowerShell on Windows; otherwise skip this.

- Git Bash turns arguments like `/x` into Windows paths — `MSYS_NO_PATHCONV=1`.
- Python in text mode writes CRLF — `newline=''` or write bytes.
- `sed -i` strips CR — not for CRLF files.
- PowerShell mangles quotes in `git commit -m` — commit from Git Bash, check `git log -1`.
- .NET (`[IO.File]`) ignores `cd` — full paths.
