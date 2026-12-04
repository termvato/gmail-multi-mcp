import asyncio


def test_tools_registered():
    from gmail_multi_mcp.server import mcp

    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert {"list_accounts", "connect_account", "search_emails", "read_email", "send_email"} <= names
