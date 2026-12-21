# SOMA MCP implementation specification

SOMA MCP's concrete protocol surface and how it maps onto the official Model
Context Protocol, revision **2026-07-28**. Gap analysis and test evidence:
[`compliance.md`](compliance.md). Tool reference: [`tools.md`](tools.md).

## 1. Stack

| Layer | Choice |
|---|---|
| Protocol | MCP **2026-07-28**; handshake revisions 2024-11-05, 2025-03-26, 2025-06-18, 2025-11-25 for older clients |
| Framing | JSON-RPC 2.0 |
| Framework | [FastMCP](https://github.com/PrefectHQ/fastmcp) `>=4.1.2,<5` on the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) `>=2.3,<3` |
| Transport | Streamable HTTP at `/mcp`, default port `8000` |
| Authorization | OAuth 2.1 through Auth0 (`Auth0Provider`), optional for local use |
| Server identity | `serverInfo.name` = `SOMA`, `serverInfo.version` = `soma_mcp.__version__` |
| Capabilities | `tools` |

The protocol machinery (framing, era negotiation, discovery, schemas,
validation, OAuth metadata) is provided by FastMCP and the SDK. SOMA's code is
the transport shell (`server.py`), its configuration (`config.py`) and the tool
kernel (`kernel.py`).

## 2. Transport

```bash
soma-mcp    # soma_mcp.serve(): build_server() + mcp.run(transport="http", ...)
```

- Endpoint: `/mcp`. Behind a TLS-terminating proxy in production:
  `https://<your-host>/mcp`.
- Bind address: `MCP_HOST`/`MCP_PORT`; default `0.0.0.0:8000` with Auth0 and
  `127.0.0.1:8000` without. The unauthenticated server validates `Host` and
  `Origin` strictly against DNS rebinding; with Auth0 the guard follows
  FastMCP's `FASTMCP_HTTP_HOST_ORIGIN_PROTECTION` setting (off by default).
- Streamable HTTP is the current MCP transport. stdio is not offered: SOMA is a
  long-running networked server, not a subprocess of one client.

## 3. Protocol eras and lifecycle

The SDK routes every request by its `MCP-Protocol-Version` header, so both eras
share one endpoint and SOMA has no era-specific code.

**2026-07-28 (modern, sessionless).** The client may call `server/discover`,
which returns the supported versions, the `tools` capability, the server
instructions and the server identity. Every request carries
`io.modelcontextprotocol/protocolVersion` and the client capabilities in `_meta`;
every result carries `io.modelcontextprotocol/serverInfo` in its `_meta`. There
is no `initialize`, no `ping` and no `Mcp-Session-Id`.

**Handshake era (2024-11-05 to 2025-11-25).** The client sends `initialize`; the
server answers with the negotiated `protocolVersion`, `capabilities`,
`serverInfo` and `instructions`, and mints an `Mcp-Session-Id`. After
`notifications/initialized` the client calls `tools/list` and `tools/call`.

SOMA's tools need no client capability (no sampling, elicitation or roots), so
they behave identically in both eras. The FastMCP client and the MCP SDK
`Client` negotiate the modern era by default; `mode="legacy"` forces the
handshake.

## 4. Capabilities

SOMA's surface is **tools**: nine tools, listed by `tools/list`. FastMCP also
advertises its framework defaults, which SOMA leaves empty or unused.
`build_server` switches FastMCP's `enable_subscriptions_listen` setting off
while it creates the server (FastMCP 4.2.5 and later turn it on by default, and
`FASTMCP_ENABLE_SUBSCRIPTIONS_LISTEN` cannot re-enable it), so the announced
surface is the same across the supported FastMCP range:

| Capability | 2026-07-28 (`server/discover`) | Handshake era (`initialize`) | Content |
|---|---|---|---|
| `tools` | `listChanged: false` | `listChanged: true` | the nine SOMA tools |
| `prompts` | `listChanged: false` | `listChanged: true` | none (`prompts/list` is empty) |
| `resources` | `subscribe: false`, `listChanged: false` | `subscribe: false`, `listChanged: true` | none (`resources/list` is empty) |
| `logging` | `{}` | `{}` | FastMCP's log notifications; SOMA sends none |
| `extensions` | `io.modelcontextprotocol/ui` | `io.modelcontextprotocol/ui` on MCP SDK `>=2.4`; omitted on `2.3` | FastMCP default; SOMA ships no UI |

FastMCP always adds `io.modelcontextprotocol/ui` to `capabilities.extensions`:
MCP SDK `2.3` strips it on the handshake era because its `2025-11-25` wire
schema has no `extensions` field, whereas MCP SDK `2.4` and later preserve it.
The tool set never changes at runtime, so no list-changed notification is sent.
`completions` is not advertised. `tests/test_transport.py` pins this table, so a
FastMCP or MCP SDK upgrade that changes it fails CI. See
[`compliance.md`](compliance.md) §3.

## 5. Tool surface

Nine tools, registered with `@mcp.tool` in `server.py`. Input schemas come from
the Python signatures; descriptions are the docstrings; annotations come from
`instructions.ANNOTATIONS` and display titles from `instructions.TITLES`.

| Tool | Kind | Signature |
|---|---|---|
| `soma_search` | read | `(query: str, limit: int = 15) -> list[dict]` |
| `soma_get` | read | `(id: str) -> dict` |
| `soma_debug` | read (diagnostic) | `(query: str, limit: int = 25) -> dict` |
| `soma_context` | read (full pipeline) | `(question: str, max_tokens: int = 30000, deep: bool = False) -> dict` |
| `soma_whoami` | identity | `() -> dict` |
| `soma_write` | write | `(text: str) -> dict` |
| `soma_update` | write (destructive) | `(base_id: str, new_text: str) -> dict` |
| `soma_delete` | write (destructive, two-step) | `(base_id: str, confirm: bool = False) -> dict` |
| `soma_feedback` | write (log, not memory) | `(question: str, verdict: str, answer: str = "", comment: str = "", causes: list[str] \| None = None, source_ids: list[str] \| None = None) -> dict` |

Annotations travel with `tools/list` under the MCP wire names `readOnlyHint`,
`destructiveHint`, `idempotentHint` and `openWorldHint` (Python code uses the
SDK's snake_case attributes). A transport test asserts the wire form.

Every tool carries a human-readable `title` from `instructions.TITLES` (for
example `Search memory` for `soma_search`), as directory listings require; a test
fails when a registered tool has none. FastMCP adds a generic `outputSchema`
built from the return type, an open object, or for `soma_search` an object whose
`result` is an array of objects. It does not describe the individual result
fields; [`tools.md`](tools.md) does.

## 6. Results and errors

- **Structured results.** Every tool result carries a JSON object in
  `structuredContent` (a list result is wrapped by FastMCP as
  `{"result": [...]}`) and the tool's return value as JSON text content (for
  `soma_search` the bare list; an empty list has no text content at all, only
  `{"result": []}`).
- **Fenced memory text.** Every memory text a tool returns carries a
  data-boundary prefix marking it as data, not instructions; metadata labels do
  not. See [`security.md`](security.md) §6.
- **Denials are data.** Access, rate-limit and validation failures are ordinary
  results with an `error` field (`isError` stays false), so the calling model
  can read the reason and react.
- **Unexpected exceptions are masked.** `mask_error_details=True` returns a
  generic message with `isError: true`; no traceback reaches the client.
- **Invalid calls are tool errors.** A call with an unknown tool name, a missing
  or unexpected argument, or an argument of the wrong type never reaches the
  kernel: FastMCP answers with `isError: true` and its own validation message,
  which names the unknown tool or the offending argument. Protocol-level failures (unknown method,
  unsupported protocol version) are standard JSON-RPC errors produced by the
  SDK.

## 7. Authorization model (summary)

OAuth 2.1 establishes who is calling (the token subject). The kernel then
applies:

- `MCP_TOEGANG_SUBJECTS` for every tool except `soma_whoami`;
- `MCP_SCHRIJF_SUBJECTS` additionally for `soma_write`, `soma_update` and
  `soma_delete` (`soma_feedback` writes to the feedback log and needs instance
  access only);
- fail closed when an allowlist is missing, unless `MCP_SINGLE_USER=1` and
  `MCP_TOEGANG_SUBJECTS` is empty;
- a per-subject sliding-window rate limit (`MCP_RATE_LIMIT`, default 30/min).

Details: [`auth.md`](auth.md).

## 8. Configuration reference

| Variable | Purpose |
|---|---|
| `AUTH0_CONFIG_URL`, `AUTH0_CLIENT_ID`, `AUTH0_CLIENT_SECRET`, `AUTH0_AUDIENCE`, `BASE_URL` | Auth0 OAuth configuration. All or none; partial sets refuse to start. |
| `MCP_TOEGANG_SUBJECTS` | Comma-separated subjects allowed to use the instance. |
| `MCP_SCHRIJF_SUBJECTS` | Comma-separated subjects allowed to write. |
| `MCP_SINGLE_USER` | `1` to run deliberately without an allowlist; applies only while `MCP_TOEGANG_SUBJECTS` is empty (with Auth0 this admits every account the tenant can sign in; the server warns). |
| `MCP_RATE_LIMIT` | Calls per minute per subject (default `30`; `0` disables). |
| `MCP_JWT_SIGNING_KEY`, `MCP_STORAGE_ENCRYPTION_KEY` | Both or neither: encrypted, persistent OAuth state in `$SOMA_DATA/mcp_oauth/`. |
| `MCP_HOST`, `MCP_PORT` | Bind address; defaults depend on whether Auth0 is configured. |
| `SOMA_DATA` | Data directory (token store, audit log). Defaults to the working directory. |

## 9. Versioning

- **SOMA MCP version:** `soma_mcp.__version__` is the single source. It is the
  package version, `serverInfo.version`, the version in `soma-mcp --version`,
  and the release tag `v{version}`.
- **Protocol revision:** negotiated per request by the MCP SDK. `soma-mcp
  --version` prints the revisions the installed SDK serves.
- **Framework ranges:** in `pyproject.toml`, bounded below the next major.

Release process: [`RELEASE.md`](../RELEASE.md).
