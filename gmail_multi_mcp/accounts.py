"""Account registry and OAuth token storage for several Gmail accounts.

Layout (default ~/.gmail-multi-mcp, override with GMAIL_MCP_HOME):
    credentials.json        OAuth "Desktop app" client from Google Cloud Console
    accounts.json           {"accounts": [{"email": ..., "alias": ...}, ...]}
    tokens/<email>.json     refresh token per account (chmod 600)
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

HOME = Path(os.environ.get("GMAIL_MCP_HOME", Path.home() / ".gmail-multi-mcp")).expanduser()
CLIENT_SECRET = HOME / "credentials.json"
REGISTRY = HOME / "accounts.json"
TOKENS = HOME / "tokens"

READONLY = os.environ.get("GMAIL_MCP_READONLY", "").lower() in ("1", "true", "yes")
SCOPES = (
    ["https://www.googleapis.com/auth/gmail.readonly"]
    if READONLY
    else ["https://www.googleapis.com/auth/gmail.modify"]
)

_locks: dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


@dataclass
class Account:
    email: str
    alias: str | None = None

    @property
    def label(self) -> str:
        return f"{self.alias} <{self.email}>" if self.alias else self.email

    @property
    def token_path(self) -> Path:
        return TOKENS / f"{self.email.lower()}.json"


def _ensure_dirs() -> None:
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    TOKENS.mkdir(parents=True, exist_ok=True, mode=0o700)


def load_accounts() -> list[Account]:
    if not REGISTRY.exists():
        return []
    data = json.loads(REGISTRY.read_text())
    return [Account(a["email"], a.get("alias")) for a in data.get("accounts", [])]


def save_accounts(accounts: list[Account]) -> None:
    _ensure_dirs()
    REGISTRY.write_text(
        json.dumps({"accounts": [{"email": a.email, "alias": a.alias} for a in accounts]}, indent=2)
    )


def resolve(account: str) -> list[Account]:
    """Turn 'all', an email or an alias into a list of accounts."""
    accounts = load_accounts()
    if not accounts:
        if not CLIENT_SECRET.exists():
            raise ValueError(SETUP_HINT)
        raise ValueError(
            "No Gmail accounts are connected yet. Use the connect_account tool "
            "(it opens a Google sign-in in the browser), or run: gmail-multi-mcp add --alias <name>"
        )
    key = (account or "all").strip().lower()
    if key in ("all", "*", ""):
        return accounts
    wanted = [k.strip() for k in key.split(",") if k.strip()]
    found: list[Account] = []
    for w in wanted:
        match = next(
            (a for a in accounts if a.email.lower() == w or (a.alias and a.alias.lower() == w)),
            None,
        )
        if match is None:
            known = ", ".join(a.label for a in accounts)
            raise ValueError(f"Unknown account '{w}'. Known accounts: {known}")
        found.append(match)
    return found


def resolve_one(account: str) -> Account:
    accts = resolve(account)
    if len(accts) != 1:
        raise ValueError("This action needs exactly one account (an email or alias), not 'all'.")
    return accts[0]


def _lock_for(email: str) -> threading.Lock:
    with _locks_guard:
        return _locks.setdefault(email, threading.Lock())


class ReconnectNeeded(ValueError):
    """The stored login no longer works; the user has to sign in again."""


def _reconnect_msg(acct: Account, why: str) -> str:
    alias = f" --alias {acct.alias}" if acct.alias else ""
    return (
        f"The Gmail login for {acct.email} {why}. Reconnect it with the connect_account tool "
        f"(account '{acct.alias or acct.email}'), or in a terminal: gmail-multi-mcp add{alias} "
        f"--email {acct.email}. If the Google app is in Testing mode, logins expire after 7 days."
    )


def credentials_for(acct: Account) -> Credentials:
    from google.auth.exceptions import RefreshError

    with _lock_for(acct.email):
        if not acct.token_path.exists():
            raise ReconnectNeeded(_reconnect_msg(acct, "is missing"))
        creds = Credentials.from_authorized_user_file(str(acct.token_path))
        if not creds.valid:
            if not creds.refresh_token:
                raise ReconnectNeeded(_reconnect_msg(acct, "is no longer valid"))
            try:
                creds.refresh(Request())
            except RefreshError as e:
                raise ReconnectNeeded(_reconnect_msg(acct, f"has expired or was revoked ({e})")) from e
            write_token(acct, creds)
        return creds


SETUP_HINT = (
    f"Gmail isn't set up yet: no Google OAuth client at {CLIENT_SECRET}. Each user needs their own "
    "(free, about 5 minutes). Claude: call the setup_guide tool and follow it to do the setup in a "
    "browser for the user. Without a browser, the user runs `gmail-multi-mcp setup` in a terminal. "
    "Details: https://github.com/termvato/gmail-multi-mcp#setup"
)


def save_client(client_id: str, client_secret: str, project_id: str | None = None) -> None:
    """Write a Desktop-app OAuth client from its id and secret (the browser setup path)."""
    client_id, client_secret = client_id.strip(), client_secret.strip()
    if not client_id.endswith(".apps.googleusercontent.com"):
        raise ValueError("client_id should end with .apps.googleusercontent.com")
    if not client_secret or " " in client_secret:
        raise ValueError("client_secret looks wrong (it usually starts with GOCSPX-)")
    installed = {
        "client_id": client_id,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_secret": client_secret,
        "redirect_uris": ["http://localhost"],
    }
    if project_id:
        installed["project_id"] = project_id.strip()
    _ensure_dirs()
    CLIENT_SECRET.write_text(json.dumps({"installed": installed}, indent=2))
    os.chmod(CLIENT_SECRET, 0o600)


def install_client_secret(src: Path) -> None:
    """Validate a downloaded OAuth client JSON and copy it into place (chmod 600)."""
    data = json.loads(Path(src).expanduser().read_text())
    if "installed" not in data:
        kind = next(iter(data), "unknown")
        raise ValueError(
            f"That file is a '{kind}' client. Create the OAuth client with type 'Desktop app'."
        )
    for key in ("client_id", "client_secret"):
        if not data["installed"].get(key):
            raise ValueError(f"The client file has no {key}.")
    _ensure_dirs()
    CLIENT_SECRET.write_text(json.dumps(data, indent=2))
    os.chmod(CLIENT_SECRET, 0o600)


def add_account(alias: str | None = None, email_hint: str | None = None, quiet: bool = False,
                timeout_seconds: int | None = None) -> Account:
    """Run the browser sign-in, store the token and register the account."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CLIENT_SECRET.exists():
        raise ValueError(SETUP_HINT)
    accounts = load_accounts()
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    extra = {"login_hint": email_hint} if email_hint else {}
    creds = flow.run_local_server(
        port=0,
        prompt="consent select_account",
        open_browser=True,
        # Never print to stdout when running inside the MCP server: it would corrupt the protocol.
        authorization_prompt_message=None if quiet else "If no browser opened, visit:\n{url}",
        success_message="Gmail connected. You can close this tab and go back to Claude.",
        timeout_seconds=timeout_seconds,
        **extra,
    )
    email = (
        build("gmail", "v1", credentials=creds, cache_discovery=False)
        .users().getProfile(userId="me").execute()["emailAddress"]
    )
    others = [a for a in accounts if a.email.lower() != email.lower()]
    previous = next((a for a in accounts if a.email.lower() == email.lower()), None)
    alias = alias or (previous.alias if previous else None)
    if alias and any(a.alias and a.alias.lower() == alias.lower() for a in others):
        raise ValueError(f"Alias '{alias}' is already used by another account.")
    acct = Account(email, alias)
    write_token(acct, creds)
    save_accounts(others + [acct])
    return acct


def write_token(acct: Account, creds: Credentials) -> None:
    _ensure_dirs()
    path = acct.token_path
    path.write_text(creds.to_json())
    os.chmod(path, 0o600)


def service_for(acct: Account):
    """A fresh Gmail client per call: httplib2 is not thread-safe, so we never share one."""
    return build("gmail", "v1", credentials=credentials_for(acct), cache_discovery=False)
