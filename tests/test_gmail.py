import base64

from gmail_multi_mcp.accounts import Account
from gmail_multi_mcp.gmail import full_message, html_to_text


def b64(s):
    return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")


def msg(parts):
    return {
        "id": "m1", "threadId": "t1", "internalDate": "1700000000000", "labelIds": ["INBOX", "UNREAD"],
        "snippet": "hi",
        "payload": {
            "mimeType": "multipart/mixed",
            "headers": [{"name": "Subject", "value": "Hello"}, {"name": "From", "value": "Bob <b@x.com>"}],
            "parts": parts,
        },
    }


ACCT = Account("me@x.com", "work")


def test_prefers_plain_text_and_lists_attachments():
    m = full_message(ACCT, msg([
        {"mimeType": "multipart/alternative", "parts": [
            {"mimeType": "text/plain", "body": {"data": b64("plain body")}},
            {"mimeType": "text/html", "body": {"data": b64("<p>html body</p>")}},
        ]},
        {"mimeType": "application/pdf", "filename": "a.pdf", "body": {"attachmentId": "A1", "size": 9}},
    ]), 1000)
    assert m["body"] == "plain body"
    assert m["subject"] == "Hello" and m["unread"] and m["account"] == "work"
    assert m["attachments"] == [{"filename": "a.pdf", "mime_type": "application/pdf", "size": 9, "attachment_id": "A1"}]


def test_falls_back_to_html_and_truncates():
    m = full_message(ACCT, msg([{"mimeType": "text/html", "body": {"data": b64("<p>" + "x" * 50 + "</p>")}}]), 10)
    assert m["body"].startswith("x" * 10) and "truncated" in m["body"]


def test_html_to_text_drops_style_and_script():
    assert html_to_text("<style>a{}</style><script>bad()</script><p>Hi <b>there</b></p>") == "Hi there"
