# Current task

## Prepare the release pull request for 0.3.0

This file does not authorize commit, push, merge, environment sync, tagging or
deployment.

- **Goal and scope:** the release pull request content for 0.3.0 per `RELEASE.md` section 2:
  `__version__`, a dated `CHANGELOG.md` section (release date 2026-12-01), and the
  `docs/upgrading.md` section 0.2.0 to 0.3.0. 0.3.0 is a minor release: changed
  configuration semantics ([ADR-004](docs/adr/004-single-user-mode-and-allowlists.md)) and the
  dropped Python 3.10 ([ADR-005](docs/adr/005-supported-python-versions.md)). No tag, no push, no merge.
- **Owner role and provider:** developer (Claude Code), with an independent reviewer pass
  before the PR leaves draft.
- **Branch/worktree:** `claude-clients/zealous-goldberg-9r4ou5` (assigned by the
  session), draft PR against `main`.
- **Validation evidence:** `.devflows/verify`, `python3 .devflows/run.py package` and
  `tools/check_release.py --tag v0.3.0`.
- **Risks/unknowns:** the tag and the Release follow only after merge and a separate approval.
- **Next action and required approval:** push and draft PR; merge and the tag each need a
  separate approval.

## Delivery boundary

- New work starts from `main` through the project launcher and an isolated worktree.
- Architecture requires an ADR plus explicit Onno approval.
- Commit, push, and draft PR require guarded confirmation.
- Merge, production environment changes, deployment, and rollback each require a new,
  exact Onno approval.
