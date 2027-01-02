# Changelog

This project uses [semantic versioning](https://semver.org).

## [Unreleased]

### Added

- Project scaffold with automatic command discovery
- `rvce cgpa` command
- `rvce attendance` command
- `rvce report` for attendance across multiple subjects in a CSV
- `rvce bunk` command
- Placeholder for `rvce contests`
- TOML config file support (`config.toml` / `RVCE_CLI_CONFIG`) for default command values (wired into `rvce attendance --target`)
- `rvce now --file timetable.csv` shows the current and next class in IST (#141)

### Fixed

- Print CLI error messages to `stderr` instead of `stdout`

### Changed
