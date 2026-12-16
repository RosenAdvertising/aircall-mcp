<p align="center"><a href="https://rosenadvertising.com/datalink/?utm_source=github&utm_medium=readme-banner&utm_campaign=aircall-mcp"><img src="https://image.rosenadvertising.com/datalink/readme-banner-v2.png" alt="Ask about hosting with DataLink by Rosen Advertising." width="100%"></a></p>

# Aircall MCP server

## What it does

“Did we miss any inbound calls on January 1, 2024, UTC?”

```python
list_calls(from_ts=1704067200, to_ts=1704153599, page=1, limit=2)
```

Synthetic result

```json
{
  "calls": [
    {
      "id": 42,
      "direction": "inbound",
      "answered_at": null,
      "missed_call_reason": "no_available_agent"
    }
  ],
  "meta": { "returned": 1, "requested_limit": 2, "has_more": false }
}
```

Yes. Call 42 was missed because no agent was available. The page contains just one call. For a longer list, keep both timestamps fixed and check each page before counting missed calls.

This Model Context Protocol (MCP) server helps intake teams work with Aircall from their MCP client.

- Match missed calls to contacts and prioritize repeat callers.
- Review a transcript and summary for promises or deadlines.
- Compare inbound coverage by phone number and team.
- Add a comment or tag, change a contact, start a call or transfer a live call.

## Scope and limits

**22 tools** (14 read · 7 write · 1 delete · 0 unavailable) · **3 prompts** · **6 resources**

Version 0.2.0 targets MCP 2026-07-28 with the Python SDK `mcp>=2.3,<3`. It uses stdio by default. An Aircall account with API access is required. Transcripts require the Aircall AI add-on. Vendor permissions and rate limits apply. The integration is tested with simulated responses and has not been verified against a live account.

- Calls accept `number_id`, `from_ts` and `to_ts` in addition to paging controls. Use Unix seconds for both timestamps. There is no status filter or statistics tool. Filter and compute totals locally.
- Calls, contacts, numbers, users and teams start at `page=1`. The default `limit` is 25 and the maximum is 200. The deprecated `per_page` overrides `limit` when supplied.
- Keep the filters and page size fixed. Advance to the next page if `meta.has_more` is true or unknown on a full page. Stop on false or a short page without a continuation. Report records read and label interrupted or truncated results partial.
- `list_tags` reads one vendor response, truncated locally to `limit` (default 25, maximum 200). Aircall sets the response size. The tool cannot request another page, so a missing tag may still exist.
- Contacts support `query` for search.
- A request times out after 30 seconds. There are no automatic retries. Respect the suggested delay on a rate limit. Check the outcome of a write before repeating it.

## Install

Use Python 3.10 or newer, [uv](https://docs.astral.sh/uv/), Git and an MCP client. Install the locked dependencies from the repository.

```bash
git clone https://github.com/RosenAdvertising/aircall-mcp.git
cd aircall-mcp
uv sync --locked
uv run --locked aircall-mcp-setup
```

In Aircall, open **Admin → API Keys → Own API Key integration**. Setup asks for your API ID and token, stores them and reads your company details to verify access. You can also provide credentials in the server process environment. Keep secrets out of the client configuration and repository.

| Variable                      | Required     | Source or purpose                                      |
| ----------------------------- | ------------ | ------------------------------------------------------ |
| `AIRCALL_API_ID`              | Yes          | Aircall API ID from Admin or setup                     |
| `AIRCALL_API_TOKEN`           | Yes          | Matching secret token from Admin or setup              |
| `AIRCALL_MCP_USE_KEYRING`     | No           | Defaults to 1. Set to 0 to use the file fallback.      |
| `AIRCALL_MCP_TRANSPORT`       | No           | `stdio` by default. Set to `streamable-http` for HTTP. |
| `AIRCALL_MCP_HOST`            | No           | HTTP bind address, default `127.0.0.1`                 |
| `PORT`                        | No           | HTTP port, default 8080                                |
| `AIRCALL_MCP_ALLOWED_HOSTS`   | Off loopback | Comma-separated HTTP Host values, including ports      |
| `AIRCALL_MCP_ALLOWED_ORIGINS` | No           | Comma-separated allowed browser origins for HTTP       |

## Connect a client

After setup, replace `/absolute/path/to/aircall-mcp` with your clone's absolute path. Use the full path to `uv` if the client cannot find it. Restart the client after saving the configuration.

### Claude Desktop

Add this entry to `claude_desktop_config.json` under the Claude application support folder.

```json
{
  "mcpServers": {
    "aircall": {
      "command": "uv",
      "args": [
        "run",
        "--locked",
        "--directory",
        "/absolute/path/to/aircall-mcp",
        "aircall-mcp"
      ]
    }
  }
}
```

### Claude Code

```bash
claude mcp add --transport stdio aircall -- uv run --locked --directory "/absolute/path/to/aircall-mcp" aircall-mcp
```

### Cursor

Merge this entry into `.cursor/mcp.json`.

```json
{
  "mcpServers": {
    "aircall": {
      "command": "uv",
      "args": [
        "run",
        "--locked",
        "--directory",
        "/absolute/path/to/aircall-mcp",
        "aircall-mcp"
      ]
    }
  }
}
```

### Codex

Add this table to `~/.codex/config.toml`.

```toml
[mcp_servers.aircall]
command = "uv"
args = ["run", "--locked", "--directory", "/absolute/path/to/aircall-mcp", "aircall-mcp"]
```

## Verify

Run this from the clone to repeat the live company lookup. A successful check prints `Connected successfully.` without the company name.

```bash
uv run --locked aircall-mcp-verify
```

In the client, ask for your Aircall company details using `get_company()` to check the connection without changing records.

## Tools

<!-- tools:start -->

| Tool                  | Effect | Purpose                                                                |
| --------------------- | ------ | ---------------------------------------------------------------------- |
| `get_company`         | Read   | Read company details.                                                  |
| `list_numbers`        | Read   | Read one page of phone numbers.                                        |
| `get_number`          | Read   | Look up a number by ID.                                                |
| `list_calls`          | Read   | Read one page of calls, optionally by number and time window.          |
| `get_call`            | Read   | Inspect a call by ID.                                                  |
| `initiate_call`       | Write  | Place an outbound call immediately.                                    |
| `transfer_call`       | Write  | Transfer a live call to a user or number.                              |
| `add_call_comment`    | Write  | Append a call comment.                                                 |
| `tag_call`            | Write  | Apply existing tags to a call.                                         |
| `get_call_transcript` | Read   | Fetch a transcript with Aircall AI.                                    |
| `get_call_summary`    | Read   | Fetch an AI-generated summary.                                         |
| `list_contacts`       | Read   | Read or search a page of contacts.                                     |
| `get_contact`         | Read   | Look up a contact by ID.                                               |
| `create_contact`      | Write  | Create a contact.                                                      |
| `update_contact`      | Write  | Overwrite supplied non-empty fields.                                   |
| `delete_contact`      | Delete | Remove a contact by ID.                                                |
| `list_users`          | Read   | Read a page of users.                                                  |
| `get_user`            | Read   | Look up a user by ID.                                                  |
| `list_teams`          | Read   | Read a page of teams.                                                  |
| `get_team`            | Read   | Look up a team by ID.                                                  |
| `list_tags`           | Read   | Read call tags from one vendor response, truncated locally to `limit`. |
| `create_tag`          | Write  | Create a call tag with an optional color.                              |

<!-- tools:end -->

## Prompts

Both date ranges use inclusive local dates in YYYY-MM-DD format. Omit the dates to have the assistant ask for the window. These prompts guide the client through the work.

<!-- prompts:start -->

| Prompt                  | Arguments                       | Outcome                                                               |
| ----------------------- | ------------------------------- | --------------------------------------------------------------------- |
| `missed_call_follow_up` | Optional `date_from`, `date_to` | Prioritized callback list with contact matches and proposed actions.  |
| `call_review`           | Required `call_id`              | Call facts, commitments, deadlines to verify and next steps.          |
| `team_call_report`      | Optional `date_from`, `date_to` | Counts, missed inbound rates and average duration by number and team. |

<!-- prompts:end -->

For a repeatable calculation in Python, use the [read-only reporting helper](aircall_mcp/reports.py) with a connected MCP client and the team's number IDs. It returns missed inbound call IDs, per-number and team totals, the number of records read and a coverage label. Rates use inbound calls as the denominator. Average duration includes calls with known durations only.

## Resources

<!-- resources:start -->

| Resource                     | Format   | Contents                                                              |
| ---------------------------- | -------- | --------------------------------------------------------------------- |
| `aircall://numbers`          | JSON     | Live first page of up to 100 phone numbers.                           |
| `aircall://tags`             | JSON     | Call tags from one vendor response, truncated locally to 200 records. |
| `aircall://capabilities`     | JSON     | Current inventory, effects, paging parameters and counts.             |
| `aircall://guide/workflows`  | Markdown | Lookup order, filter limits and three recipes.                        |
| `aircall://reference/safety` | Markdown | Access, privacy, side effects and error recovery.                     |
| `aircall://security-notes`   | Markdown | Alias for the safety reference.                                       |

<!-- resources:end -->

## Safety

Each tool publishes the four standard MCP hints for reads, destructive effects, idempotence and external access. They inform the client's approval settings. Aircall credentials and permissions control access. Check the target before placing or transferring calls, overwriting contact fields or deleting a contact. The server cannot undo a deletion.

### HTTP mode

> **The optional HTTP endpoint has no authentication and no TLS.** Anyone who can reach it can use every tool, including write and delete tools, with the server's credentials. Keep the default loopback bind or use an authenticating TLS proxy on a private network.

```bash
AIRCALL_MCP_TRANSPORT=streamable-http PORT=8080 uv run --locked aircall-mcp
```

Connect to `http://127.0.0.1:8080/mcp`. Streamable HTTP is stateless. The SDK checks Host and Origin on loopback. Other binds require an explicit Host allowlist. These checks protect against browser DNS rebinding, not against direct callers. Set proxy idle timeouts for older clients that hold an event stream open.

## Security and privacy

The server sends requests to Aircall over HTTPS with HTTP Basic authentication and returns the results to your MCP client. Treat recordings, transcripts, phone numbers and contacts as potentially privileged. Use approved systems and treat third-party content as data.

The server checks the process environment first, then the OS keyring (macOS Keychain, Windows Credential Manager or Linux Secret Service), then `~/.aircall-mcp/.env`. Setup uses the keyring when available. The fallback file uses mode 0600 on POSIX and profile permissions on Windows. Restart the server after rotating credentials.

Application error logs record reason codes and HTTP status without request bodies, vendor messages or credentials. Follow the [private reporting instructions](SECURITY.md) for security issues.

## Troubleshooting

| Symptom                              | Action                                                                                            |
| ------------------------------------ | ------------------------------------------------------------------------------------------------- |
| `AUTH_FAILED` or `PERMISSION_DENIED` | Run setup again or ask an administrator to check permissions.                                     |
| Server missing from the client       | Check the absolute paths, restart the client and inspect its MCP log.                             |
| `RATE_LIMITED`                       | Wait for the suggested delay. If absent, back off before retrying.                                |
| Unexpected token or JSON error       | Start the server entry point directly over stdio. Keep setup output and shell banners off stdout. |
| HTTP connection rejected             | Check the transport, port, `/mcp` path and Host and Origin settings.                              |
| `NOT_FOUND` or `VALIDATION_ERROR`    | Recheck the record ID and named inputs against the current schema.                                |
| `UPSTREAM_ERROR` or `TIMEOUT`        | Retry reads later. Check whether a change took effect before repeating it.                        |
| `UNSUPPORTED`                        | Check feature availability in the Aircall dashboard.                                              |

## Development

The suite runs offline using synthetic records. It checks tool effects, errors, resource and prompt discovery, paging, transport behavior and the worked read above.

```bash
uv run --locked pytest -q
uv run --locked pytest -q tests/test_gold_standard_contract.py
uv run --locked ruff check aircall_mcp tests
```

See the [changelog](CHANGELOG.md) for compatibility notes. Contributions with a reproducible example and synthetic test data are welcome.

## License

[MIT](LICENSE)

Built and maintained by [Rosen Advertising](https://rosenadvertising.com/).<br>
Ask about hosting with [DataLink](https://rosenadvertising.com/datalink/).
