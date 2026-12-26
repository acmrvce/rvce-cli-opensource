# rvce-cli

Small, useful terminal utilities for RVCE students, built by students as part of the ACM RVCE Open Source Program.

## Commands

| Command | What it does | Status |
|---|---|---|
| `rvce cgpa --sgpa 8.4 9.1 8.7 8.9` | Calculates your CGPA from semester SGPAs | Ready |
| `rvce weighted-cgpa --sem 8.4:20 --sem 9.1:24` | Calculates your CGPA weighted by semester credits | Ready |
| `rvce attendance --attended 32 --total 42 --target 85` | Tells you how many classes you need to reach a target | Ready |
| `rvce contests --upcoming` | Lists upcoming Codeforces contests | Ready |

## Usage

### Calculate your CGPA

Use `--sgpa` and provide one SGPA value for each semester:

```bash
rvce cgpa --sgpa 8.4 9.1 8.7 8.9
```

Output:

```text
CGPA: 8.78
```

### Calculate your credit-weighted CGPA

Repeat `--sem` once for each semester, providing its SGPA and total credits as
`SGPA:credits`:

```bash
rvce weighted-cgpa --sem 8.4:20 --sem 9.1:24
```

Output:

```text
Weighted CGPA: 8.78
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

pip install -e ".[dev]"

rvce --help
pytest
```

## Contributing

New to open source? Start here:

1. Read the [Contributor Handbook](docs/handbook.md) ([Word version](docs/rvce-cli-contributor-handbook.docx)).
2. Follow [CONTRIBUTING.md](CONTRIBUTING.md) to set up and open your first PR.
3. Pick a `good first issue` from the [issues tab](https://github.com/acmrvce/rvce-cli-opensource/issues).

Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE)
