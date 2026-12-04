"""gmail-multi-mcp [serve|add|list|remove|rename]"""

from __future__ import annotations

import argparse
import sys

from .accounts import CLIENT_SECRET, HOME, SCOPES, Account, load_accounts, resolve_one, save_accounts, write_token


def cmd_add(args) -> None:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    if not CLIENT_SECRET.exists():
        sys.exit(
            f"Missing {CLIENT_SECRET}\n"
            "Create an OAuth client (type: Desktop app) in Google Cloud Console, "
            "download its JSON and save it at that path. See README.md."
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    print("Opening your browser. Pick the Google account you want to add.")
    extra = {"login_hint": args.email} if args.email else {}
    creds = flow.run_local_server(port=0, prompt="consent select_account", open_browser=True, **extra)
    email = (
        build("gmail", "v1", credentials=creds, cache_discovery=False)
        .users().getProfile(userId="me").execute()["emailAddress"]
    )
    accounts = [a for a in load_accounts() if a.email.lower() != email.lower()]
    if args.alias and any(a.alias and a.alias.lower() == args.alias.lower() for a in accounts):
        sys.exit(f"Alias '{args.alias}' is already used by another account.")
    acct = Account(email, args.alias)
    write_token(acct, creds)
    accounts.append(acct)
    save_accounts(accounts)
    print(f"Added {acct.label}. Scopes: {', '.join(SCOPES)}")


def cmd_list(_args) -> None:
    accounts = load_accounts()
    if not accounts:
        print(f"No accounts yet (config dir: {HOME}). Run: gmail-multi-mcp add --alias work")
    for a in accounts:
        status = "ok" if a.token_path.exists() else "MISSING TOKEN"
        print(f"{a.alias or '-':<12} {a.email:<40} {status}")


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
    p = argparse.ArgumentParser(prog="gmail-multi-mcp")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("serve", help="run the MCP server over stdio (default)")
    a = sub.add_parser("add", help="connect a Gmail account via browser OAuth")
    a.add_argument("--alias", help="short name, e.g. work or personal")
    a.add_argument("--email", help="pre-select this account in the Google chooser")
    sub.add_parser("list", help="show connected accounts")
    r = sub.add_parser("remove", help="disconnect an account")
    r.add_argument("account")
    n = sub.add_parser("rename", help="set an account's alias")
    n.add_argument("account")
    n.add_argument("alias")
    args = p.parse_args()

    if args.cmd in (None, "serve"):
        from .server import run
        run()
    else:
        {"add": cmd_add, "list": cmd_list, "remove": cmd_remove, "rename": cmd_rename}[args.cmd](args)


if __name__ == "__main__":
    main()
