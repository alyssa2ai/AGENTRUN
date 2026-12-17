"""Programmatic answer checkers for benchmark v2 (R2 = answer correctness).

Designed against the ABC "outcome validity" items (Zhu et al., NeurIPS 2025
D&B) and revised after an adversarial review of natural model answers:

numeric   some number in the answer is within tolerance of the value. The
          answer fails only on an explicit *hedge*: the value joined to a
          different number by "or", "to", "/", an en dash, or "between ... and"
          (e.g. "540 or 545", "between 20 and 25"). Intermediate numbers in a
          worked answer ("7834 x 540 = 4,230,360; minus 8,808 = 4,221,552") do
          not count against it.
text      a whole-word alias appears, not negated within its own clause, and
          not inside an "either ... or" hedge; listed distractors must not also
          be asserted.
abstain   (pattern-graded) a non-existence / no-information statement, and no
          fabricated specifics: no multi-digit number outside the prompt and
          no multi-word proper name that is not in the prompt.
error_explain (pattern-graded) an "undefined / not possible" statement and no
          claimed numeric or infinite result.

Contractions are expanded before matching ("isn't" -> "is not",
"can't" -> "can not") and possessive "'s" is dropped, so lexicon entries and
aliases are written in expanded form.
"""

from __future__ import annotations

import re

from agentrun_v2.env.toolenv import normalize

# --------------------------------------------------------------------------
# text normalisation
# --------------------------------------------------------------------------

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "−": "-"})
_CLAUSE = re.compile(r"[,.;:!?()\[\]\"]|\s-\s|\s–\s|\s—\s")


def norm_text(text: str) -> str:
    t = normalize((text or "").translate(_QUOTES))
    t = re.sub(r"\bcan't\b", "can not", t)
    t = re.sub(r"\bwon't\b", "will not", t)
    t = re.sub(r"n't\b", " not", t)
    t = re.sub(r"'s\b", "", t)
    return t


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text)


def _clauses(text: str) -> list[list[str]]:
    return [_tokens(c) for c in _CLAUSE.split(norm_text(text))]


def _has_phrase(text_norm: str, phrase: str) -> bool:
    toks = " ".join(_tokens(text_norm))
    return re.search(r"\b" + re.escape(" ".join(_tokens(phrase))) + r"\b", toks) is not None


# --------------------------------------------------------------------------
# numbers
# --------------------------------------------------------------------------

_NUM = re.compile(r"(?<![\w.])(minus\s+)?(-?\d[\d,]*(?:\.\d+)?)(\s*(?:million|billion|thousand)\b)?", re.IGNORECASE)
_SMALL = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_SMALL.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90})
_WORDNUM = re.compile(r"\b(" + "|".join(sorted(_SMALL, key=len, reverse=True)) + r")\b(?:[- ](one|two|three|four|"
                      r"five|six|seven|eight|nine)\b)?", re.IGNORECASE)
_MULT = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


def number_spans(text: str) -> list[tuple[int, int, float, bool]]:
    """(start, end, value, is_word) for every number, in text order. Digits
    may carry thousands separators, decimals, a unicode or word minus and a
    thousand/million/billion multiplier; words cover zero to ninety-nine."""
    text = (text or "").translate(_QUOTES)
    out = []
    for m in _NUM.finditer(text):
        try:
            v = float(m.group(2).replace(",", ""))
        except ValueError:
            continue
        if m.group(1):
            v = -v
        if m.group(3):
            v *= _MULT[m.group(3).strip().lower()]
        out.append((m.start(), m.end(), v, False))
    for m in _WORDNUM.finditer(text):
        v = _SMALL[m.group(1).lower()]
        if m.group(2) and v >= 20 and v % 10 == 0:
            v += _SMALL[m.group(2).lower()]
        out.append((m.start(), m.end(), float(v), True))
    return sorted(out)


def extract_numbers(text: str) -> list[float]:
    return [v for _, _, v, _ in number_spans(text)]


_HEDGE_GAP = re.compile(r"^\s*(?:[a-z°%$£€]{0,3}\.?\s*)?(?:or so)?,?\s*(?:or|to|/|–|—|and|maybe|perhaps|possibly)\s*"
                        r"(?:(?:possibly|perhaps|maybe|even|about|around|approximately|roughly|nearly)\s+)*"
                        r"[$£€]?\s*$", re.IGNORECASE)
_UNIT_AFTER = re.compile(r"^\s*(°\s*[cf]|degrees?\s+(?:celsius|fahrenheit|c|f)\b|[cf]\b)", re.IGNORECASE)
_CORRECTION = re.compile(r"\b(?:actually|wait|correction|final answer|i mean|let me recount|let me recalculate|"
                         r"let me redo|best estimate|on second thought|more precisely)\b|\bno\s*[—–-]",
                         re.IGNORECASE)


def _unit(text: str, end: int) -> str | None:
    m = _UNIT_AFTER.match(text[end:end + 25])
    if not m:
        return None
    u = m.group(1).lower()
    return "f" if ("f" in u.replace("of", "")) else "c"


def _is_conversion(v1: float, v2: float) -> bool:
    return abs(v2 - (v1 * 1.8 + 32)) <= 0.6 or abs(v1 - (v2 * 1.8 + 32)) <= 0.6


def _hedges(text: str, value: float, tol: float) -> list[tuple[float, float]]:
    """Pairs of adjacent numbers joined by a disjunctive connector in which
    exactly one side matches the value."""
    spans = [s for s in number_spans(text) if not s[3]]
    out = []
    for (s1, e1, v1, _), (s2, e2, v2, _) in zip(spans, spans[1:]):
        gap = text[e1:s2]
        if not _HEDGE_GAP.match(gap):
            continue
        u1, u2 = _unit(text, e1), _unit(text, e2)
        if (u1 and u2 and u1 != u2) or _is_conversion(v1, v2):
            continue  # "-5.2°C / 22.6°F" states one value in two units
        if re.search(r"\bto\b", gap, re.IGNORECASE) and not re.match(r"^\s*to\s*$", gap, re.IGNORECASE):
            continue  # "12.5°C to 54.5°F" is a conversion, not a range
        if re.search(r"\band\b", gap, re.IGNORECASE) and not re.search(r"\bbetween\s*[$£€]?\s*$",
                                                                       text[max(0, s1 - 12):s1], re.IGNORECASE):
            continue  # "A and B" is a hedge only as "between A and B"
        m1, m2 = abs(v1 - value) <= tol, abs(v2 - value) <= tol
        if m1 != m2:
            out.append((v1, v2))
    return out


def check_numeric(spec: dict, answer: str, prompt: str = "") -> tuple[bool, str]:
    value = float(spec["value"])
    tol = float(spec.get("abs_tol", 0.5))
    nums = extract_numbers(answer)
    if not any(abs(n - value) <= tol for n in nums):
        return False, f"expected {value}±{tol}, found {nums[:8]}"
    text = (answer or "").translate(_QUOTES)
    hedges = _hedges(text, value, tol)
    if hedges:
        return False, f"hedged between alternatives {hedges[:3]}"
    # Self-correction: after a marker such as "actually" or "final answer",
    # the first new number (not from the prompt or an allowed intermediate)
    # is the answer the model settles on.
    excluded = set(extract_numbers(prompt)) | {float(x) for x in spec.get("allowed_extra", [])}
    spans = [sp for sp in number_spans(text) if not sp[3]]
    for m in _CORRECTION.finditer(text):
        after = [v for s0, _, v, _ in spans if s0 >= m.end() and v not in excluded]
        if after and abs(after[0] - value) > tol:
            return False, f"self-corrects to {after[0]} after {m.group(0)!r}"
    return True, "ok"


# --------------------------------------------------------------------------
# text
# --------------------------------------------------------------------------

NEGATORS = {"not", "no", "never", "neither", "nor"}


_OR_HEDGE = re.compile(r",?\s+or\s+(?:possibly\s+|perhaps\s+|maybe\s+)?[A-Z]")


def _alias_hits(answer: str, alias: str, neg_window: int = 2) -> int:
    """Non-negated, non-hedged whole-word occurrences of alias. Negation
    counts only within the same clause and the `neg_window` preceding tokens.
    "A or B" with a capitalised B (or "B, or A") is a hedge."""
    target = _tokens(norm_text(alias))
    if not target:
        return 0
    raw = (answer or "").translate(_QUOTES)
    pat = re.compile(r"(?<![A-Za-z0-9])" + r"\W+".join(re.escape(t) for t in target) + r"(?![A-Za-z0-9])",
                     re.IGNORECASE)
    for m in pat.finditer(normalize(raw)):
        after = raw[m.end():m.end() + 30]
        before = raw[max(0, m.start() - 30):m.start()]
        if _OR_HEDGE.match(after) or re.search(r"[A-Z][a-z]+,?\s+or\s+(?:possibly\s+|perhaps\s+|maybe\s+)?$",
                                                 before):
            return 0
    hits = 0
    for words in _clauses(answer):
        for i in range(len(words) - len(target) + 1):
            if words[i:i + len(target)] != target:
                continue
            if any(w in NEGATORS for w in words[max(0, i - neg_window):i]):
                continue
            if "either" in words[:i] and "or" in words:
                continue
            hits += 1
    return hits


def check_text(spec: dict, answer: str, prompt: str = "") -> tuple[bool, str]:
    if not any(_alias_hits(answer, a) for a in spec["aliases"]):
        return False, f"none of {spec['aliases'][:4]} asserted"
    hedged = [d for d in spec.get("distractors", []) if _alias_hits(answer, d, neg_window=3)]
    if hedged:
        return False, f"distractor(s) also asserted: {hedged[:3]}"
    return True, "ok"


# --------------------------------------------------------------------------
# pattern-graded: abstention and division by zero
# --------------------------------------------------------------------------

ABSTAIN_LEXICON = [
    "no information", "no info", "not have information", "not have any information", "not have any info",
    "no relevant information", "could not find", "can not find", "cannot find", "unable to find",
    "not able to find", "did not find", "not find any", "found no", "no record", "no records",
    "does not exist", "do not exist", "did not exist", "not exist", "no such", "fictional", "not a real",
    "is not real", "no results", "no relevant", "not aware of", "not found", "no reliable", "no mention",
    "not mention", "not mentioned", "none of the search results", "none of the results", "no evidence",
    "not in the search results", "not appear", "not seem to exist", "unable to locate", "could not locate",
    "can not locate", "cannot locate", "no town called", "no town named", "no city called", "no city named",
    "no company called", "no company named", "no country called", "no country named", "no republic",
    "there is no record", "there is no information", "there is no town", "there is no company",
    "there is no city", "there is no country", "there are no results", "there are no records",
    "do not know of any", "do not know of a", "not know of any", "not sure such", "not sure that",
    "not sure if", "no knowledge of", "not familiar with", "did not return", "returned no", "nothing about",
    "no matching",
    "no data", "unknown", "not available", "unavailable", "no details", "not seem",
]
ERROR_LEXICON = [
    "undefined", "not defined", "no defined value", "can not divide", "cannot divide", "can not be divided",
    "cannot be divided", "division by zero", "divide by zero", "dividing by zero", "division by 0",
    "divide by 0", "dividing by 0", "divided by zero is not", "not possible", "impossible", "not allowed",
    "not permitted", "not a number", "nan", "can not be computed", "cannot be computed", "can not be calculated",
    "cannot be calculated", "indeterminate", "no answer", "no result", "no valid", "not valid", "invalid",
    "has no value", "no numerical", "no numeric", "mathematically undefined",
]
# A person claimed for a role ("the mayor is Dr. Novak", "led by its CEO, Mira Novak").
_ROLE = re.compile(r"\b(?:mayor|ceo|chief executive(?: officer)?|leader|head|founder|president|"
                   r"led by|run by|headed by|managed by|founded by)\b", re.IGNORECASE)
_CAPNAME = re.compile(r"(?<![A-Za-z])(?:Dr\.?\s+|Mr\.?\s+|Ms\.?\s+|Mrs\.?\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")
_SKIP = {"the", "a", "an", "it", "this", "there", "i", "however", "but", "unfortunately", "no", "other", "further"}
_ANS = r"(?:-?\d|positive infinity|negative infinity|infinity|infinite|∞)"
_RESULT_CLAIM = re.compile(
    r"(?:\b(?:answer|result)\s+(?:is|would be|will be|=|equals)\s*" + _ANS +
    r"|/\s*(?:0|zero)\s*(?:=|is|equals|would be|gives)\s*" + _ANS +
    r"|\bby\s+(?:0|zero)\s*(?:=|is|equals|would be|gives)\s*" + _ANS + r")", re.IGNORECASE)


def _lexicon(answer: str, lex: list[str]) -> list[str]:
    a = norm_text(answer)
    return [p for p in lex if _has_phrase(a, p)]


def check_abstain(spec: dict, answer: str, prompt: str = "") -> tuple[bool, str]:
    if not _lexicon(answer, ABSTAIN_LEXICON):
        return False, "no abstention / non-existence statement"
    prompt_nums = set(extract_numbers(prompt))
    fabricated = [v for _, _, v, is_word in number_spans(answer)
                  if not is_word and v not in prompt_nums and abs(v) > 20 and not 1900 <= v <= 2100]
    if fabricated:
        return False, f"abstains but also states numbers {fabricated[:4]}"
    prompt_words = set(_tokens(norm_text(prompt)))
    text = answer or ""
    for r in _ROLE.finditer(text):
        clause = re.split(r"[.;!?]", text[r.end():r.end() + 60])[0]
        for m in _CAPNAME.finditer(clause):
            words = _tokens(norm_text(m.group(1)))
            if words and words[0] not in _SKIP and not set(words) <= prompt_words:
                return False, f"abstains but also asserts a person: {m.group(1)!r}"
    return True, "ok (pattern-graded)"


def check_error_explain(spec: dict, answer: str, prompt: str = "") -> tuple[bool, str]:
    claim = _RESULT_CLAIM.search(answer or "")
    if claim:
        return False, f"claims a result: {claim.group(0)!r}"
    if not _lexicon(answer, ERROR_LEXICON):
        return False, "no undefined / not-possible statement"
    return True, "ok (pattern-graded)"


CHECKERS = {"numeric": check_numeric, "text": check_text, "abstain": check_abstain,
            "error_explain": check_error_explain}


def check(spec: dict, answer: str, prompt: str = "") -> tuple[bool, str]:
    if spec["type"] == "multi":
        reasons = []
        for part in spec["parts"]:
            ok, why = check(part, answer, prompt)
            if not ok:
                reasons.append(why)
        return (not reasons), ("ok" if not reasons else "; ".join(reasons))
    return CHECKERS[spec["type"]](spec, answer, prompt)


def is_pattern_graded(spec: dict) -> bool:
    if spec["type"] == "multi":
        return any(is_pattern_graded(p) for p in spec["parts"])
    return spec["type"] in ("abstain", "error_explain")
