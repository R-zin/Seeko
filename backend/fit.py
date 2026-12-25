"""What a posting says about pay, sponsorship and seniority, and whether that breaks a rule you set.

Plain rules over the saved description: no model call, so a deal-breaker is found before anything is spent on the job, and
every finding quotes the words it came from. What a posting does not state is never held against it.
"""
from __future__ import annotations
import re
from dataclasses import asdict, dataclass
from config.profile import CandidateProfile

LEVELS = ("intern", "junior", "mid", "senior", "lead", "manager")
LEVEL_LABELS = {"intern": "internship", "junior": "junior", "mid": "mid-level", "senior": "senior", "lead": "lead / staff / principal",
                "manager": "management"}
_LEVEL_RX = (("intern", r"\b(intern|internship|trainee|apprentice|working student|co-?op)\b"),
             ("manager", r"\b(manager|director|head of|vp|vice president|chief)\b"),
             ("lead", r"\b(lead|staff|principal|distinguished|architect)\b"),
             ("senior", r"\b(senior|sr|snr)\b"),
             ("junior", r"\b(junior|jr|graduate|new grad|entry[- ]level|associate|fresher)\b"))
# titles where "manager" is the craft, not the level
_IC_MANAGER = re.compile(r"\b(product|project|program|programme|account|community|marketing|social media|customer success|office|case) manager\b", re.I)


@dataclass
class Finding:
    key: str            # salary | sponsorship | years | level | phrase
    level: str          # break (one of your deal-breakers) | warn | good | info
    text: str
    quote: str = ""


def _lines(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(•-])|\n+", text or "")
    return [p for p in (re.sub(r"\s+", " ", x).strip(" •-*") for x in parts) if p]


# ── pay ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
_CODES = {"$": "USD", "US$": "USD", "C$": "CAD", "CA$": "CAD", "A$": "AUD", "AU$": "AUD", "S$": "SGD", "£": "GBP", "€": "EUR", "₹": "INR", "RS": "INR", "RS.": "INR"}
_CUR = r"(?:US\$|CA?\$|AU?\$|S\$|\$|£|€|₹|\bRs\.?|\b(?:USD|GBP|EUR|INR|CAD|AUD|SGD|CHF))"
_NUM = r"\d{1,3}(?:[,. ]\d{2,3})+(?!\d)|\d+(?:\.\d+)?"
_UNIT = r"(?:\s?(?:k|lakhs?|lacs?|lpa|l)\b)?"
_AMOUNT = rf"(?:(?P<c{{n}}>{_CUR})\s?)?(?P<n{{n}}>{_NUM})(?P<u{{n}}>{_UNIT})(?:\s?(?P<d{{n}}>{_CUR}))?"
_PAY = re.compile(_AMOUNT.replace("{n}", "1") + r"(?:\s*(?:-|–|—|to|and)\s*" + _AMOUNT.replace("{n}", "2") + r")?", re.I)
_PAY_WORDS = re.compile(r"\b(salary|salaries|compensation|pay|paid|wage|base|ctc|package|stipend|remuneration|earn|ote)\b", re.I)
_NOT_PAY = re.compile(r"\b(raised|funding|revenue|valuation|series [a-f]|assets|million|billion|bonus|401|budget|customers|users|allowance|"
                      r"reimburse\w*|credit|insurance|stock|equity|referral|processed|arr|pension)\b", re.I)
_PERIODS = (("hour", 2080, r"(?:per|an|/)\s?(?:hour|hr|h)\b|\bhourly\b"), ("day", 260, r"(?:per|a|/)\s?day\b|\bdaily\b"),
            ("month", 12, r"(?:per|a|/)\s?(?:month|mo)\b|\bmonthly\b|\bp\.?m\.?\b"),
            ("year", 1, r"(?:per|a|/)\s?(?:year|yr|annum)\b|\bannual(?:ly|ised|ized)?\b|\byearly\b|\bp\.?a\.?\b|\blpa\b|\bctc\b"))


_CUT = re.compile(r"[,;.+&()]|\b(?:plus|and|with)\b", re.I)


def _about_something_else(before: str, after: str) -> bool:
    """The words right around an amount (up to the nearest comma) name something that is not a salary."""
    return bool(_NOT_PAY.search(_CUT.split(before)[-1]) or _NOT_PAY.search(_CUT.split(after)[0]))


def _number(s: str) -> float:
    s = re.sub(r"(?<=\d{3})[.,]\d{2}$", "", s)                 # cents: "$120,000.00"
    if re.search(r"[,. ]\d{2,3}(?:[,. ]\d{3})*$", s) and not re.fullmatch(r"\d+\.\d{1,2}", s): s = re.sub(r"[,. ]", "", s)
    return float(s)


def _scale(unit: str) -> float:
    u = (unit or "").strip().lower()
    return 1000 if u == "k" else 100_000 if u else 1


def salary(text: str) -> dict | None:
    """The highest yearly pay the posting states: {low, high, currency, quote}. None when it states none."""
    best = None
    for line in _lines(text):
        if not re.search(r"\d", line): continue
        for m in _PAY.finditer(line):
            cur = next((m[g] for g in ("c1", "d1", "c2", "d2") if m[g]), "")
            units = [m["u1"] or "", m["u2"] or ""]
            lakh = any(u.strip().lower() in ("lpa", "lakh", "lakhs", "lac", "lacs") for u in units)
            if not cur and not lakh: continue
            near, after = line[max(0, m.start() - 60):m.end() + 40], line[m.end():m.end() + 25]
            if _about_something_else(line[max(0, m.start() - 30):m.start()], line[m.end():m.end() + 30]) or re.match(r"\s?(m|mm|b|bn|\+?\s?million|billion)\b", after, re.I): continue
            period = next(((p, x) for p, x, rx in _PERIODS if re.search(rx, line[m.start():m.end() + 30], re.I)), None)
            if not (period or lakh or _PAY_WORDS.search(near)): continue
            code = _CODES.get(cur.upper(), cur.upper()) or "INR"
            if not units[0].strip() and units[1].strip(): units[0] = units[1]       # "120-150k"
            if units[0].strip().lower() == "l" and code != "INR": continue
            a = _number(m["n1"]) * _scale(units[0])
            b = _number(m["n2"]) * _scale(units[1] or units[0] if m["n2"] and _number(m["n2"]) < 1000 else units[1]) if m["n2"] else a
            mult = period[1] if period else 1
            if not period and max(a, b) < 10_000: continue                          # no period and too small to be a year's pay
            low, high = sorted((a * mult, b * mult))
            if not 1_000 <= high <= 100_000_000: continue
            if best is None or high > best["high"]:
                best = {"low": round(low), "high": round(high), "currency": code, "quote": line[:240],
                        "converted": period[0] if period and period[1] != 1 else ""}
    return best


def _same_currency(theirs: str, yours: str, quote: str) -> bool:
    if theirs == yours: return True
    return theirs == "USD" and yours in ("CAD", "AUD", "SGD") and "US" not in quote       # a bare "$" in a local posting


# ── sponsorship ──────────────────────────────────────────────────────────────────────────────────────────────────────
_NO_SPONSOR = re.compile(
    r"\b(?:not|unable|cannot|can't|won't|don't|doesn't|no|never|without)\b(?:(?!\bbut\b)[^.?,;:!]){0,60}\bsponsor"
    r"|\bsponsorship\b[^.?]{0,30}\b(?:not|unavailable|isn't)\b"
    r"|\b(?:u\.?s\.?|us) citizen(?:s|ship)?\b(?:(?!\bnot\b)[^.?]){0,20}\b(?:only|required|is required)\b|\bmust be (?:a |an )?(?:u\.?s\.?|us|united states) citizens?\b", re.I)
_YES_SPONSOR = re.compile(r"\bsponsorship\b[^.?]{0,30}\b(?:available|provided|offered|possible)\b|\b(?:we|will|can|do|happy to|able to|offer|provide)\b[^.?]{0,25}\b(?:visa )?sponsor", re.I)


def sponsorship(text: str) -> tuple[str, str]:
    """("no" | "yes" | "", the sentence). A question on the form ("Will you require sponsorship?") says nothing."""
    yes = ""
    for line in _lines((text or "").replace("’", "'")):
        line = re.sub(r"\bwhether or not\b", "whether", line, flags=re.I)
        if "sponsor" not in line.lower() and "citizen" not in line.lower() or line.endswith("?"): continue
        if _NO_SPONSOR.search(line): return "no", line[:240]
        if _YES_SPONSOR.search(line) and re.search(r"\bvisas?\b|sponsorship|h-?1b|work permit|immigration", line, re.I): yes = yes or line[:240]
    return ("yes", yes) if yes else ("", "")


# ── seniority ────────────────────────────────────────────────────────────────────────────────────────────────────────
_YEARS = re.compile(r"(?<![\d.$£€])(\d{1,2})\s?\+?\s?(?:(?:-|–|—|to)\s?(\d{1,2})\s?\+?\s?)?(?:years?|yrs?)\b", re.I)
_OPTIONAL = re.compile(r"\b(preferred|nice to have|bonus|a plus|ideally|desirable|advantage|optional)\b", re.I)
_BOAST = re.compile(r"\b(we have|we've|our (?:company|team|founders?|clients?)|founded|for over|years ago|in business|contract)\b", re.I)


def years_required(text: str) -> tuple[int, str]:
    """The most experience the posting asks for (the low end of a range), with the line. (0, "") when not stated."""
    best, quote = 0, ""
    for line in _lines(text):
        if not re.search(r"experience|background|track record|working (?:with|in|as)", line, re.I) or _OPTIONAL.search(line) or _BOAST.search(line): continue
        for m in _YEARS.finditer(line):
            n = int(m[1])
            if best < n <= 20: best, quote = n, line[:240]
    return best, quote


def level_of(title: str, job_type: str = "job") -> str:
    if job_type == "internship": return "intern"
    for key, rx in _LEVEL_RX:
        if re.search(rx, title or "", re.I) and not (key == "manager" and _IC_MANAGER.search(title)): return key
    return "mid"


def _money(n: float, cur: str) -> str:
    return f"{cur} {n:,.0f}"


def findings(title: str, jd_text: str, job_type: str, prof: CandidateProfile) -> list[Finding]:
    """Everything worth knowing before you apply; the ones with level "break" cross a line you drew in Setup → Search."""
    rules, app, out = prof.search.deal_breakers, prof.application, []
    pay = salary(jd_text)
    if pay:
        rng = _money(pay["high"], pay["currency"]) if pay["low"] == pay["high"] else f"{_money(pay['low'], pay['currency'])} – {pay['high']:,.0f}"
        said = f"{rng} a year" + (f" (from the {pay['converted']} rate)" if pay["converted"] else "")
        cur = rules.salary_currency.upper()
        if rules.min_salary and not _same_currency(pay["currency"], cur, pay["quote"]):
            out.append(Finding("salary", "info", f"Pay: {said}. Not compared with your minimum, which is in {cur}.", pay["quote"]))
        elif rules.min_salary and pay["high"] < rules.min_salary:
            out.append(Finding("salary", "break", f"Pay tops out at {_money(pay['high'], pay['currency'])}, below your minimum of {rules.min_salary:,.0f}", pay["quote"]))
        else:
            out.append(Finding("salary", "good" if rules.min_salary else "info", f"Pay: {said}", pay["quote"]))
    says, quote = sponsorship(jd_text)
    if app.needs_sponsorship:
        if says == "no": out.append(Finding("sponsorship", "break" if rules.no_sponsorship else "warn", "Does not sponsor visas, and you need sponsorship", quote))
        elif says == "yes": out.append(Finding("sponsorship", "good", "Sponsors visas", quote))
        else: out.append(Finding("sponsorship", "info", "Does not say whether it sponsors visas"))
    need, quote = years_required(jd_text)
    if need and rules.max_years and need > rules.max_years:
        out.append(Finding("years", "break", f"Asks for {need}+ years of experience, more than your limit of {rules.max_years}", quote))
    elif need:
        short = app.years_experience and need > app.years_experience
        out.append(Finding("years", "warn" if short else "good" if app.years_experience else "info",
                           f"Asks for {need}+ years of experience" + (f"; your profile says {app.years_experience:g}" if app.years_experience else ""), quote))
    level = level_of(title, job_type)
    if level in rules.avoid_levels:
        out.append(Finding("level", "break", f"The title is {LEVEL_LABELS[level]}, a level you avoid", title))
    from jobsearch.classify import keyword_hits
    for phrase in keyword_hits(f"{title}\n{jd_text}", [p for p in rules.phrases if p.strip()]):
        line = next((x for x in _lines(jd_text) if phrase.lower() in x.lower()), title)
        out.append(Finding("phrase", "break", f"Mentions “{phrase}”", line[:240]))
    order = {"break": 0, "warn": 1, "good": 2, "info": 3}
    return sorted(out, key=lambda f: order[f.level])


def broken(items: list[Finding]) -> str:
    """The reasons to skip as one sentence ("" when no deal-breaker applies)."""
    return "; ".join(f.text for f in items if f.level == "break")


def as_dicts(items: list[Finding]) -> list[dict]:
    return [asdict(f) for f in items]
