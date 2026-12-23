"""A mailbox that can only be read.

An app password lets its holder do anything to the mailbox, so the limit is enforced here: every IMAP command passes
through `_command`, which refuses all but the few below. The folder is opened with EXAMINE (read-only on the server too)
and messages are fetched with BODY.PEEK, so they are not even marked as read.
"""
from __future__ import annotations
import imaplib
import re
import ssl
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone

ALLOWED = {"CAPABILITY", "LOGIN", "EXAMINE", "UID", "LOGOUT"}
ALLOWED_UID = {"SEARCH", "FETCH"}
MAX_BYTES = 1_000_000      # of one message; the text comes first, attachments after it
CHUNK = 100
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class MailboxError(Exception):
    """`auth`: the server refused the login, so trying again with the same password is pointless."""
    def __init__(self, message: str, auth: bool = False):
        super().__init__(message); self.auth = auth


class ReadOnlyViolation(RuntimeError):
    pass


def check_command(name: str, args: tuple) -> None:
    name = name.upper()
    if name not in ALLOWED:
        raise ReadOnlyViolation(f"IMAP {name} is not allowed: Seeko only reads the mailbox")
    if name == "UID":
        sub = str(args[0]).upper() if args else ""
        if sub not in ALLOWED_UID:
            raise ReadOnlyViolation(f"IMAP UID {sub} is not allowed: Seeko only reads the mailbox")
        # BODY[...] and RFC822 / RFC822.TEXT mark a message as read; BODY.PEEK[...] does not
        if sub == "FETCH" and re.search(r"BODY\[|RFC822(?!\.SIZE|\.HEADER)", " ".join(map(str, args[1:])).upper()):
            raise ReadOnlyViolation("fetching without PEEK would mark the message as read")


class _ReadOnly:
    def _command(self, name, *args):
        check_command(name, args)
        return super()._command(name, *args)


class ReadOnlySSL(_ReadOnly, imaplib.IMAP4_SSL): pass
class ReadOnlyPlain(_ReadOnly, imaplib.IMAP4): pass     # tests only: a fake server on this machine


@dataclass
class Header:
    uid: int
    received_at: datetime          # naive UTC, when the server got it
    raw: bytes


def clean_password(p: str) -> str:
    """Google shows app passwords as four groups of four; the spaces are not part of the password."""
    p = p.strip()
    return p.replace(" ", "") if re.fullmatch(r"[a-z]{4}( [a-z]{4}){3}", p) else p


def _quote(s: str, what: str) -> str:
    if not s.isascii() or re.search(r"[\x00-\x1f\x7f]", s):
        raise MailboxError(f"the {what} may only contain plain ASCII characters")
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


class Mailbox:
    """Blocking; the service runs it in a thread. Use as a context manager."""

    def __init__(self, host: str, port: int, user: str, password: str, folder: str = "INBOX", timeout: float = 30,
                 connect=None):
        self.host, self.port, self.user, self.password = host.strip(), port, user.strip(), clean_password(password)
        self.folder, self.timeout = folder.strip() or "INBOX", timeout
        self._connect = connect or (lambda h, p, t: ReadOnlySSL(h, p, ssl_context=ssl.create_default_context(), timeout=t))
        self.uidvalidity = ""
        self.imap = None

    def __enter__(self) -> "Mailbox":
        user, password, folder = _quote(self.user, "user name"), _quote(self.password, "password"), _quote(self.folder, "folder name")
        try:
            self.imap = self._connect(self.host, self.port, self.timeout)
        except (OSError, imaplib.IMAP4.error) as e:
            raise MailboxError(f"cannot reach {self.host}:{self.port} ({e or type(e).__name__})") from e
        try:
            try:
                typ, data = self.imap._simple_command("LOGIN", user, password)
                if typ != "OK": self._refused(data)
            except imaplib.IMAP4.abort: raise
            except imaplib.IMAP4.error as e:
                self._refused(e.args)
            self.imap.state = "AUTH"
            typ, data = self.imap.select(folder, readonly=True)
            if typ != "OK":
                raise MailboxError(f"cannot open the folder “{self.folder}”: {self._text(data)}")
            self.uidvalidity = self._text(self.imap.response("UIDVALIDITY")[1])
        except MailboxError:
            self.__exit__(); raise
        except (OSError, imaplib.IMAP4.error) as e:
            self.__exit__(); raise MailboxError(f"the mail server dropped the connection ({e})") from e
        return self

    def _refused(self, why):
        raise MailboxError(f"{self.host} refused the login ({self._text(why)}). Most providers, Gmail included, "
                           "need an app password here, not your normal one.", auth=True)

    def __exit__(self, *_):
        if self.imap is not None:
            try: self.imap.logout()
            except (OSError, imaplib.IMAP4.error): pass
            self.imap = None

    @staticmethod
    def _text(data) -> str:
        d = next((x for x in data or [] if x), b"")
        return (d.decode("utf-8", "replace") if isinstance(d, bytes) else str(d))[:200]

    def _uid(self, *args) -> list:
        try:
            typ, data = self.imap.uid(*args)
        except (OSError, imaplib.IMAP4.error) as e:
            raise MailboxError(f"reading mail failed: {e or type(e).__name__}") from e
        if typ != "OK": raise MailboxError(f"reading mail failed: {self._text(data)}")
        return data

    def uids(self, since: date | None = None, after: int = 0) -> list[int]:
        """Message numbers newer than `after`, or received since a day."""
        if after: crit = ("UID", f"{after + 1}:*")
        else: crit = ("SINCE", f"{since.day:02d}-{MONTHS[since.month - 1]}-{since.year}") if since else ("ALL",)
        found = {int(n) for part in self._uid("SEARCH", *crit) if part for n in part.split()}
        return sorted(n for n in found if n > after)      # "n:*" always includes the newest message, even an old one

    def headers(self, uids: list[int]) -> list[Header]:
        out = []
        for i in range(0, len(uids), CHUNK):
            data = self._uid("FETCH", ",".join(map(str, uids[i:i + CHUNK])),
                             "(UID INTERNALDATE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)])")
            for k, item in enumerate(data):
                if not isinstance(item, tuple): continue
                after = data[k + 1] if k + 1 < len(data) and isinstance(data[k + 1], bytes) else b""
                meta = item[0] + b" " + after             # servers may put UID / INTERNALDATE after the literal
                uid = re.search(rb"\bUID (\d+)", meta)
                if not uid: continue
                t = imaplib.Internaldate2tuple(meta)
                when = datetime.fromtimestamp(time.mktime(t), timezone.utc) if t else datetime.now(timezone.utc)
                out.append(Header(int(uid[1]), when.replace(tzinfo=None), item[1]))
        return sorted(out, key=lambda h: h.uid)

    def body(self, uid: int) -> bytes:
        data = self._uid("FETCH", str(uid), f"(UID BODY.PEEK[]<0.{MAX_BYTES}>)")
        return next((x[1] for x in data if isinstance(x, tuple)), b"")
