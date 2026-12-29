"""Deterministic language rules. The LLM understands sentences; these handle the parts
that must never depend on a model's mood: clock times, danger, and "do not call me"."""
import re

from .models import SLOTS

_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_NUMBER_WORDS = {
    "nau": 9, "नौ": 9, "nine": 9, "das": 10, "दस": 10, "ten": 10,
    "gyarah": 11, "gyara": 11, "ग्यारह": 11, "eleven": 11, "barah": 12, "bara": 12, "बारह": 12, "twelve": 12,
    "ek": 1, "एक": 1, "one": 1, "do": 2, "दो": 2, "two": 2, "teen": 3, "तीन": 3, "three": 3,
    "char": 4, "chaar": 4, "चार": 4, "four": 4, "paanch": 5, "panch": 5, "पांच": 5, "पाँच": 5, "five": 5,
}
_CLOCK_WORD = r"(?:baje|bje|बजे|o'?clock|a\.?m\.?|p\.?m\.?)"
_DAY_PARTS = [  # first match wins, so the specific phrases come first
    (r"any ?time|kabhi bhi|कभी भी|whenever", SLOTS),
    (r"after lunch|lunch ke baad|लंच के बाद|post lunch|afternoon", ["14-16", "16-18"]),
    (r"before lunch|lunch se pe?hle|लंच से पहले|morning|subah|subeh|सुबह", ["09-11", "11-13"]),
    (r"dopa?ha?r|दोपहर|\bnoon\b", ["11-13", "14-16"]),
    (r"evening|shaa?m\b|शाम", ["16-18"]),
]


def slot_for_hour(hour: int) -> str | None:
    if hour < 7:  # nobody means 3 a.m. for a repair visit
        hour += 12
    for slot in SLOTS:
        start, end = map(int, slot.split("-"))
        if start <= hour < end:
            return slot
    return None


def resolve_slots(text: str | None) -> list[str] | None:
    """Slots a phrase could mean. None = no time mentioned, [] = a time outside working hours,
    one slot = clear, several = vague (the agent must ask)."""
    if not text:
        return None
    t = text.lower().translate(_DIGITS)
    t = re.sub(rf"({'|'.join(_NUMBER_WORDS)})(?=\s*{_CLOCK_WORD})", lambda m: str(_NUMBER_WORDS[m[1]]), t)

    m = re.search(r"\b(\d{1,2})(?::00)?\s*(?:-|–|to|se|से)\s*(\d{1,2})\b(?!\s*(?:years?|days?|saal|din))", t)
    if m:
        slot = slot_for_hour(int(m[1]))
        return [slot] if slot else []

    m = re.search(rf"\b(\d{{1,2}})(?::\d\d)?\s*({_CLOCK_WORD})|\b(?:at|by|after|before|around)\s+(\d{{1,2}})\b", t)
    if m:
        hour, meridiem = int(m[1] or m[3]), (m[2] or "").replace(".", "")
        if meridiem == "pm" and hour < 12:
            hour += 12
        elif hour < 7 and meridiem != "am":
            hour += 12
        if meridiem == "am" and hour < 7:
            return []
        if re.search(r"before|se pe?hle|से पहले", t):
            return [s for s in SLOTS if int(s.split("-")[1]) <= hour]
        if re.search(r"\bafter|ke baad|के बाद", t):
            return [s for s in SLOTS if int(s.split("-")[0]) >= hour]
        if hour == 13:  # technicians' lunch hour: either neighbour could suit
            return ["11-13", "14-16"]
        slot = slot_for_hour(hour)
        return [slot] if slot else []

    for pattern, slots in _DAY_PARTS:
        if re.search(pattern, t):
            return list(slots)
    return None


_DANGER = re.compile(
    r"\bburn(?:ing|t)\b|\bsmok(?:e|ing)\b|\bspark|\bshock|gas leak|on fire|caught fire|"
    r"\bjal(?:ne|ti|ta|a|i)\b|\bjal (?:rah|gay|ga)|\bdhu+a+n?\b|\bchingari|\bcurrent (?:lag|maar|aa)|gas ki (?:smell|badbu)|"
    r"जलने|जलती|जलता|जला |जली |जल (?:रह|ग)|धु[आएँं]|चिंगारी|करंट|गैस लीक|आग लग", re.I)
_NO_CALL = re.compile(
    r"(?:do not|don'?t|never|stop) (?:ever )?(?:call|phone|ring|calling|phoning)(?:ing)?\b(?! (?:me )?(?:before|after|until|in the|at)\b)|"
    r"(?:call|phone) (?:mat|nahi) k|dobara (?:call|phone) (?:mat|na)|"
    r"(?:कॉल|फोन|फ़ोन) (?:मत|नहीं|ना|न) कर", re.I)
_YES = re.compile(r"\b(?:yes|yeah|yep|ok(?:ay)?|sure|fine|works|haa?n?|ji|theek|thik|chalega)\b|हाँ|हां|ठीक|चलेगा|जी", re.I)
_NO = re.compile(r"\b(?:no|not|nahi|nahin|mat|don'?t|can'?t|won'?t)\b|नहीं|मत", re.I)
_OTHER_DAY = re.compile(
    r"day after|next week|parso|परसों|agle hafte|अगले हफ्ते|another day|some other day|dusre din|"
    r"\b(?:on|next) (?:mon|tues|wednes|thurs|fri|satur|sun)day", re.I)


def slots_wanted(time_phrase: str | None, reply: str) -> list[str] | None:
    """Slots meant by a reply. The model may quote only part of the time ("subah" from
    "subah, 9 baje"), so a clear slot in the full reply wins if it agrees with the quote."""
    quoted, full = resolve_slots(time_phrase), resolve_slots(reply)
    if quoted is None or (full and len(full) < len(quoted) and set(full) <= set(quoted)):
        return full
    return quoted


_VISIT_REQUEST = re.compile(r"\b(?:come|visit|slot|available|free|possible|send|aa|aao|aaoge|aana|aaiye)\b|आ सक|आए|आओ|आ जा", re.I)


def is_time_request(question: str) -> bool:
    """"Can you come at 11?" asks for a slot; the schedule answers it, not the FAQ."""
    return resolve_slots(question) is not None and bool(_VISIT_REQUEST.search(question))


_HINGLISH = re.compile(
    r"\b(?:hai|hain|hoon|nahi|nahin|kal|mera|mere|meri|mujhe|aap|main|mein|ke|ka|ki|ko|se|raha|rahi|rahe|baje|karo|kar|aana|chahiye|"
    r"theek|haan|ghar|paas|kya|subah|shaam|dopahar)\b", re.I)


def language_of(text: str) -> str:
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    return "hinglish" if _HINGLISH.search(text) else "en"


def is_danger(text: str) -> bool:
    return bool(_DANGER.search(text))


def is_do_not_call(text: str) -> bool:
    return bool(_NO_CALL.search(text))


def is_yes(text: str) -> bool:
    return bool(_YES.search(text)) and not _NO.search(text)


def wants_other_day(text: str) -> bool:
    return bool(_OTHER_DAY.search(text))
