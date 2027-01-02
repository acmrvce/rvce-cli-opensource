# rvce-cli

Small, useful terminal utilities for RVCE students, built by students as part of the ACM RVCE Open Source Program.

## Commands

| Command | What it does | Status |
|---|---|---|
| `rvce cgpa --sgpa 8.4 9.1 8.7 8.9` | Calculates your CGPA from semester SGPAs | Ready |
| `rvce attendance --attended 32 --total 42 --target 85` | Tells you how many classes you need to reach a target | Ready |
| `rvce bunk --attended 40 --total 42 --target 85` | Tells you how many classes you can miss and stay on target | Ready |
| `rvce contests --upcoming` | Lists upcoming Codeforces contests | Ready |
| `rvce pomodoro --work 25 --break 5 --rounds 4` | Runs a Pomodoro work/break countdown timer | Ready |

## Usage

### Track assignments

```bash
rvce todo add "DBMS assignment" --due 2027-02-10
rvce todo list
rvce todo done 1
```

Tasks are sorted by due date, with overdue and due-today labels. Completed tasks
remain visible and keep their IDs. Dates use `YYYY-MM-DD` and your local calendar
date. Data is stored in `todo.json` under the platform's `rvce-cli` app-data folder,
not the working directory. Invalid data is reported without overwriting the file.

### Calculate your CGPA

Use `--sgpa` and provide one SGPA value for each semester:

```bash
rvce cgpa --sgpa 8.4 9.1 8.7 8.9
```

Output:

```text
CGPA: 8.78
```

### Check your attendance

Give the number of classes attended and held so far, plus your target percentage:

```bash
rvce attendance --attended 32 --total 42 --target 85
```

Output:

```text
Current: 76.2%  |  You need to attend the next 25 classes to reach 85%.
```

### Find upcoming Codeforces contests

```bash
rvce contests --upcoming
```

The table lists scheduled contests in order of start time, with the date and
time in IST, duration, and time until each contest starts. `Starts In` uses
your computer's clock. Run the command again to refresh the countdown.

## Quick start

You need Python 3.10 or newer.

```bash
git clone https://github.com/acmrvce/rvce-cli-opensource.git
cd rvce-cli-opensource

python -m venv .venv
source .venv/bin/activate          # macOS / Linux / WSL
# source .venv/Scripts/activate    # Windows (Git Bash)
# .venv\Scripts\Activate.ps1       # Windows (PowerShell)

python -m pip install -e ".[dev]"

rvce --help
pytest
```

## Contributing

New to open source? Start here:

1. Read the [Contributor Handbook](docs/handbook.md) ([Word version](docs/rvce-cli-contributor-handbook.docx)).
2. Follow [CONTRIBUTING.md](CONTRIBUTING.md) to set up and open your first PR.
3. Pick a `good first issue` from the [issues tab](https://github.com/acmrvce/rvce-cli-opensource/issues).

### Browse open issues

These links filter GitHub's issues list live:

| Category | Who it's for | Link |
|---|---|---|
| 🟢 Starter (unclaimed) | First-time contributors | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open+no:assignee+label:%22%F0%9F%9F%A2+Starter%22) |
| 🟡 Feature (unclaimed) | New self-contained commands | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open+no:assignee+label:%22%F0%9F%9F%A1+Feature%22) |
| 🟠 Advanced (unclaimed) | APIs, files, or caching | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open+no:assignee+label:%22%F0%9F%9F%A0+Advanced%22) |
| 🔴 Core | Shared infrastructure | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open+label:%22%F0%9F%94%B4+Core%22) |
| `needs-discussion` | Design open — comment before coding | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open+label:needs-discussion) |
| All open issues | Everything still to be solved | [View open](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:open) |
| Closed issues | Completed work | [View closed](https://github.com/acmrvce/rvce-cli-opensource/issues?q=is:issue+is:closed) |

Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE)
