"""gmail-multi-mcp [serve|setup|add|list|status|remove|rename]"""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser
from pathlib import Path

from . import __version__
from .accounts import (
    CLIENT_SECRET,
    HOME,
    READONLY,
    ReconnectNeeded,
    add_account,
    credentials_for,
    install_client_secret,
    load_accounts,
    resolve_one,
    save_accounts,
)

CONSOLE = "https://console.cloud.google.com"
STEPS = [
    (
        "Create a Google Cloud project",
        f"{CONSOLE}/projectcreate",
        "Name it anything (e.g. gmail-multi-mcp) and click Create. Wait for it to finish,\n"
        "   and make sure it's the selected project (top-left dropdown) for the next steps.",
    ),
    (
        "Enable the Gmail API",
        f"{CONSOLE}/apis/library/gmail.googleapis.com",
        "Click Enable.",
    ),
    (
        "Set up the consent screen",
        f"{CONSOLE}/auth/overview/create",
        "App name: anything. Support email: yours. Audience: External.\n"
        "   Contact email: yours. Agree to the policy and click Create.",
    ),
    (
        "Add yourself as a test user",
        f"{CONSOLE}/auth/audience",
        "Under Test users click Add users and add EVERY Gmail address you plan to connect.\n"
        "   (Skipping this causes 'Access blocked: ... has not completed the Google verification process'.)",
    ),
    (
        "Create the OAuth client",
        f"{CONSOLE}/auth/clients/create",
        "Application type: Desktop app. Click Create, then Download JSON.",
    ),
]


def _ask(prompt: str, default: str = "") -> str:
    try:
        ans = input(prompt).strip()
    except EOFError:
        ans = ""
    return ans or default


def _newest_download(since: float) -> Path | None:
    dl = Path.home() / "Downloads"
    files = [p for p in dl.glob("client_secret_*.json") if p.stat().st_mtime >= since]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def cmd_setup(args) -> None:
    print(f"gmail-multi-mcp {__version__} setup\n")
    if CLIENT_SECRET.exists() and not args.force:
        print(f"OAuth client already installed at {CLIENT_SECRET}  (use --force to replace it)")
    elif args.client_json:
        install_client_secret(Path(args.client_json))
        print(f"Installed OAuth client at {CLIENT_SECRET}")
    else:
        print(
            "Gmail only lets apps in through an OAuth client that you own. Making one is free and\n"
            "takes about 5 minutes. Each step opens in your browser; press Enter when it's done.\n"
        )
        started = time.time()
        for i, (title, url, how) in enumerate(STEPS, 1):
            print(f"{i}. {title}\n   {url}\n   {how}")
            if not args.no_browser:
                webbrowser.open(url)
            _ask("   Press Enter when done... ")
            print()
        found = _newest_download(started)
        hint = f" [{found}]" if found else ""
        path = _ask(f"Path to the downloaded client JSON{hint}: ", str(found) if found else "")
        if not path:
            sys.exit("No file given. Re-run `gmail-multi-mcp setup --client-json <file>` when you have it.")
        install_client_secret(Path(path))
        print(f"Installed OAuth client at {CLIENT_SECRET}\n")

    if args.skip_accounts:
        return
    while _ask("Connect a Gmail account now? [Y/n] ", "y").lower().startswith("y"):
        alias = _ask("Short name for it (e.g. work, personal; Enter to skip): ") or None
        acct = add_account(alias)
        print(f"Connected {acct.label}\n")
    _print_next_steps()


def _print_next_steps() -> None:
    print(
        "\nNext: register the server with Claude (pick one)\n"
        "  Claude Code:     claude mcp add gmail-multi -s user -- uvx --from git+https://github.com/termvato/gmail-multi-mcp gmail-multi-mcp\n"
        "  Claude Code plugin:  /plugin marketplace add termvato/gmail-multi-mcp\n"
        "                       /plugin install gmail-multi@gmail-multi-mcp\n"
        "  Claude Desktop:  see https://github.com/termvato/gmail-multi-mcp#claude-desktop\n"
        "\nRun `gmail-multi-mcp status` any time to check everything."
    )


def cmd_add(args) -> None:
    if not CLIENT_SECRET.exists():
        sys.exit("No OAuth client yet. Run `gmail-multi-mcp setup` first.")
    print("Opening your browser. Pick the Google account you want to add.")
    acct = add_account(args.alias, args.email)
    print(f"Connected {acct.label}")


def cmd_list(_args) -> None:
    accounts = load_accounts()
    if not accounts:
        print(f"No accounts yet (config dir: {HOME}). Run: gmail-multi-mcp add --alias work")
    for a in accounts:
        status = "ok" if a.token_path.exists() else "MISSING TOKEN"
        print(f"{a.alias or '-':<12} {a.email:<40} {status}")


def cmd_status(_args) -> int:
    ok = True
    print(f"gmail-multi-mcp {__version__}")
    print(f"config dir:   {HOME}")
    print(f"mode:         {'read-only' if READONLY else 'read + write'}")
    if CLIENT_SECRET.exists():
        print("OAuth client: ok")
    else:
        ok = False
        print("OAuth client: MISSING  -> run `gmail-multi-mcp setup`")
    accounts = load_accounts()
    if not accounts:
        ok = False
        print("accounts:     none     -> run `gmail-multi-mcp add --alias <name>`")
    for a in accounts:
        try:
            credentials_for(a)
            state = "ok"
        except ReconnectNeeded:
            ok = False
            state = f"EXPIRED  -> gmail-multi-mcp add --email {a.email}"
        except Exception as e:  # noqa: BLE001
            ok = False
            state = f"ERROR {e}"
        print(f"account:      {a.alias or '-':<10} {a.email:<36} {state}")
    return 0 if ok else 1


def cmd_remove(args) -> None:
    acct = resolve_one(args.account)
    acct.token_path.unlink(missing_ok=True)
    save_accounts([a for a in load_accounts() if a.email != acct.email])
    print(f"Removed {acct.label}. To fully revoke access, visit https://myaccount.google.com/permissions")


def cmd_rename(args) -> None:
    acct = resolve_one(args.account)
    accounts = load_accounts()
    for a in accounts:
        if a.email == acct.email:
            a.alias = args.alias
    save_accounts(accounts)
    print(f"{acct.email} is now '{args.alias}'")


def main() -> None:
    p = argparse.ArgumentParser(
        prog="gmail-multi-mcp",
        description="MCP server giving Claude access to several Gmail inboxes. "
        "Start with `gmail-multi-mcp setup`.",
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("serve", help="run the MCP server over stdio (default)")
    s = sub.add_parser("setup", help="guided first-time setup (Google OAuth client + accounts)")
    s.add_argument("--client-json", help="install this downloaded OAuth client JSON and skip the walkthrough")
    s.add_argument("--force", action="store_true", help="replace an existing OAuth client")
    s.add_argument("--no-browser", action="store_true", help="print links instead of opening them")
    s.add_argument("--skip-accounts", action="store_true", help="don't offer to connect accounts")
    a = sub.add_parser("add", help="connect a Gmail account via browser sign-in")
    a.add_argument("--alias", help="short name, e.g. work or personal")
    a.add_argument("--email", help="pre-select this account in the Google chooser")
    sub.add_parser("list", help="show connected accounts")
    sub.add_parser("status", help="check the OAuth client and every account's login")
    r = sub.add_parser("remove", help="disconnect an account")
    r.add_argument("account")
    n = sub.add_parser("rename", help="set an account's alias")
    n.add_argument("account")
    n.add_argument("alias")
    args = p.parse_args()

    if args.cmd in (None, "serve"):
        from .server import run

        run()
        return
    handlers = {
        "setup": cmd_setup, "add": cmd_add, "list": cmd_list, "status": cmd_status,
        "remove": cmd_remove, "rename": cmd_rename,
    }
    try:
        sys.exit(handlers[args.cmd](args) or 0)
    except (ValueError, KeyboardInterrupt) as e:
        sys.exit(f"\n{e}" if str(e) else "\nCancelled.")


if __name__ == "__main__":
    main()
