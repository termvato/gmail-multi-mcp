"""Thin, synchronous Gmail API helpers. All take an Account and return plain dicts."""

from __future__ import annotations

import base64
import re
from email.message import EmailMessage
from html.parser import HTMLParser

from .accounts import Account, service_for

SUMMARY_HEADERS = ["From", "To", "Cc", "Subject", "Date"]


# ---------- parsing ----------

def _headers(payload: dict) -> dict[str, str]:
    return {h["name"]: h["value"] for h in payload.get("headers", [])}


def _b64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


class _TextFromHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self._skip += 1
        elif tag in ("br", "p", "div", "tr", "li", "h1", "h2", "h3"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    p = _TextFromHTML()
    p.feed(html)
    text = "".join(p.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def _walk(part: dict, plain: list[str], html: list[str], attachments: list[dict]) -> None:
    mime = part.get("mimeType", "")
    body = part.get("body", {})
    if part.get("filename"):
        attachments.append(
            {
                "filename": part["filename"],
                "mime_type": mime,
                "size": body.get("size", 0),
                "attachment_id": body.get("attachmentId"),
            }
        )
    elif mime == "text/plain" and body.get("data"):
        plain.append(_b64(body["data"]).decode("utf-8", "replace"))
    elif mime == "text/html" and body.get("data"):
        html.append(_b64(body["data"]).decode("utf-8", "replace"))
    for sub in part.get("parts", []) or []:
        _walk(sub, plain, html, attachments)


def summarize(acct: Account, msg: dict) -> dict:
    h = _headers(msg.get("payload", {}))
    return {
        "account": acct.alias or acct.email,
        "account_email": acct.email,
        "id": msg["id"],
        "thread_id": msg.get("threadId"),
        "date": h.get("Date"),
        "from": h.get("From"),
        "to": h.get("To"),
        "subject": h.get("Subject"),
        "snippet": msg.get("snippet"),
        "labels": msg.get("labelIds", []),
        "unread": "UNREAD" in msg.get("labelIds", []),
        "_ts": int(msg.get("internalDate", 0)),
    }


def full_message(acct: Account, msg: dict, max_body_chars: int) -> dict:
    out = summarize(acct, msg)
    h = _headers(msg.get("payload", {}))
    out["cc"] = h.get("Cc")
    out["reply_to"] = h.get("Reply-To")
    plain, html, attachments = [], [], []
    _walk(msg.get("payload", {}), plain, html, attachments)
    body = "\n".join(plain).strip() or html_to_text("\n".join(html))
    if len(body) > max_body_chars:
        body = body[:max_body_chars] + f"\n\n[... truncated, {len(body) - max_body_chars} more chars]"
    out["body"] = body
    out["attachments"] = attachments
    return out


# ---------- reads ----------

def search(acct: Account, query: str, max_results: int) -> list[dict]:
    svc = service_for(acct)
    resp = svc.users().messages().list(userId="me", q=query, maxResults=max_results).execute()
    results = []
    for ref in resp.get("messages", []):
        msg = (
            svc.users()
            .messages()
            .get(userId="me", id=ref["id"], format="metadata", metadataHeaders=SUMMARY_HEADERS)
            .execute()
        )
        results.append(summarize(acct, msg))
    return results


def get_message(acct: Account, message_id: str, max_body_chars: int) -> dict:
    svc = service_for(acct)
    msg = svc.users().messages().get(userId="me", id=message_id, format="full").execute()
    return full_message(acct, msg, max_body_chars)


def get_thread(acct: Account, thread_id: str, max_body_chars: int) -> dict:
    svc = service_for(acct)
    t = svc.users().threads().get(userId="me", id=thread_id, format="full").execute()
    msgs = [full_message(acct, m, max_body_chars) for m in t.get("messages", [])]
    for m in msgs:
        m.pop("_ts", None)
    return {"account": acct.alias or acct.email, "thread_id": thread_id, "messages": msgs}


def list_labels(acct: Account) -> list[dict]:
    svc = service_for(acct)
    labels = svc.users().labels().list(userId="me").execute().get("labels", [])
    return [{"id": l["id"], "name": l["name"], "type": l.get("type")} for l in labels]


def profile(acct: Account) -> dict:
    svc = service_for(acct)
    p = svc.users().getProfile(userId="me").execute()
    unread = (
        svc.users().labels().get(userId="me", id="INBOX").execute().get("messagesUnread", 0)
    )
    return {
        "account": acct.alias or acct.email,
        "email": p["emailAddress"],
        "total_messages": p.get("messagesTotal"),
        "unread_in_inbox": unread,
    }


def get_attachment(acct: Account, message_id: str, attachment_id: str) -> bytes:
    svc = service_for(acct)
    a = (
        svc.users()
        .messages()
        .attachments()
        .get(userId="me", messageId=message_id, id=attachment_id)
        .execute()
    )
    return _b64(a["data"])


# ---------- writes ----------

def _build_raw(
    acct: Account,
    to: str,
    subject: str,
    body: str,
    cc: str | None,
    bcc: str | None,
    reply_to_message_id: str | None,
) -> dict:
    svc = service_for(acct)
    msg = EmailMessage()
    msg["From"] = acct.email
    msg["To"] = to
    if cc:
        msg["Cc"] = cc
    if bcc:
        msg["Bcc"] = bcc
    thread_id = None
    if reply_to_message_id:
        orig = (
            svc.users()
            .messages()
            .get(
                userId="me",
                id=reply_to_message_id,
                format="metadata",
                metadataHeaders=["Subject", "Message-ID", "References"],
            )
            .execute()
        )
        h = _headers(orig["payload"])
        thread_id = orig["threadId"]
        mid = h.get("Message-ID") or h.get("Message-Id")
        if mid:
            msg["In-Reply-To"] = mid
            msg["References"] = f"{h.get('References', '')} {mid}".strip()
        if not subject:
            s = h.get("Subject", "")
            subject = s if s.lower().startswith("re:") else f"Re: {s}"
    msg["Subject"] = subject or ""
    msg.set_content(body)
    raw = {"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}
    if thread_id:
        raw["threadId"] = thread_id
    return raw


def send(acct: Account, **kw) -> dict:
    raw = _build_raw(acct, **kw)
    sent = service_for(acct).users().messages().send(userId="me", body=raw).execute()
    return {"account": acct.email, "sent_message_id": sent["id"], "thread_id": sent.get("threadId")}


def draft(acct: Account, **kw) -> dict:
    raw = _build_raw(acct, **kw)
    d = service_for(acct).users().drafts().create(userId="me", body={"message": raw}).execute()
    return {"account": acct.email, "draft_id": d["id"], "message_id": d["message"]["id"]}


def _label_ids(acct: Account, names: list[str]) -> list[str]:
    if not names:
        return []
    labels = list_labels(acct)
    by_name = {l["name"].lower(): l["id"] for l in labels}
    by_id = {l["id"] for l in labels}
    ids = []
    for n in names:
        if n in by_id:
            ids.append(n)
        elif n.lower() in by_name:
            ids.append(by_name[n.lower()])
        else:
            raise ValueError(f"Label '{n}' not found in {acct.email}")
    return ids


def modify(acct: Account, message_id: str, add: list[str], remove: list[str]) -> dict:
    body = {"addLabelIds": _label_ids(acct, add), "removeLabelIds": _label_ids(acct, remove)}
    m = service_for(acct).users().messages().modify(userId="me", id=message_id, body=body).execute()
    return {"account": acct.email, "id": m["id"], "labels": m.get("labelIds", [])}


def trash(acct: Account, message_id: str) -> dict:
    service_for(acct).users().messages().trash(userId="me", id=message_id).execute()
    return {"account": acct.email, "id": message_id, "trashed": True}
