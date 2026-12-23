"""One raw email -> what the rules and the matcher need. Everything here is untrusted input: it is only ever read as text."""
from __future__ import annotations
import email
import email.policy
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from email.utils import parseaddr
from zoneinfo import ZoneInfo
from scraper.textutil import html_to_text

MAX_TEXT = 20_000
# Outlook writes Windows zone names into invites; the common ones.
WINDOWS_TZ = {"UTC": "UTC", "GMT Standard Time": "Europe/London", "W. Europe Standard Time": "Europe/Berlin",
              "Central Europe Standard Time": "Europe/Budapest", "Central European Standard Time": "Europe/Warsaw",
              "Romance Standard Time": "Europe/Paris", "E. Europe Standard Time": "Europe/Chisinau",
              "FLE Standard Time": "Europe/Kiev", "GTB Standard Time": "Europe/Bucharest",
              "Israel Standard Time": "Asia/Jerusalem", "Arabian Standard Time": "Asia/Dubai",
              "Arab Standard Time": "Asia/Riyadh", "Pakistan Standard Time": "Asia/Karachi",
              "India Standard Time": "Asia/Kolkata", "SE Asia Standard Time": "Asia/Bangkok",
              "Singapore Standard Time": "Asia/Singapore", "China Standard Time": "Asia/Shanghai",
              "Tokyo Standard Time": "Asia/Tokyo", "Korea Standard Time": "Asia/Seoul",
              "AUS Eastern Standard Time": "Australia/Sydney", "New Zealand Standard Time": "Pacific/Auckland",
              "Eastern Standard Time": "America/New_York", "Central Standard Time": "America/Chicago",
              "Mountain Standard Time": "America/Denver", "Pacific Standard Time": "America/Los_Angeles",
              "E. South America Standard Time": "America/Sao_Paulo"}


@dataclass
class Invite:
    title: str = ""
    day: date | None = None
    at: str = ""              # "HH:MM" in this machine's zone; "" = all day, or a zone Seeko does not know


@dataclass
class Mail:
    message_id: str = ""
    sender_name: str = ""
    sender: str = ""          # address, lower case
    subject: str = ""
    text: str = ""
    invite: Invite | None = None
    received_at: datetime | None = None
    raw_from: str = field(default="", repr=False)

    @property
    def domain(self) -> str:
        return self.sender.rpartition("@")[2]


def _header(msg, name: str) -> str:
    try: v = str(msg.get(name) or "")
    except Exception: v = ""          # a malformed header must not stop the scan
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", v)).strip()


def parse_header(raw: bytes, received_at: datetime | None = None) -> Mail:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    frm = _header(msg, "From")
    name, addr = parseaddr(frm)
    return Mail(message_id=_header(msg, "Message-ID")[:500], sender_name=name[:200], sender=addr.lower()[:200],
                subject=_header(msg, "Subject")[:500], received_at=received_at, raw_from=frm)


def _content(part) -> str:
    try:
        return str(part.get_content())
    except Exception:                 # unknown charset, broken encoding
        return (part.get_payload(decode=True) or b"").decode("utf-8", "replace")


_QUOTE = re.compile(r"^\s*(>|On .{5,200}wrote:\s*$|-{2,}\s*(Original|Forwarded) Message|_{20,}\s*$)", re.I)


def strip_quoted(text: str) -> str:
    """Only what this email adds: an old invitation quoted under a rejection must not count."""
    out = []
    for ln in text.splitlines():
        if _QUOTE.match(ln):
            if ln.lstrip().startswith(">"): continue
            break
        out.append(ln)
    return "\n".join(out).strip() or text.strip()


def parse(raw: bytes, received_at: datetime | None = None) -> Mail:
    m = parse_header(raw, received_at)
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    plain, html = [], []
    for part in msg.walk():
        if part.is_multipart(): continue
        kind = part.get_content_type()
        if kind == "text/calendar" or (part.get_filename() or "").lower().endswith(".ics"):
            m.invite = m.invite or parse_invite(_content(part)); continue
        if part.get_content_disposition() == "attachment": continue
        if kind == "text/plain": plain.append(_content(part))
        elif kind == "text/html": html.append(_content(part))
    text = "\n".join(plain).strip()
    if len(text) < 40 and html: text = html_to_text("\n".join(html))
    m.text = strip_quoted(text)[:MAX_TEXT]
    return m


def _unescape(v: str) -> str:
    return re.sub(r"\\(.)", lambda x: " " if x[1] in "nN" else x[1], v)


def parse_invite(ics: str) -> Invite | None:
    """The first event of a calendar invite, in local time. Cancellations are not invites."""
    lines = re.sub(r"\r?\n[ \t]", "", ics).splitlines()
    if any(ln.strip().upper() == "METHOD:CANCEL" for ln in lines): return None
    inv, inside = Invite(), False
    for ln in lines:
        head, _, value = ln.partition(":")
        name, *params = head.split(";")
        name, value = name.strip().upper(), value.strip()
        if name == "BEGIN" and value.upper() == "VEVENT": inside = True
        elif name == "END" and value.upper() == "VEVENT": break
        elif inside and name == "SUMMARY": inv.title = re.sub(r"\s+", " ", _unescape(value)).strip()[:200]
        elif inside and name == "DTSTART":
            tz = next((p.partition("=")[2].strip('"') for p in params if p.upper().startswith("TZID=")), "")
            inv.day, inv.at = _start(value, tz)
    return inv if inv.day else None


def _start(value: str, tzid: str) -> tuple[date | None, str]:
    m = re.fullmatch(r"(\d{8})(?:T(\d{4})\d{0,2}(Z?))?", value)
    if not m: return None, ""
    try:
        day = datetime.strptime(m[1], "%Y%m%d")
        if not m[2]: return day.date(), ""
        t = datetime.strptime(m[1] + m[2], "%Y%m%d%H%M")
        if m[3]: t = t.replace(tzinfo=timezone.utc)
        elif tzid:
            t = t.replace(tzinfo=ZoneInfo(WINDOWS_TZ.get(tzid, tzid)))
        local = t.astimezone()         # a naive ("floating") time is local already
        return local.date(), f"{local:%H:%M}"
    except (ValueError, OverflowError):
        return None, ""
    except Exception:                  # unknown zone name: the day is still useful, a wrong time is not
        return day.date(), ""
