**ACM RVCE**

**rvce-cli**

**Open Source Contributor Handbook**

*Everything you need to make your first real open source contribution: from cloning the repo to getting your code shipped in a public release.*

Projects & Research Team, ACM RVCE

Version 1.0

# 1. Welcome

Welcome to the ACM RVCE Open Source Program. Over the next few weeks you will build and ship **rvce-cli**, a command-line tool for RVCE students, the same way real open source projects like Kubernetes, React or pandas are built: through public issues, pull requests, code review, automated tests and versioned releases.

This handbook explains what the project is, how to set up your machine, the exact workflow for contributing, the rules everyone follows, and how your work will be recognised. Read it once fully before your first contribution, then keep it open as a reference.

## What you will walk away with

- Merged pull requests in a public GitHub repository with your name on them.

- Hands-on experience with Git beyond add, commit and push: branching, rebasing, resolving conflicts.

- Experience giving and receiving code review, which is the single most valuable skill for internships.

- Your code shipped to a real package index (PyPI) and installed by other students.

- The confidence to contribute to large open source projects and apply to programs like GSoC, LFX and Outreachy.

> **No experience needed.** If you can write a basic Python function, you can contribute. There are issues for complete beginners, and mentors will help you through your first pull request.

# 2. Open Source in Five Minutes

**Open source software** is software whose source code is publicly available for anyone to read, use, modify and improve, under a licence that permits this. Linux, Python, VS Code, Android and most of the internet run on it.

## How an open source project actually works

Every healthy project has the same basic loop:

1.  Someone finds a bug or an idea and opens an **issue** describing it.

2.  A contributor claims the issue, makes changes in their own copy (a **fork**) on a separate **branch**.

3.  They open a **pull request (PR)** asking the project to accept those changes.

4.  **Continuous Integration (CI)** automatically runs tests and style checks on the PR.

5.  A **maintainer** reviews the code, asks questions or requests changes.

6.  Once approved and green, the PR is **merged**. Eventually it ships in a **release**.

rvce-cli follows exactly this loop. Nothing is simulated. Your PR will be reviewed by a real maintainer and your code will ship in a real release.

## Who is who

| **Role** | **What they do** |
|----|----|
| Contributor | Picks up issues, writes code, docs and tests, opens PRs. **This is you.** |
| Reviewer | Reads PRs, leaves feedback, approves good changes. Senior contributors become reviewers. |
| Triager | Labels new issues, closes duplicates, asks reporters for missing details. |
| Maintainer | Owns the project direction, merges PRs, cuts releases. ACM core team to start with. |
| Mentor | Your go-to person when you are stuck. Each mentor supports a small group of contributors. |

Roles rotate during the program. Strong contributors will be invited to review, triage and even manage a release.

# 3. The Project: rvce-cli

**rvce-cli** is a terminal tool that bundles small, useful utilities for RVCE students into one command. Once installed, a student can type commands like these:

```text
$ rvce cgpa --sgpa 8.4 9.1 8.7 8.9
CGPA: 8.78

$ rvce attendance --attended 32 --total 42 --target 85
Current: 76.2%  |  You need to attend the next 25 classes to reach 85%.

$ rvce contests --upcoming
                        Upcoming Codeforces Contests
┌───────────────────────────────┬────────────────────┬──────────┬───────────┐
│ Contest                       │ Start (IST)        │ Duration │ Starts In │
├───────────────────────────────┼────────────────────┼──────────┼───────────┤
│ Codeforces Round 990 (Div. 2) │ 10 Nov 2024, 20:05 │ 2h       │ 2d 4h 12m │
│ Codeforces Round 991 (Div. 3) │ 17 Nov 2024, 20:05 │ 2h 15m   │ 9d 4h 12m │
└───────────────────────────────┴────────────────────┴──────────┴───────────┘
```

## Why a CLI?

- **Small, independent pieces.** Each command lives in its own file, so many people can contribute at once without stepping on each other.

- **Easy to test.** Commands take input and print output, which makes automated testing straightforward.

- **Real distribution.** It will be published to PyPI with the v1.0 release, so anyone can run `pip install rvce-cli`.

## Tech stack

| **Area** | **Tool** | **Why** |
|----|----|----|
| Language | Python 3.10+ | Known by almost every CSE student |
| CLI framework | Typer | Clean syntax, automatic --help pages |
| Terminal output | Rich | Tables, colours and progress bars |
| Testing | pytest | Industry-standard Python testing |
| Lint & format | Ruff | Fast linting and formatting in one tool |
| CI/CD | GitHub Actions | Runs tests on every PR; publishes releases |
| Packaging | pyproject.toml + PyPI | Standard modern Python packaging |

## Repository layout

```text
rvce-cli/
├── .github/
│   ├── ISSUE_TEMPLATE/        # bug report & feature request forms
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml       # runs lint + tests on every PR
├── src/rvce_cli/
│   ├── main.py                # entry point; loads all commands
│   ├── core/                  # shared code: config, HTTP, formatting
│   └── commands/              # ONE FILE PER COMMAND  <- most of your work
│       ├── cgpa.py
│       ├── attendance.py
│       └── contests.py
├── tests/
│   ├── test_cgpa.py
│   └── test_attendance.py
├── docs/                      # user documentation
├── CONTRIBUTING.md
├── CODE_OF_CONDUCT.md
├── CHANGELOG.md
├── LICENSE                    # MIT
└── pyproject.toml
```

> **Golden rule:** Most contributions only touch commands/ and tests/. Changes to core/ or main.py are 🔴 Core issues and need maintainer discussion first.

# 4. Before You Start

## Prerequisites

- A GitHub account with a profile photo and your real name (this is your public portfolio).

- Basic Python: functions, lists, dictionaries, if/else, loops.

- A laptop with Windows, macOS or Linux. Windows users are encouraged to use WSL or Git Bash.

- Willingness to read error messages carefully and ask good questions.

## Install these tools

| **Tool**                            | **Check it works with** |
|-------------------------------------|-------------------------|
| Git                                 | git --version           |
| Python 3.10 or newer                | python --version        |
| A code editor (VS Code recommended) | code --version          |
| GitHub CLI (optional but handy)     | gh --version            |

## Configure Git once

Use the same email as your GitHub account, otherwise your commits will not be linked to your profile.

```bash
git config --global user.name  "Your Full Name"
git config --global user.email "you@example.com"
```

# 5. Setting Up the Project

You only do this once. Allow about 20 minutes.

### Step 1: Fork the repository

Open the rvce-cli repository on GitHub (the link will be shared on the ACM RVCE channels) and click **Fork** in the top right. This creates your own copy at github.com/\<your-username\>/rvce-cli-opensource.

### Step 2: Clone your fork

```bash
git clone https://github.com/<your-username>/rvce-cli-opensource.git
cd rvce-cli-opensource
```

### Step 3: Connect the original repository as "upstream"

This lets you pull in changes other people make.

```bash
git remote add upstream https://github.com/acmrvce/rvce-cli-opensource.git
git remote -v        # should show both origin and upstream
```

### Step 4: Create a virtual environment and install

```bash
python -m venv .venv
source .venv/bin/activate          # macOS / Linux / WSL
# source .venv/Scripts/activate    # Windows (Git Bash)
# .venv\Scripts\Activate.ps1       # Windows (PowerShell)

pip install -e ".[dev]"
```

The -e flag installs in editable mode, so changes you make to the code take effect immediately.

### Step 5: Check everything works

```bash
rvce --help          # lists all commands
pytest               # all tests should pass
ruff check .         # no lint errors
```

> **Stuck?** Setup problems are normal. Post the exact command you ran and the full error message in the \#setup-help channel. Do not just say "it is not working".

# 6. The Contribution Workflow

This is the loop you will repeat for every contribution. Follow it exactly. It is the same workflow used at companies and in large open source projects.

## Step 1: Find an issue

Go to the **Issues** tab. Filter by label to find something that matches your level (see Section 7). Read the full issue, including comments, before claiming it.

## Step 2: Claim it

Comment /claim on the issue. A repo admin will assign it to you. **Do not start work on an issue assigned to someone else.**

## Step 3: Sync and create a branch

Always start from the latest code. Never work directly on main.

```bash
git checkout main
git pull upstream main
git checkout -b feat/42-gpa-to-percentage
```

Branch names follow the pattern type/issue-number-short-description. Types: feat, fix, docs, test, refactor.

## Step 4: Write the code and tests

Make your change, then add or update tests. Run the checks locally before pushing:

```bash
ruff format .
ruff check .
pytest
```

## Step 5: Commit with a clear message

We use **Conventional Commits**. The format is type: short description in present tense.

```bash
git add .
git commit -m "feat: add gpa-to-percentage command (#42)"
```

| **Good commit message**                | **Bad commit message**   |
|----------------------------------------|--------------------------|
| feat: add attendance target calculator | final changes            |
| fix: handle empty SGPA list in cgpa    | fixed bug                |
| docs: add Windows setup steps          | updated readme pls merge |
| test: cover edge cases for contests    | asdf                     |

## Step 6: Push and open a pull request

```bash
git push origin feat/42-gpa-to-percentage
```

GitHub will show a **Compare & pull request** button. Fill in the PR template completely:

- **Title:** same style as the commit, for example feat: add gpa-to-percentage command.

- **Description:** what you changed and why. Write Closes \#42 so the issue closes automatically on merge.

- **How to test:** the exact commands a reviewer can run.

- **Screenshot:** of the terminal output, for any user-visible change.

## Step 7: Wait for CI and review

CI runs automatically. A red ❌ means something failed: click **Details**, read the log, fix it and push again to the same branch. The PR updates itself.

A reviewer will look at your PR within **48 hours**. They may approve it, ask questions, or request changes. See Section 9 for how to handle review.

## Step 8: Merged!

Once approved and green, a maintainer merges it. Your contribution is now part of the project. Clean up and pick your next issue:

```bash
git checkout main
git pull upstream main
git branch -d feat/42-gpa-to-percentage
```

# 7. Issue Levels, Labels and Points

Every issue has a difficulty label. Start at 🟢 and move up. Your **first** PR must be a 🟢 issue, so that everyone learns the workflow on something small.

| **Level** | **What it involves** | **Examples** | **Points** |
|----|----|----|----|
| 🟢 Starter | Docs, typos, small tests, help text | Add examples to --help; add a missing test case; improve README setup steps | 10 |
| 🟡 Feature | A new self-contained command with tests | rvce gpa2pct, rvce exam-countdown, rvce pomodoro | 25 |
| 🟠 Advanced | Commands using APIs, files or caching | rvce contests with Codeforces API; timetable export to .ics | 40 |
| 🔴 Core | Shared infrastructure; needs design discussion | Config file system; plugin auto-loading; response caching layer | 60 |

## Other labels you will see

| **Label** | **Meaning** |
|----|----|
| good first issue | Ideal for your first contribution |
| help wanted | Open for anyone to claim |
| needs-triage | New, not yet reviewed by a triager. Do not claim yet. |
| needs-discussion | The approach is not decided. Comment ideas, do not code yet. |
| bug | Something is broken |
| enhancement | A new feature or improvement |
| blocked | Waiting on another issue or decision |

## Bonus points

| **Activity** | **Points** |
|----|----|
| Filing a good bug report that gets confirmed | 5 |
| Reviewing someone else's PR with useful feedback (once you are a reviewer) | 5 |
| Proposing a new command idea that gets accepted as an issue | 5 |
| Helping someone in \#setup-help resolve their problem | 3 |

# 8. Project Rules

These rules keep the project fair and keep reviews moving.

## Claiming

- **One open issue per person at a time.** Finish or release it before claiming another.

- **5-day time-box.** If there is no activity (commit, PR or comment) for 5 days, the issue is unassigned and given to someone else. The timer pauses once your PR is open.

- If you cannot finish, comment /unclaim. That is completely fine and much better than going silent.

- Only open a PR for an issue that is assigned to you.

## Pull requests

- **One PR = one issue.** Do not bundle unrelated changes.

- Every code change must include tests. No tests, no merge.

- CI must be green before review starts. On your first PR, an admin may need to approve the CI run.

- Keep PRs small. Under 200 lines changed is ideal.

- Do not change files unrelated to your issue, including reformatting other people's code.

## Communication

- Ask questions **on the issue or PR** first, so the answer helps everyone. Use DMs only for personal matters.

- Do not tag maintainers repeatedly asking for review. The 48-hour window is a promise. If it has passed, one polite reminder is fine.

- Comments like "please merge" or "+1" add noise. Use GitHub reactions instead.

## Use of AI tools

You may use AI coding assistants, as professional developers do. However:

- **You must understand every line you submit.** Reviewers will ask you to explain your code.

- Mention in your PR description if a significant part was AI-generated.

- Review and test any AI output yourself before submitting it.

## Licence

rvce-cli is released under the **MIT Licence**. By submitting a PR you agree your contribution is licensed under the same terms. Do not copy code from sources whose licence does not allow it.

# 9. Code Review: What to Expect

Code review is where most of your learning will happen. Getting "changes requested" is **normal and expected**: senior engineers at large companies get it on most of their PRs. It is feedback on the code, not on you.

## What reviewers look for

| **Area** | **Questions a reviewer asks** |
|----|----|
| Correctness | Does it do what the issue asked? Are edge cases handled (empty input, zero, negative numbers)? |
| Tests | Do tests cover normal cases and edge cases? Do they actually fail if the code breaks? |
| Readability | Are names clear? Would a new contributor understand this in six months? |
| Consistency | Does it follow patterns already used in the codebase? |
| Scope | Does it only change what the issue needs? |
| User experience | Is the --help text clear? Are error messages helpful? |

## Responding to review

1.  Read every comment fully before changing anything.

2.  If you agree, make the change and push to the same branch. Reply "Done" or briefly describe what you changed.

3.  If you disagree, explain your reasoning politely. Discussion is welcome and reviewers can be wrong.

4.  If you do not understand a comment, ask. "Could you explain what you mean by X?" is a perfectly good reply.

5.  Do not resolve the reviewer's comment threads yourself; let them resolve them once satisfied.

6.  When you have addressed everything, click **Re-request review**.

## Comment prefixes reviewers use

| **Prefix**  | **Meaning**                                                |
|-------------|------------------------------------------------------------|
| nit:        | Minor style point. Nice to fix, will not block the merge.  |
| question:   | The reviewer wants to understand your choice. Just answer. |
| suggestion: | An idea worth considering. You may decline with a reason.  |
| blocking:   | Must be fixed before the PR can be merged.                 |

# 10. Your First Command: A Worked Example

Here is a complete example of a 🟡 Feature issue, so you can see what a finished contribution looks like.

> **Issue \#42:** Add a gpa2pct command that converts a CGPA to percentage using the formula percentage = (CGPA − 0.75) × 10. Reject values outside 0–10.

## The command: src/rvce_cli/commands/gpa2pct.py

```python
import typer
from rich import print

from rvce_cli.core.formatting import fail

app = typer.Typer()


def to_percentage(cgpa: float) -> float:
    """Convert a CGPA on a 10-point scale to a percentage."""
    if not 0 <= cgpa <= 10:
        raise ValueError("CGPA must be between 0 and 10")
    return round(max(cgpa - 0.75, 0) * 10, 2)


@app.command()
def gpa2pct(cgpa: float = typer.Argument(..., help="Your CGPA, e.g. 8.6")):
    """Convert CGPA to percentage."""
    try:
        print(f"[bold green]{to_percentage(cgpa)}%[/bold green]")
    except ValueError as e:
        fail(str(e))
```

Notice the pattern: the **logic** (to_percentage) is a plain function, separate from the **CLI wrapper** (gpa2pct). This makes the logic easy to test.

Use the shared `fail()` helper for errors: it prints the message and exits with status code 1, matching the other commands.

## The tests: tests/test_gpa2pct.py

```python
import pytest
from rvce_cli.commands.gpa2pct import to_percentage


def test_typical_value():
    assert to_percentage(8.6) == 78.5


def test_perfect_score():
    assert to_percentage(10) == 92.5


def test_low_value_does_not_go_negative():
    assert to_percentage(0.5) == 0


@pytest.mark.parametrize("bad", [-1, 10.1, 15])
def test_out_of_range_raises(bad):
    with pytest.raises(ValueError):
        to_percentage(bad)
```

## Registering the command

Commands in commands/ are picked up automatically by main.py. If an issue says otherwise, follow the instructions in that issue.

## Try it

```text
$ rvce gpa2pct 8.6
78.5%

$ rvce gpa2pct 11
Error: CGPA must be between 0 and 10
```

# 11. Troubleshooting Common Problems

## "My branch is out of date with main"

Other PRs were merged after you started. Rebase your branch on the latest main:

```bash
git fetch upstream
git rebase upstream/main
git push --force-with-lease origin <your-branch>
```

> **Note:** Use --force-with-lease, not --force. It refuses to overwrite work you have not seen, which is safer.

## "I have a merge conflict"

1.  During the rebase, Git stops and lists the conflicting files.

2.  Open each file. Look for the \<\<\<\<\<\<\<, ======= and \>\>\>\>\>\>\> markers.

3.  Edit the file so it contains the correct final version, and delete the markers.

4.  Run git add \<file\>, then git rebase --continue.

5.  Run the tests again, then push with --force-with-lease.

VS Code highlights conflicts and offers "Accept Current / Incoming / Both" buttons, which helps a lot.

## "CI is failing but it works on my machine"

- Click **Details** next to the failing check and read the log from the bottom up.

- Lint failure: run ruff format . and ruff check . --fix, then commit.

- Test failure: run pytest -v locally to see which test failed. Check for files you forgot to git add.

## "ruff, pytest or rvce says command not found"

Almost always, your virtual environment is not active. When it is, your terminal prompt starts with (.venv). If it does not, activate it from the project folder:

```bash
# macOS / Linux / WSL:
source .venv/bin/activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (Command Prompt):
.venv\Scripts\activate.bat
```

On Windows, if PowerShell says running scripts is disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

You need to activate the venv every time you open a new terminal.

If the venv is active and rvce is still not found, the editable install is missing or went into a different Python. Re-run it:

```bash
python -m pip install -e ".[dev]"
rvce --help
```

## "ruff format and ruff check keep failing"

They are two different checks, and CI runs both.

- ruff format fixes layout (spacing, quotes, line breaks). CI runs ruff format --check, which fails if ruff format . would change anything.

- ruff check finds lint problems such as unused imports. ruff check . --fix repairs many of them, but some must be fixed by hand.

To clean everything up before you commit:

```bash
ruff format .
ruff check . --fix
pytest
```

If ruff check still reports errors, read each message (it shows the file and line) and fix those by hand.

## "I committed to main by mistake"

```bash
git branch feat/my-fix          # save your work on a new branch
git reset --hard upstream/main  # reset main back to clean
git checkout feat/my-fix
```

## "I want to fix my last commit message"

```bash
git commit --amend -m "feat: correct message"
git push --force-with-lease
```

# 12. Program Timeline

| **When** | **What happens** | **What you should do** |
|----|----|----|
| Week 0 | Kickoff session: intro to open source, live demo of the full workflow | Attend, finish setup (Section 5), join the community channels |
| Week 1 | Starter issues open. Mentors run office hours. | Get your first 🟢 PR merged |
| Weeks 2–3 | Feature and Advanced issues open. Mid-program check-in. | Take on 🟡 and 🟠 issues; file bugs you notice |
| Week 4 | Top contributors invited to review and triage. Feature freeze at week end. | Finish open PRs; review others' work if invited |
| Week 5 | Bug-fix only. Release candidate published. | Test the release candidate, report bugs |
| Demo Day | v1.0 released to PyPI. Contributor showcase and awards. | Present your contribution; celebrate |

Exact dates will be announced on the ACM RVCE channels.

# 13. Recognition

- **Contributors list:** everyone with a merged PR appears in the README with their GitHub avatar.

- **Release notes:** each release credits contributors by name.

- **Certificates:** issued to everyone with at least one merged PR, listing the number and level of contributions.

- **Leaderboard:** a live points leaderboard, updated automatically from merged PRs.

- **Awards on Demo Day:** Top Contributor, Best First-Year Contributor, Best Reviewer, and Most Helpful Community Member.

- **Maintainer track:** outstanding contributors are invited to become maintainers for the next cohort.

> **For your résumé:** Write it as "Contributed N merged PRs to rvce-cli, an open source Python CLI with X users, including \[your best feature\]", and link to your PRs. Recruiters can click through and see your real work and review history.

# 14. Code of Conduct (Summary)

We want this to be a welcoming space for everyone, regardless of year, branch, background or experience. The full Code of Conduct is in CODE_OF_CONDUCT.md. In short:

- Be respectful and patient. Everyone was a beginner once.

- Critique code, never people.

- No harassment, discrimination, or demeaning language of any kind.

- Do not copy someone else's work or claim credit for it.

- Respect maintainers' decisions, even when you disagree. You may raise your view politely once.

Report concerns privately to any member of the ACM RVCE Projects & Research team. Reports are handled confidentially.

# 15. Frequently Asked Questions

**Q: I am a first-year. Can I join?**

Yes. 🟢 Starter issues are designed for you, and there is a dedicated award for first-year contributors.

**Q: I am not from CSE. Can I still contribute?**

Yes. Documentation, testing and bug reports are real contributions and earn points.

**Q: How many hours a week does this take?**

Around 3–5 hours a week is enough to make steady progress. Contribute as much as your schedule allows.

**Q: What if all the issues at my level are taken?**

New issues are added regularly. You can also propose your own command idea by opening a feature request.

**Q: My PR has not been reviewed in 48 hours. What do I do?**

Leave one polite comment on the PR tagging the reviewers (the repo admins, listed in CONTRIBUTING.md), or mention it in the community channel.

**Q: Can two people work on one issue?**

Only if the issue is marked pair-friendly. Otherwise it is one person per issue.

**Q: My PR was closed. Did I fail?**

No. PRs get closed in every project, for scope, duplication or direction reasons. Read the reason, ask questions if unclear, and pick another issue.

**Q: Can I contribute after the program ends?**

Yes. The repository stays open, and future cohorts will build on it.

# 16. Glossary

| **Term** | **Meaning** |
|----|----|
| Repository (repo) | The project folder, with its full history, hosted on GitHub. |
| Fork | Your personal copy of someone else's repository on GitHub. |
| Clone | Downloading a repository to your computer. |
| Upstream | The original repository you forked from. |
| Origin | Your fork on GitHub. |
| Branch | An independent line of work, so changes do not affect main until merged. |
| Commit | A saved snapshot of changes, with a message describing them. |
| Pull request (PR) | A request to merge your branch's changes into the project. |
| Issue | A tracked task, bug or idea. |
| CI | Continuous Integration: automated checks that run on every PR. |
| Lint | Automatic checks for style problems and likely bugs. |
| Rebase | Replaying your commits on top of the latest main to bring your branch up to date. |
| Merge conflict | When two changes edit the same lines and Git needs a human to decide the result. |
| Maintainer | A person with authority to merge PRs and guide the project. |
| Release | A versioned, published snapshot of the project, such as v1.0.0. |
| Semantic versioning | MAJOR.MINOR.PATCH numbering: breaking changes, new features, bug fixes. |

# 17. Quick Reference Card

Keep this page handy for every contribution.

```bash
# 1. Sync
git checkout main
git pull upstream main

# 2. Branch
git checkout -b feat/<issue>-<short-name>

# 3. Code + test
ruff format . && ruff check . && pytest

# 4. Commit
git add .
git commit -m "feat: <what you did> (#<issue>)"

# 5. Push + open PR
git push origin feat/<issue>-<short-name>

# 6. Update after review
git add . && git commit -m "fix: address review comments"
git push

# 7. Out of date with main?
git fetch upstream && git rebase upstream/main
git push --force-with-lease
```

## PR checklist

> ☐ I was assigned this issue before starting.
>
> ☐ My branch is up to date with upstream/main.
>
> ☐ ruff format, ruff check and pytest all pass locally.
>
> ☐ I added or updated tests for my change.
>
> ☐ My PR title follows Conventional Commits.
>
> ☐ The description includes Closes \#\<issue\> and how to test it.
>
> ☐ I can explain every line of code in this PR.

**Happy contributing. See you in the pull requests!**
