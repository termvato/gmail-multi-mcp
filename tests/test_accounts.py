import stat

import pytest

from gmail_multi_mcp import accounts
from gmail_multi_mcp.accounts import Account

from .conftest import write_client


def test_resolve_without_client_points_to_setup(home):
    with pytest.raises(ValueError, match="gmail-multi-mcp setup"):
        accounts.resolve("all")


def test_resolve_without_accounts_points_to_connect(home):
    write_client(accounts.CLIENT_SECRET)
    with pytest.raises(ValueError, match="connect_account"):
        accounts.resolve("all")


def test_resolve_by_alias_email_list_and_all(home):
    accounts.save_accounts([Account("a@x.com", "work"), Account("b@y.com", "home")])
    assert [a.email for a in accounts.resolve("all")] == ["a@x.com", "b@y.com"]
    assert accounts.resolve("WORK")[0].email == "a@x.com"
    assert accounts.resolve("b@y.com")[0].alias == "home"
    assert [a.alias for a in accounts.resolve("home, work")] == ["home", "work"]
    with pytest.raises(ValueError, match="Unknown account 'nope'"):
        accounts.resolve("nope")
    with pytest.raises(ValueError, match="exactly one"):
        accounts.resolve_one("all")


def test_install_client_secret_accepts_desktop_client(home, tmp_path):
    src = tmp_path / "client_secret_1.json"
    write_client(src)
    accounts.install_client_secret(src)
    assert accounts.CLIENT_SECRET.exists()
    assert stat.S_IMODE(accounts.CLIENT_SECRET.stat().st_mode) == 0o600


def test_install_client_secret_rejects_web_client(home, tmp_path):
    src = tmp_path / "web.json"
    write_client(src, kind="web")
    with pytest.raises(ValueError, match="Desktop app"):
        accounts.install_client_secret(src)


def test_missing_token_asks_to_reconnect(home):
    acct = Account("a@x.com", "work")
    with pytest.raises(accounts.ReconnectNeeded, match="connect_account"):
        accounts.credentials_for(acct)


def test_save_client_writes_desktop_client(home):
    accounts.save_client(" 123-abc.apps.googleusercontent.com ", "GOCSPX-xyz", "proj-1")
    data = __import__("json").loads(accounts.CLIENT_SECRET.read_text())["installed"]
    assert data["client_id"] == "123-abc.apps.googleusercontent.com"
    assert data["client_secret"] == "GOCSPX-xyz" and data["project_id"] == "proj-1"
    assert stat.S_IMODE(accounts.CLIENT_SECRET.stat().st_mode) == 0o600


def test_save_client_rejects_bad_values(home):
    with pytest.raises(ValueError, match="googleusercontent"):
        accounts.save_client("nope", "GOCSPX-xyz")
    with pytest.raises(ValueError, match="client_secret"):
        accounts.save_client("1.apps.googleusercontent.com", "")
