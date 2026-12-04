import json

import pytest

from gmail_multi_mcp import accounts


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Point the account store at an empty temp folder."""
    monkeypatch.setattr(accounts, "HOME", tmp_path)
    monkeypatch.setattr(accounts, "CLIENT_SECRET", tmp_path / "credentials.json")
    monkeypatch.setattr(accounts, "REGISTRY", tmp_path / "accounts.json")
    monkeypatch.setattr(accounts, "TOKENS", tmp_path / "tokens")
    return tmp_path


def write_client(path, kind="installed"):
    path.write_text(json.dumps({kind: {"client_id": "id", "client_secret": "secret"}}))
