# Faculty snapshot maintenance

The lookup reads `src/rvce_cli/data/faculty.json` through package resources and
does not make network requests. Only one department (CSE) is planned initially.

## Verification blocker

The initial dataset is intentionally empty. On 2027-01-02 the live
`https://rvce.edu.in/cs-faculty` endpoint returned HTTP 403. The indexed copy
contains an old roster, so it is not suitable for claiming current verification.
Populate and review the CSE dataset before merging the draft PR.

## Record format

Each record has `name`, `designation`, `department`, `specialisation`, `email`,
`source_url`, and `checked_on` (YYYY-MM-DD). Use `CSE` for the department code.
Use JSON `null` for unpublished designation, specialisation, or email fields.
Do not derive email addresses from names or other faculty addresses.

Check each entry by hand against an accessible official `rvce.edu.in` faculty
page. `checked_on` means the date the source was actually checked, not a claim
that the college updated it that day. Record the exact supporting URL. Do not
use `rvce.ac.in`, which belongs to another college. Keep only published work
details; exclude personal phones, home addresses, and photos. Honour removal
requests by deleting the record and shipping the updated snapshot.

Tests use fictional records and reserved `.invalid` email addresses. Before
release, build a wheel and confirm that `rvce_cli/data/faculty.json` is present;
install the wheel into an isolated environment and run `rvce faculty --help`
and a lookup from outside the source checkout.
