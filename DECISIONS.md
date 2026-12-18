# Decisions

Accepted architecture decisions live in `docs/adr/`.

- ADR-001: vendor-neutral Claude Code and Codex foundation.
- ADR-002: `soma-mcp` is the sole approved public repository.
- ADR-003 (accepted 2026-10-13): MCP Python SDK v2, FastMCP 4 and
  protocol 2026-07-28; encrypted `FileTreeStore` for OAuth state; fail-closed
  configuration; loopback bind and DNS-rebinding guard without authentication;
  one version source and tag-driven releases.
- ADR-004 (accepted 2026-11-19): single-user mode applies only without an access
  allowlist; next to a configured one, a missing allowlist fails closed.
- ADR-005 (accepted 2026-12-01): supported Python is 3.11 to 3.14; a version is dropped in a minor release
  when it is end-of-life or a dependency stops shipping security fixes for it.
- ADR-006 (accepted 2026-12-16): at startup, a token store info file that records a directory other than its own
  collection is deleted, so upstream recreates it and a moved data directory keeps working.
- 2026-11-25: the announced surface stays fixed (nine tools, no prompts or resources); `subscriptions/listen` and
  its `listChanged`/`subscribe` announcements stay off, forced at build time regardless of environment. No ADR: the
  surface does not change.
- 2026-12-02: `py-key-value-aio` `<0.6` is allowed in the `auth` extra without an ADR: the store class, the V1 file
  naming, the Fernet wrapper and the format on disk are unchanged (see ADR-003); a test pins the file names.
