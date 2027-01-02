# RVCE Website Data Policy

This document records how `rvce-cli` commands get data from the RVCE website
(Issue #130).

## 1. Live vs. bundled data

`rvce.edu.in` currently blocks automated CLI requests with HTTP 403. Commands
must **never** work around that block with fake browser headers, user-agent
spoofing, scraping tricks, or third-party proxies.

- **Slow-changing data** (`#131` faculty directory, `#134` academic calendar,
  and similar): stored as hand-checked JSON files bundled inside
  `src/rvce_cli/data/`.
- **Live or high-stakes data** (`#132` notices, `#133` exam schedules): stays
  blocked until repository admins obtain an official feed, export, or allowlist
  from the RVCE web team. Once an approved live source exists, those commands
  should cache responses with `rvce_cli.core.cache`.

## 2. Maintaining bundled datasets

Bundled JSON files live in `src/rvce_cli/data/` and are refreshed once per
semester or when the corresponding official page changes. Updates arrive as
normal contributor pull requests reviewed by maintainers.

## 3. Shared schema and loader

All bundled datasets follow this JSON structure and are loaded via
`rvce_cli.core.data`:

```json
{
  "entries": [
    {
      "source_url": "https://rvce.edu.in/department/cse",
      "checked_at": "2027-01-02"
    }
  ]
}
```

- Top-level `official_url` is optional; if present, it is validated too.
- Every entry must include:
  - `source_url`: an `https://` URL on `rvce.edu.in` (or a subdomain such as
    `www.rvce.edu.in`), with no whitespace or embedded credentials.
    Do **not** use `rvce.ac.in` — that domain belongs to a different college.
  - `checked_at`: a strict `YYYY-MM-DD` date marking when the entry was last
    verified against the official page.
- Additional command-specific fields are preserved as-is.

```python
from rvce_cli.core.data import load_dataset, warn_if_stale

dataset = load_dataset("faculty")
warn_if_stale(
    dataset.oldest_checked_at,
    source_url=dataset.source_urls[0] if dataset.source_urls else None,
)
```

## 4. Staleness warnings

By default, data older than **180 days** (6 months) triggers a warning on
`stderr` telling the user when it was last checked and where to confirm it.
Commands that change more often (for example, a per-semester calendar) can pass
a tighter `max_age_days` value. Both `is_stale()` and `warn_if_stale()` accept
an optional `today` date so tests stay deterministic.
