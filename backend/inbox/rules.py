"""What an email says about an application, by wording alone. No network, no model.

Works sentence by sentence and ignores conditional ones: "if your profile matches we will invite you to an interview"
is in most confirmations and is not an invitation. A rejection outranks everything, since rejections thank you for
applying and mention interviews too.
"""
from __future__ import annotations
import re
from dataclasses import dataclass
from inbox.message import Mail

KINDS = ("confirmation", "assessment", "interview", "offer", "rejection")
_r = lambda *ps: re.compile("|".join(ps), re.I)

PATTERNS = {
    "rejection": _r(
        r"\bnot (?:be )?(?:to )?(?:mov(?:e|ing)|proceed(?:ing)?|progress(?:ing)?|go(?:ing)?|tak(?:e|ing))\b.{0,40}\b(?:forward|further|with|ahead|next)\b",
        r"\b(?:mov(?:e|ing)|proceed(?:ing)?|go(?:ing)?|gone|moved|continu(?:e|ing)|proceeded)\b.{0,20}\bwith (?:other|another|different) (?:candidate|applicant)",
        r"\b(?:pursue|selected|chosen|chose|hired|offered).{0,30}\b(?:other|another|different) (?:candidate|applicant)",
        r"\bother candidates? (?:who|whose)\b", r"\bnot (?:been )?(?:selected|successful|shortlisted|a (?:good )?(?:match|fit))\b",
        r"\bunsuccessful\b", r"\bno longer (?:be |being )?(?:under consideration|consider)", r"\b(?:position|role|job|vacancy) (?:has been|was|is now|is) (?:already )?(?:filled|closed|cancell?ed)\b",
        r"\bregret to (?:inform|let|tell)", r"\b(?:unable|not able) to (?:offer|move|proceed|progress|take)\b"),
    "offer": _r(
        r"\b(?:pleased|delighted|excited|thrilled|happy|like) to (?:extend|make) (?:you )?(?:an?|this|our|the)\b.{0,20}\boffer\b",
        r"\boffer (?:you )?(?:the|a) (?:position|role|job|internship)\b", r"\b(?:your|the attached|signed?) (?:formal |official |job |employment |written )?offer letter\b",
        r"^(?:your )?(?:job|employment|internship)? ?offer (?:letter )?(?:from|for|at|-|–|—|:)"),
    "assessment": _r(
        r"\b(?:coding|technical|online|skills?|programming|take[- ]?home|aptitude|cognitive|video|pre-?employment|hackerrank|codility|codesignal|testgorilla)\b.{0,25}\b(?:assessment|challenge|test|exercise|assignment)\b",
        r"\b(?:complete|take|start|begin|submit)\b.{0,40}\b(?:assessment|challenge|test|exercise|assignment|questionnaire)\b",
        r"\binvit\w+.{0,60}\b(?:assessment|challenge|test)\b", r"\b(?:your|the) assessment\b"),
    "interview": _r(
        r"\binvit\w+.{0,60}\b(?:interview|call|chat|conversation|meet|onsite)\b", r"\binterview (?:invitation|invite|confirm\w*|schedul\w*|details|availability|request)\b",
        r"\b(?:schedule|book|arrange|set up|confirm|reschedule)\b.{0,50}\b(?:interview|call|chat|conversation|meeting|phone screen|onsite)\b",
        r"\byour (?:\w+ ){0,3}interview (?:is|has been|with|on|at)\b", r"\bphone (?:screen|interview)\b.{0,60}\b(?:with|on|time)\b",
        r"\b(?:share|send|let (?:me|us) know|what is|what's|provide)\b.{0,30}\byour availability\b", r"\b(?:love|like|want|great|keen) to (?:speak|chat|talk|meet|connect)\b",
        r"\boffer you an? (?:\w+ )?interview\b", r"\b(?:mov(?:e|ing)|advanc(?:e|ing)|progress(?:ing)?)\b.{0,15}\byou\b.{0,30}\bnext (?:round|stage|step)\b"),
    "confirmation": _r(
        r"\bthank(?:s| you)(?: so much| very much)? for (?:applying|your (?:recent )?(?:application|interest)|submitting|taking the time to apply)",
        r"\b(?:received|got|reviewing) your (?:\w+ )?(?:application|resume|résumé|cv)\b", r"\bapplication (?:has been |was |is )?(?:successfully )?(?:received|submitted|sent|confirm\w*)\b",
        r"\byour application (?:to|for|at|was sent)\b"),
}
# Sentences about what may happen, not what did
CONDITIONAL = _r(r"\bif\b", r"\bshould (?:you|we|your|there|the)\b", r"\bin (?:the )?(?:event|case)\b", r"\bwhether\b", r"\b(?:may|might|could)\b",
                 r"\bonly (?:those|candidates|shortlisted)\b", r"\bshortlisted (?:candidates|applicants)\b", r"\bunless\b",
                 r"\b(?:we|team|recruiter|someone)\b.{0,30}\bwill\b.{0,30}\b(?:contact|reach out|be in touch|get back|review)\b",
                 r"\bour (?:hiring|interview|recruitment) process\b", r"\bdue to the (?:high )?(?:volume|number)\b")
# Newsletters and job alerts use the same words
BULK = _r(r"\bjobs? alerts?\b", r"\bnew jobs?\b", r"\bjobs? (?:for you|you may|matching|near)\b", r"\brecommended (?:jobs?|for you)\b", r"\b\d+\+? (?:new )?(?:jobs|roles|openings)\b",
          r"\b(?:is|are) hiring\b", r"\bnewsletter\b", r"\bweekly digest\b", r"\bapply (?:now|today)\b", r"\bwebinar\b", r"\bjob offers\b", r"\binterview (?:tips|questions)\b", r"\bfinish your application\b")
SUBJECT_HINT = _r(r"\bappl(?:ication|ying|ied)\b", r"\binterview", r"\bassessment\b", r"\b(?:coding|technical|skills) (?:challenge|test)\b", r"\boffer\b", r"\bcandida(?:te|cy)\b",
                  r"\byour (?:profile|resume|résumé|cv)\b", r"\bnext steps?\b", r"\b(?:role|position|opportunity|internship)\b", r"\bavailability\b", r"\brecruit", r"\bhiring\b")
# Applicant tracking systems, job boards and assessment tools: they send for many companies
ATS = ("greenhouse.io", "greenhouse-mail.io", "lever.co", "ashbyhq.com", "myworkday.com", "workday.com", "smartrecruiters.com", "icims.com", "jobvite.com",
       "workablemail.com", "workable.com", "bamboohr.com", "teamtailor.com", "teamtailor-mail.com", "recruitee.com", "breezy.hr", "successfactors.com", "taleo.net", "oraclecloud.com",
       "personio.de", "personio.com", "linkedin.com", "indeed.com", "indeedemail.com", "glassdoor.com", "internshala.com", "wellfound.com", "hackerrank.com", "hackerrankforwork.com",
       "codility.com", "codesignal.com", "testgorilla.com", "calendly.com", "goodtime.io", "modernloop.io")


@dataclass
class Reading:
    kind: str = ""                # one of KINDS; "" = says nothing about an application
    sure: bool = True             # False: worth a second look (the model if you allow it, otherwise you)
    sentence: str = ""            # the words that decided it


def is_ats(domain: str) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in ATS)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n\s*\n|\n(?=\s*[-*•])", text)
    return [s for s in (re.sub(r"\s+", " ", p).strip() for p in parts) if s]


def read(m: Mail) -> Reading:
    if BULK.search(m.subject): return Reading()
    score, first = dict.fromkeys(KINDS, 0), {}
    for i, s in enumerate([m.subject, *sentences(m.text)[:120]]):
        s = s[:600].replace("’", "'")
        cond = i > 0 and CONDITIONAL.search(s)
        for kind in KINDS:
            if cond and kind != "confirmation": continue
            if PATTERNS[kind].search(s):
                score[kind] += 2 if i == 0 else 1
                first.setdefault(kind, s)
    said = [k for k in KINDS if score[k]]
    if not said and not m.invite: return Reading()
    if score["rejection"]:
        return Reading("rejection", True, first["rejection"])
    if score["offer"]:
        return Reading("offer", not score["interview"], first["offer"])
    if m.invite:
        return Reading("interview", bool(score["interview"]), first.get("interview") or m.invite.title)
    if score["interview"] or score["assessment"]:
        kind = "interview" if score["interview"] > score["assessment"] else "assessment"
        clear = min(score["interview"], score["assessment"]) == 0 and not (score["confirmation"] >= 2 and score[kind] < 2)
        return Reading(kind, clear, first[kind])
    return Reading("confirmation", True, first["confirmation"])
