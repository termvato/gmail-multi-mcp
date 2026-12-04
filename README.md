# gmail-multi-mcp

An MCP server that lets Claude read, search and (optionally) act on **several Gmail accounts at once**.
Every tool takes an `account` argument: an email, an alias like `work`, a comma list (`work,personal`), or `all`.

## Tools

| Tool | What it does |
|---|---|
| `list_accounts` | Connected accounts, aliases, unread counts |
| `search_emails` | Gmail query syntax across one or all accounts, merged newest-first |
| `unified_inbox` | Latest inbox (optionally unread only) across accounts |
| `read_email` / `read_thread` | Full message or conversation, text body + attachment list |
| `list_labels` | Labels per account |
| `download_attachment` | Saves to `~/Downloads/gmail-multi-mcp/` |
| `send_email` / `create_draft` | Send or draft from a chosen account; supports in-thread replies |
| `modify_labels` | Archive (remove `INBOX`), mark read (remove `UNREAD`), star, custom labels |
| `trash_email` | Move to Trash (recoverable) |

Set `GMAIL_MCP_READONLY=1` to hide the four write tools and request only the `gmail.readonly` scope when adding accounts.

## 1. Create a Google OAuth client (one time)

1. Go to <https://console.cloud.google.com/>, create a project (or pick one).
2. **APIs & Services → Library** → enable **Gmail API**.
3. **APIs & Services → OAuth consent screen** → External, fill in the app name and your email.
   Under **Test users** add every Gmail address you plan to connect.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID** → type **Desktop app**.
5. Download the JSON and save it as `~/.gmail-multi-mcp/credentials.json`.

> While the app is in "Testing" mode, Google expires refresh tokens after 7 days, so you'd need to
> re-run `add` weekly. Publishing the app (consent screen → "Publish app") avoids that; for personal
> use you can click through the "unverified app" warning.

## 2. Connect accounts

From a clone of this repo:

```bash
uv run gmail-multi-mcp add --alias personal
uv run gmail-multi-mcp add --alias work
uv run gmail-multi-mcp list
```

Each `add` opens a browser; pick the account to connect. Other commands: `remove <account>`, `rename <account> <alias>`.

Tokens are stored in `~/.gmail-multi-mcp/tokens/` with `600` permissions. Override the folder with `GMAIL_MCP_HOME`.

## 3. Install in Claude

**Claude Code plugin (easiest):** in Claude Code run

```
/plugin install gmail-multi --marketplace termvato/gmail-multi-mcp
```

(On older Claude Code: `/plugin marketplace add termvato/gmail-multi-mcp`, then `/plugin install gmail-multi@gmail-multi-mcp`.)
The plugin starts the MCP server with `uv` and adds a skill that teaches Claude the multi-account habits.
Connect accounts with step 2, using the plugin folder Claude Code shows, or clone the repo once just for `add`.

**Any MCP client, no clone needed:**

```bash
uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp add --alias personal
claude mcp add gmail-multi -s user -- uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp
```

Read-only variant: add `-e GMAIL_MCP_READONLY=1` before `--`.

**Claude Desktop (chat)**: `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "gmail-multi": {
      "command": "/Users/YOU/.local/bin/uvx",
      "args": ["--from", "git+https://github.com/termvato/gmail-multi-mcp", "gmail-multi-mcp"]
    }
  }
}
```

Then ask things like *"What's unread across all my inboxes?"* or *"Find the flight confirmation in my personal account and draft a reply from work."*

## Security notes

- Email bodies are untrusted input. The server tells Claude not to follow instructions inside emails and
  to confirm before sending or trashing, but read-only mode is the safest setup if you mainly want triage.
- Revoke access any time at <https://myaccount.google.com/permissions>.
