# gmail-multi-mcp

[![CI](https://github.com/termvato/gmail-multi-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/termvato/gmail-multi-mcp/actions/workflows/ci.yml)

Connect Claude to several Gmail accounts at once. Then ask things like:

- *"What's unread across all my inboxes from the last two days?"*
- *"Find the flight confirmation in my personal account and draft a reply from work."*
- *"Archive every newsletter in my side-project inbox older than a week."*

It's an [MCP](https://modelcontextprotocol.io) server that runs on your own computer. Your mail goes
straight from Google to your machine and Claude, with no third-party server in between.

## Setup

You need [uv](https://docs.astral.sh/uv/) (`brew install uv`, or
`curl -LsSf https://astral.sh/uv/install.sh | sh`).

### 1. Add it to Claude

**Claude Code plugin** (recommended: adds the `/gmail-multi:setup` command and a skill):

```
/plugin marketplace add termvato/gmail-multi-mcp
/plugin install gmail-multi@gmail-multi-mcp
```

**Claude Code, without the plugin:**

```bash
claude mcp add gmail-multi -s user -- uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp
```

<a id="claude-desktop"></a>**Claude Desktop.** Open Settings → Developer → Edit Config and add the
following (`which uvx` gives the full path):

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

Restart Claude after adding it.

### 2. Let Claude do the Google setup (recommended)

Google only lets an app read Gmail through an OAuth client that someone owns, and for this tool that's
you. Making one is free, and Claude can do all of it if it has a browser tool (Claude in Chrome,
the Claude desktop app's browser, or computer use). Run `/gmail-multi:setup` with the plugin, or just say:

> Set up my Gmail

Claude asks which addresses to connect, then works through Google Cloud Console for you: it creates
a project, enables the Gmail API, sets up the consent screen, adds your addresses and creates the OAuth
client. You only do three things:

1. Sign in to Google when the console asks.
2. Tick the "I agree to the Google API Services User Data Policy" box.
3. For each account, pick it on the Google sign-in page, click **Continue** on the "Google hasn't
   verified this app" notice (it's your own app), and allow access.

### 2b. Manual setup (no browser tool)

```bash
uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp setup
```

The wizard opens each of the five Google Cloud pages in turn, says what to click, picks up the
downloaded JSON from your Downloads folder, and connects your accounts. Already have a client JSON?
Install it directly with `gmail-multi-mcp setup --client-json <file>`.

Either way, check it worked by asking Claude to *"list my Gmail accounts"*.

## Adding accounts later

First add the address as a test user in
[Google Auth Platform → Audience](https://console.cloud.google.com/auth/audience). Then either ask
Claude *"connect another Gmail account"*, which calls `connect_account` and opens the sign-in, or run:

```bash
uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp add --alias work
```

Other commands: `status` (checks everything), `list`, `rename <account> <alias>`, `remove <account>`.

## Tools

Every tool takes `account`: an address, an alias like `work`, a comma list (`work,personal`), or
`all` (read tools only). Searches across accounts run in parallel and come back merged newest-first.

| Tool | What it does |
|---|---|
| `list_accounts` | Connected accounts, aliases, unread counts |
| `setup_guide` / `save_oauth_client` | First-time setup: the browser steps Claude follows, and saving the client it creates |
| `connect_account` | Opens a Google sign-in to add or reconnect an account |
| `search_emails` | [Gmail search syntax](https://support.google.com/mail/answer/7190) across accounts |
| `unified_inbox` | Latest inbox mail across accounts, optionally unread only |
| `read_email` / `read_thread` | Full message or conversation, plain text body and attachment list |
| `list_labels` | Labels per account |
| `download_attachment` | Saves to `~/Downloads/gmail-multi-mcp/` |
| `send_email` / `create_draft` | Send or draft from a chosen account, including in-thread replies |
| `modify_labels` | Archive (remove `INBOX`), mark read (remove `UNREAD`), star, custom labels |
| `trash_email` | Move to Trash (recoverable for 30 days) |

### Read-only mode

Set `GMAIL_MCP_READONLY=1` to hide the four write tools. Accounts you connect while it's set only
grant Google's `gmail.readonly` permission. With Claude Code:

```bash
claude mcp add gmail-multi -s user -e GMAIL_MCP_READONLY=1 -- uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp
```

### Settings

| Variable | Default | Purpose |
|---|---|---|
| `GMAIL_MCP_HOME` | `~/.gmail-multi-mcp` | OAuth client, account list and login tokens |
| `GMAIL_MCP_READONLY` | off | Read-only mode, see above |
| `GMAIL_MCP_DOWNLOADS` | `~/Downloads/gmail-multi-mcp` | Where attachments are saved |

## Troubleshooting

**"Access blocked: … has not completed the Google verification process"**
The address you signed in with isn't a test user. Add it under
[Audience → Test users](https://console.cloud.google.com/auth/audience) and try again.

**A login stops working after a week**
While your Google app is in Testing mode, Google expires logins after 7 days. Ask Claude to reconnect
the account, or run `gmail-multi-mcp add --email you@gmail.com`. To stop the expiry, click
**Publish app** on the Audience page. For your own use you can keep clicking past the "unverified"
warning. Unverified apps are capped at 100 users, which is plenty for one person.

**Something else**
Run `gmail-multi-mcp status`. It checks the OAuth client and tests every account's login.

## Security and privacy

- Your OAuth client and login tokens stay in `~/.gmail-multi-mcp/`, readable only by your user.
  Nothing is sent anywhere except Google's API.
- An email can contain text written to steer an AI. The server tells Claude to treat email content
  as data and to confirm before sending, trashing or relabelling, and the plugin's skill repeats
  this. Use read-only mode if you mainly want search and triage.
- Revoke access at any time at <https://myaccount.google.com/permissions>.

## Uninstall

```bash
claude mcp remove gmail-multi -s user
rm -rf ~/.gmail-multi-mcp
```

Then remove the app at <https://myaccount.google.com/permissions> for each account.

## Development

```bash
git clone https://github.com/termvato/gmail-multi-mcp && cd gmail-multi-mcp
uv sync
uv run pytest
uv run gmail-multi-mcp status
```

## License

MIT
