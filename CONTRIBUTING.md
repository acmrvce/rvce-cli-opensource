# Contributing to rvce-cli

This is the short version. The full guide is the [Contributor Handbook](docs/handbook.md).

## Rules

- Your first PR must be a 🟢 Starter issue.
- Comment `/claim` on an issue and wait for a repo admin to assign it to you before you start.
- One open issue per person at a time.
- If there is no activity for 5 days, the issue is unassigned. The timer pauses once your PR is open. If you can't finish, comment `/unclaim`.
- One PR per issue. Keep it small (ideally under 200 lines) and don't change unrelated files.
- Every code change needs tests. No tests, no merge.
- CI must be green before review starts. On your first PR, an admin may need to approve the CI run.
- Branches are named `type/issue-number-short-description`, and commits follow `type: short description`. Types: `feat`, `fix`, `docs`, `test`, `refactor`.
- You can use AI tools, but you must understand every line, and say so in the PR if a significant part was AI-generated.
- Reviews happen within 48 hours. If it has been longer, one polite reminder is fine.

## Reviewers

Issues are assigned and PRs are reviewed by the repository admins: [@aaaruuussshh](https://github.com/aaaruuussshh), [@aditya-sridhar-git](https://github.com/aditya-sridhar-git), [@AnvithaCodes](https://github.com/AnvithaCodes), [@Chaitanya-G41](https://github.com/Chaitanya-G41), [@Inika15](https://github.com/Inika15), [@nandhinithangaraj1411](https://github.com/nandhinithangaraj1411), [@nilaprabob](https://github.com/nilaprabob), [@siriydeepak](https://github.com/siriydeepak).

## Set up (once)

Fork the repository on GitHub, then:

```bash
git clone https://github.com/<your-username>/rvce-cli-opensource.git
cd rvce-cli-opensource
git remote add upstream https://github.com/acmrvce/rvce-cli-opensource.git

python -m venv .venv
source .venv/bin/activate   # see the README for Windows
python -m pip install -e ".[dev]"
```

## For every contribution

1. Find an issue and comment `/claim`. Wait until it is assigned to you.
2. Add a line describing your change under the appropriate section in `CHANGELOG.md` (`Added`, `Fixed`, or `Changed`).
3. Branch from the latest main:
   ```bash
   git checkout main
   git pull upstream main
   git checkout -b feat/42-short-description
   ```
4. Write your code **and tests**.
5. Run the same checks CI runs:
   ```bash
   ruff format .
   ruff check .
   pytest
   ```
6. Commit using Conventional Commits: `feat: add gpa-to-percentage command (#42)`.
7. Push, open a PR, fill in the template and write `Closes #42`.

## Adding a new command

1. Create `src/rvce_cli/commands/<name>.py`.
2. Put the logic in a plain function, and define `app = typer.Typer()` with an `@app.command()` function that calls it.
3. Add `tests/test_<name>.py`.

That's it. `main.py` discovers the command automatically. Use [`cgpa.py`](src/rvce_cli/commands/cgpa.py) and [`test_cgpa.py`](tests/test_cgpa.py) as your reference.

Changes to `core/` or `main.py` are Core issues and need maintainer discussion first.

Commands that use data from `rvce.edu.in` must follow the [RVCE Website Data Policy](docs/rvce-data.md).
