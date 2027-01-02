# Changelog

This project uses [semantic versioning](https://semver.org).

## [Unreleased]

### Added

- Offline faculty lookup with source links and checked dates (#131; dataset pending verification).
- `rvce todo` to track assignments with due dates and completion status (#50)
- Project scaffold with automatic command discovery
- `rvce cgpa` command
- `rvce attendance` command
- `rvce report` for attendance across multiple subjects in a CSV
- `rvce bunk` command
- Placeholder for `rvce contests`
- Multi-site support (`--site codeforces|codechef|leetcode|all`) and a `Site` column for `rvce contests`
- TOML config file support (`config.toml` / `RVCE_CLI_CONFIG`) for default command values (wired into `rvce attendance --target`)
- `rvce now --file timetable.csv` shows the current and next class in IST (#141)
- `rvce pomodoro` command for running work/break focus sessions
- Shared packaged RVCE data loader (`rvce_cli.core.data`) with `rvce.edu.in` URL validation, staleness warnings, and data policy doc (`docs/rvce-data.md`)

### Fixed

- Print CLI error messages to `stderr` instead of `stdout`

### Changed
