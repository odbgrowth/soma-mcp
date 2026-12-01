# ADR-005: Supported Python versions are 3.11 to 3.14

Status: Accepted (approved by Onno on 2026-12-01).

Date: 2026-12-01

## Context

Python 3.10 reaches end-of-life in October 2026. The patched `dnspython` 2.9.x, which fixes
CVE-2026-114605 and CVE-2026-128089, requires Python 3.11, so on 3.10 the dependency-floor
audit could only ignore those two advisories. FastMCP 4.2 and later also require Python 3.11,
so 3.10 stays on FastMCP 4.1.8.

## Decision

Supported is Python 3.11 to 3.14. Python 3.10 is dropped: `requires-python` is `>=3.11`, CI
tests 3.11 to 3.14, and the floor job runs on the lowest supported Python without any
ignored advisory.

A Python version is dropped when it is end-of-life or when a dependency no longer ships
security fixes for it. The drop happens in a minor release.

## Alternatives considered

Keeping 3.10 with the two advisories ignored. That leaves a known vulnerability unfixed in a
supported configuration and ties the project to an end-of-life interpreter.

## Consequences

- Operators should move to Python 3.11 or newer. Staying on Python 3.10 means staying on 0.2.0,
  which gets no more security fixes and keeps a `dnspython` without the patch for the two
  advisories above.
- The floor audit ignores nothing.
- The check name of the floor job no longer names a Python version, so it does not change
  when the lowest supported Python does. `tests/test_release.py` fails when `requires-python`,
  the classifiers, the tests matrix, the floor job's `python-version` and `PROJECT.yaml` name
  different lowest versions.
- This ADR changes the Python version compatibility point in ADR-003.
