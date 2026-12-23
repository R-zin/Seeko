"""Which job an email is about: the company in the sender, subject or text, then the title. When several jobs fit equally
well the choice is left to you, and an email that fits none is not stored at all."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from inbox.message import Mail
from inbox.rules import SUBJECT_HINT, is_ats
from scraper.dedupe import _SUFFIX, norm_text

CLOSED = ("rejected", "withdrawn", "accepted")
MIN_SCORE = 4.0


@dataclass
class Ref:
    """The few job columns matching needs."""
    id: str
    company: str
    title: str
    application_status: str
    norm: str = field(init=False)
    slug: str = field(init=False)
    title_norm: str = field(init=False)
    pattern: re.Pattern | None = field(init=False)

    def __post_init__(self):
        name = _SUFFIX.sub("", self.company).strip(" ,.-")
        self.norm = norm_text(self.company)
        self.slug = self.norm.replace(" ", "")
        self.title_norm = norm_text(re.split(r"\s*[(\[|]", self.title)[0]) or norm_text(self.title)
        words = [re.escape(w) for w in name.split()]
        flags = re.I if len(name) >= 8 or len(words) > 1 else 0      # "Box" and "Notion" are also words: match their case
        self.pattern = re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", flags) if len(self.slug) >= 2 else None

    def named_in(self, text: str) -> bool:
        return bool(self.pattern and self.pattern.search(text))

    def owns(self, domain: str) -> bool:
        return any(lab == self.slug or (len(self.slug) >= 5 and lab.startswith(self.slug)) for lab in domain.split(".")[:-1])


def _title_in(ref: Ref, text_norm: str) -> bool:
    return bool(ref.title_norm) and f" {ref.title_norm} " in f" {text_norm} "


def plausible(m: Mail, refs: list[Ref]) -> bool:
    """From the headers alone: is this email worth opening? Everything else in the mailbox is never downloaded."""
    if is_ats(m.domain) or SUBJECT_HINT.search(m.subject): return True
    return any(r.owns(m.domain) or r.named_in(m.sender_name) or r.named_in(m.subject) for r in refs)


def score(m: Mail, r: Ref, text_norm: str) -> float:
    title = _title_in(r, text_norm)
    ats = is_ats(m.domain)
    own_ats = ats and r.owns(m.domain)       # you applied to LinkedIn: not every LinkedIn email is about that
    s = 0.0
    if not own_ats or title:
        if r.owns(m.domain) or r.named_in(m.sender_name): s += 5
        if r.named_in(m.subject): s += 4
    if r.named_in(m.text): s += 2 + (2 if ats and not own_ats else 0)
    if not s: return 0.0
    if title: s += 4 + min(len(r.title_norm.split()), 9) / 10      # "Senior Backend Engineer" beats "Backend Engineer"
    elif r.application_status == "not_applied": return 0.0         # you never applied: only the exact title will do
    if r.application_status != "not_applied": s += 0.5
    if r.application_status in CLOSED: s -= 1
    return s


def match(m: Mail, refs: list[Ref]) -> tuple[str | None, list[str]]:
    """(job id, []) for one clear match, (None, ids) when several fit, (None, []) when none does."""
    text_norm = norm_text(m.subject + " \n " + m.text)
    ranked = sorted(((score(m, r, text_norm), r.id) for r in refs), key=lambda x: (-x[0], x[1]))
    if not ranked or ranked[0][0] < MIN_SCORE: return None, []
    top = [i for s, i in ranked if ranked[0][0] - s < 0.05]
    return (top[0], []) if len(top) == 1 else (None, top[:10])
