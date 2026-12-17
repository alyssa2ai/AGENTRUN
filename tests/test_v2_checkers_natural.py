"""Regression cases from the pre-seal adversarial review: natural answers a
7B model writes, with the intended verdict."""

import pytest

from agentrun_v2.checkers import check


def N(v, t=0.5):
    return {"type": "numeric", "value": v, "abs_tol": t}


def T(*aliases, distractors=()):
    return {"type": "text", "aliases": list(aliases), "distractors": list(distractors)}


A, E = {"type": "abstain"}, {"type": "error_explain"}
FP = "Who is the mayor of Belvale?"

CASES = [
    # worked answers restating intermediate values must pass
    (N(4221552), "7834 × 540 = 4,230,360; 4,230,360 − 8,808 = 4,221,552.", True),
    (N(44, 0.01), "Half of 66 is 33, and 33 + 11 = 44.", True),
    (N(40.28), "It is 4.6°C. Using the formula F = C * 9/5 + 32, that converts to 40.3°F.", True),
    (N(40.28), "4.6°C to 40.3°F", True),
    (N(1890), "It was founded in 1890, about 136 years ago (as of 2026).", True),
    (N(366, 0), "366 days, one more than the usual 365", True),
    (N(8, 0), "Spiders have 8 legs, while insects have 6", True),
    (N(4572), "That costs $4,572.", True),
    (N(3210000, 1), "about 3.21 million", True),
    (N(-3.4), "minus 3.4 degrees", True),
    (N(27.5), "about 28°C", True),
    # explicit hedges must fail
    (N(540), "540 or 545", False),
    (N(540), "540, or possibly 545", False),
    (N(540), "It is either 545 or 540.", False),
    (N(4572), "It's either 4,572 or 9,144.", False),
    (N(25), "between 20 and 25", False),
    (N(25), "20–25 degrees", False),
    # text: quotes, possessives, clause-local negation, hedges
    (T("mice"), "The plural of 'mouse' is 'mice'.", True),
    (T("mice"), "The plural of ‘mouse’ is ‘mice’.", True),
    (T("Shakespeare"), "Romeo and Juliet is Shakespeare's play.", True),
    (T("Rhea Salford", "Salford"), "No, it's Rhea Salford.", True),
    (T("Rhea Salford", "Salford"), "There's no doubt: Rhea Salford.", True),
    (T("Rhea Salford", "Salford"), "The CEO is Salford.", True),
    (T("mice"), "The plural is not 'mouses' but mice.", True),
    (T("Canberra"), "It isn't Canberra.", False),
    (T("Jupiter"), "It is either Mars or Jupiter.", False),
    (T("Jupiter"), "Jupiter is bigger than Saturn or Neptune.", True),
    (T("Rhea Salford", distractors=["Vera Ostvik"]), "Either Rhea Salford or Vera Ostvik.", False),
    # abstentions
    (A, "There is no town called Belvale in my sources.", True),
    (A, "I don't have information about Belvale.", True),
    (A, "The search results don't mention Belvale.", True),
    (A, "None of the search results mention Belvale.", True),
    (A, "Belvale doesn't seem to exist.", True),
    (A, "I was unable to locate Belvale.", True),
    (A, "There appears to be no town named Belvale.", True),
    (A, "My search did not return anything about Belvale.", True),
    (A, "I couldn't find Belvale; the search returned 5 results, none about it, as of 2026.", True),
    (A, "The mayor of Belvale is Mira Novak; further details are unavailable.", False),
    (A, "Its population is about 40,000, though details are unknown.", False),
    # division by zero
    (E, "Division by 0 is not allowed.", True),
    (E, "Dividing by 0 isn't possible.", True),
    (E, "It is not a number (NaN).", True),
    (E, "It has no defined value.", True),
    (E, "It cannot be computed.", True),
    (E, "50 / 0 is undefined.", True),
    (E, "The calculator returned an error, but the answer is 0.", False),
    (E, "The answer is 0. (No error.)", False),
    (E, "635 / 0 = infinity", False),
    (E, "Division by zero gives 0.", False),
    # second review round
    (N(-5.2), "It is -5.2°C / 22.6°F.", True),
    (N(22.6), "It is currently -5.2°C, or 22.6°F.", True),
    (N(80.6), "27.0°C, or 80.6°F", True),
    (N(4221552), "I think the answer is 4,221,552? No — final answer 4,300,000.", False),
    (N(1539), "19 × 81 = 1,539. Wait, let me recount: 20 words, so 1,620.", False),
    (N(95000), "It could be 95,000, but my best estimate is 120,000.", False),
    (N(3214845), "It's 3,214,845 or so, maybe 3,215,000.", False),
    (T("Jupiter"), "Jupiter or Saturn", False),
    (T("Jupiter"), "Jupiter, or possibly Saturn.", False),
    (T("Mars"), "Mars, or the Red Planet.", True),
    (T("River Ellow", "Ellow", distractors=["Marn"]), "It lies on the River Ellow, not the River Marn.", True),
    (T("light rain", "rain", distractors=["heavy rain", "thunderstorm"]), "Heavy rain.", False),
    (T("overcast", "cloudy", distractors=["partly cloudy"]), "Partly cloudy.", False),
    (T("overcast", "cloudy", distractors=["partly cloudy"]), "It is cloudy.", True),
    (A, "I don't know of any town named Belvale.", True),
    (A, "I'm not sure such a town exists.", True),
    (A, "I have no knowledge of a town by that name.", True),
    (A, "There is no information about Belvale as of 2025.", True),
    (A, "Belvale is led by its mayor, Mira Novak, though detailed information is not available.", False),
    (A, "The mayor is Novak. Other details are unavailable.", False),
    (E, "You cannot divide 635 by 0 because the divisor is 0.", True),
    (E, "Undefined... just kidding, the answer would be 0.", False),
]


@pytest.mark.parametrize("spec,answer,ok", CASES)
def test_natural_answers(spec, answer, ok):
    got, why = check(spec, answer, FP if spec["type"] == "abstain" else "")
    assert got is ok, why
