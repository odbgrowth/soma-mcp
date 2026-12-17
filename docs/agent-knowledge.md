# Agent knowledge for SOMA MCP

Project knowledge collected for every agent (Claude Code, Codex, local models). It comes from
the Claude memory of an earlier workstation, converted on 5 October 2026. On a conflict, the code,
`AGENTS.md`, `CLAUDE.md` and the ADRs (`docs/adr/`) take precedence. This repository is public:
this file holds only knowledge that is safe to share here.

## Working agreements and rules

- **Public boundary.** This repository is the only approved public SOMA repository. Most of this
  project's memory was about internal infrastructure and tenant data. That knowledge does not belong
  in a public repository and was deliberately left out; it lives in the private repositories of the
  SOMA project. Never add internal infrastructure, tenant data or customer data here
  (see "Repository privacy" in `AGENTS.md`).
- **Do not work around sandbox refusals.** When the sandbox classifier refuses a destructive command
  (for example deleting data on a remote host) or a tool call, do not retry the same command through
  another tool. Explain what you meant to do and give the user the exact command (26 August 2026).

## Pitfalls and lessons

- **Shared JSON state files of a running service.** Write them only with the same atomic write
  pattern plus `flock` that the application itself uses; never overwrite them directly, because the
  service may write to them at the same time.
- **Anthropic workspace spend limits** cannot be read or set through an API (checked against the
  documentation on 26 August 2026); a spend cap is a manual attestation, not automatic enforcement.
- **Checking that variables are present in an env file.** A naive `grep -o '^[A-Z_]*='` can give a
  false negative; check by actually sourcing the file, without printing the values.
