import asyncio


def test_tools_and_prompt_registered():
    from gmail_multi_mcp.server import mcp

    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert {"setup_guide", "save_oauth_client", "connect_account", "list_accounts",
            "search_emails", "read_email", "send_email"} <= names
    assert "setup" in {p.name for p in asyncio.run(mcp.list_prompts())}


def test_playbook_covers_every_console_step():
    from gmail_multi_mcp.setup_guide import BROWSER_PLAYBOOK

    for needle in ("projectcreate", "gmail.googleapis.com", "auth/overview/create",
                   "auth/audience", "auth/clients/create", "save_oauth_client", "connect_account",
                   "Never type a password"):
        assert needle in BROWSER_PLAYBOOK
