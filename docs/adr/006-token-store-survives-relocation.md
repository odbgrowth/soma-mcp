# ADR-006: The OAuth token store survives a moved data directory

Status: Accepted (approved by Onno on 2026-12-16).

Date: 2026-12-16

## Context

`FileTreeStore` (py-key-value-aio) writes a `<collection>-info.json` next to each collection
directory in `$SOMA_DATA/mcp_oauth/`. That file records the absolute path of the collection
directory. When the data directory moves (another `SOMA_DATA`, a restored backup, a new
volume mount), the recorded path points outside the store. Upstream checks every path
against the store root, so every read and write in that collection raises
`PathSecurityError`: OAuth client registration and token exchange fail until someone removes
the files by hand.

The recorded path adds no protection of its own. The containment check that refuses a path
outside the store runs on every access, whatever the info file says. When the info file is
missing, upstream writes a new one with the current path, and the existing encrypted entries
are read as before.

## Decision

At startup, before the store is built, SOMA deletes every `*-info.json` directly in the token
store directory whose recorded directory does not resolve to `<store>/<collection>`. It logs
one warning with the number of files and the old path. Upstream then recreates each info file
with the correct path. An info file that cannot be read or parsed is left alone, so that case
behaves as before.

SOMA deletes rather than rewrites: it does not write the upstream file format itself.

## Alternatives considered

- Refusing to start with a clear message. Simpler, but the server stays down until someone
  removes the files by hand, and the fix is always the same deletion.
- Documenting the manual cleanup only. Leaves the outage in place and depends on the operator
  finding the documentation.

## Consequences

- Moving or restoring the data directory keeps every registered client and issued token.
- The store format on disk, the sanitization strategies, the encryption and the 0700
  ownership checks are unchanged (see ADR-003).
- A test moves a populated store to a new directory and reads every entry back; another
  proves an unmoved store is left untouched.
