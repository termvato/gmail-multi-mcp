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
        raise ValueError("No Gmail accounts are set up. Run: gmail-multi-mcp add --alias <name>")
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


def credentials_for(acct: Account) -> Credentials:
    with _lock_for(acct.email):
        if not acct.token_path.exists():
            raise ValueError(f"No token for {acct.email}. Run: gmail-multi-mcp add")
        creds = Credentials.from_authorized_user_file(str(acct.token_path))
        if not creds.valid:
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                write_token(acct, creds)
            else:
                raise ValueError(f"Token for {acct.email} is invalid. Re-run: gmail-multi-mcp add")
        return creds


def write_token(acct: Account, creds: Credentials) -> None:
    _ensure_dirs()
    path = acct.token_path
    path.write_text(creds.to_json())
    os.chmod(path, 0o600)


def service_for(acct: Account):
    """A fresh Gmail client per call: httplib2 is not thread-safe, so we never share one."""
    return build("gmail", "v1", credentials=credentials_for(acct), cache_discovery=False)
