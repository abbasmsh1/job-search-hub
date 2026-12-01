"""Hard pre-apply screen: the job-apply seniority and French-fluency rules as code, not prompt text.

Usage: python3 -I screen.py --title "<job title>" --in jd.txt
Prints "SKIP: <reason>" (exit 1) or "OK" (exit 0). Rules (from the user, 2026-11-30):
  - skip titles Senior/Sénior/Lead/Staff/Principal/Head
  - skip postings whose stated minimum experience is 4+ years (a range uses its lower bound: "3-5 ans" passes)
  - skip postings requiring fluent/native/bilingual French or C1+ (French as a plus, B1/B2 passes)
ponytail: regex over posting text, no NLP; a miss only costs one wasted application, a false skip is logged
as Skipped so it can be reviewed. Swap for an LLM check if the false-skip list in the tracker grows.
"""
import argparse
import re
import sys

TITLE = re.compile(r"\b(senior|sénior|lead|staff|principal|head of|head)\b", re.I)
YEARS = re.compile(
    r"(?:(?P<lo>\d{1,2})\s*(?:-|–|to|à|a|et)\s*(?P<hi>\d{1,2})|(?P<one>\d{1,2}))\s*\+?\s*"
    r"(?:years?|yrs?|ans|an|années)\b", re.I)
EXP = re.compile(r"experience|expérience|experiencia", re.I)
FLUENT = r"(?:courante?|fluent|natif|native|bilingue|bilingual|langue maternelle|mother tongue|c1|c2|parfaite?|maîtrise)"
FR = re.compile(
    rf"(?:fran[cç]ais|french)[^.\n]{{0,40}}?{FLUENT}|{FLUENT}[^.\n]{{0,40}}?(?:fran[cç]ais|french)", re.I)
PLUS = re.compile(r"\b(plus|atout|bonus|nice to have|appreciated|apprécié|souhaité)\b|english (?:or|and/or) french|(?:anglais|english) ou (?:fran[cç]ais|french)|either english|one of the working languages", re.I)


def min_years(text):
    """Largest stated minimum experience (years) within a sentence that talks about experience."""
    best = 0
    for sent in re.split(r"(?<=[.!?])\s|\n", text):
        if not EXP.search(sent):
            continue
        for m in YEARS.finditer(sent):
            n = int(m.group("one") if m.group("lo") is None else m.group("lo"))
            if n <= 15:  # ignore "20 ans d'existence" style company facts
                best = max(best, n)
    return best


def french_required(text):
    for sent in re.split(r"(?<=[.!?])\s|\n", text):
        if FR.search(sent) and not PLUS.search(sent):
            return sent.strip()[:120]
    return None


def check(title, text):
    if TITLE.search(title or ""):
        return f"too senior: title '{title}'"
    y = min_years(text)
    if y >= 4:
        return f"too senior: posting asks {y}+ years"
    s = french_required(text)
    if s:
        return f"French fluency required: '{s}'"
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="")
    ap.add_argument("--in", dest="inp")
    a = ap.parse_args()
    if a.inp:
        r = check(a.title, open(a.inp, errors="replace").read())
        print(f"SKIP: {r}" if r else "OK")
        sys.exit(1 if r else 0)
    assert check("Senior ML Engineer", "") and not check("ML Engineer", "Good Python.")
    assert "5+" in check("AI Engineer", "Vous justifiez de 5 ans d'expérience en data.")
    assert "4+" in check("AI Engineer", "Minimum 4 years of experience with LLMs.")
    assert not check("AI Engineer", "Nous cherchons 2-3 ans d'expérience. Company founded 20 ans ago.")
    assert not check("AI Engineer", "3-5 ans d'expérience.")  # lower bound 3 passes
    assert check("AI Engineer", "Français courant exigé.")
    assert check("AI Engineer", "Excellent level of English and native French required")
    assert not check("AI Engineer", "Le français est un atout.")
    assert not check("AI Engineer", "Fluent in English or French (UN working languages).")
    assert not check("AI Engineer", "English working language. French B1 appreciated.")
    print("screen: OK")
