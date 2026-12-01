# Current task

## Support Python 3.11 to 3.14 and drop the audit ignores

This file does not authorize commit, push, merge, environment sync, tagging or
deployment.

- **Goal and scope:** `requires-python`, classifiers, tool targets, the CI matrix
  and the floor job move to Python 3.11 to 3.14, the floor audit ignores no
  advisory, and the documents match ([ADR-005](docs/adr/005-supported-python-versions.md)).
  No version bump, no tag, no release.
- **Owner role and provider:** developer (Claude Code), with an independent
  reviewer pass before the PR leaves draft.
- **Branch/worktree:** `claude-clients/zealous-goldberg-9r4ou5` (assigned by the
  session), draft PR against `main`.
- **Validation evidence:** `.devflows/verify`, the full test suite on Python 3.11,
  and the floor job replayed on Python 3.11 with `pip-audit` and no ignores.
- **Risks/unknowns:** the `main` ruleset lists the old check names; it changes in
  the same window as the merge (`RELEASE.md`, "Repository settings").
- **Next action and required approval:** push and draft PR; merge needs a separate
  approval.

## Delivery boundary

- New work starts from `main` through the project launcher and an isolated worktree.
- Architecture requires an ADR plus explicit Onno approval.
- Commit, push, and draft PR require guarded confirmation.
- Merge, production environment changes, deployment, and rollback each require a new,
  exact Onno approval.
