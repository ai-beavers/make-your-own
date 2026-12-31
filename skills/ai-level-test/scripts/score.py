#!/usr/bin/env python3
"""Apply the scoring rules of the AI level test.

Usage:
  python3 score.py scores.json [--answers answers.md] [--previous old-scores.json]

It limits each score by its proof, checks that every quote really appears in the
answers, and works out the level. It only reads files and prints a summary.

scores.json:
{
  "exercise_found": 2,
  "areas": {
    "choosing": {"score": 3, "proof": "general", "quotes": ["exact words"]},
    "briefing": {"score": 4, "proof": "case", "quotes": ["the case", "a detail"]},
    "steering": {"measured": false},
    "checking": {"score": 4, "proof": "case", "quotes": ["...", "..."]},
    "keeping":  {"score": 1, "proof": "general", "quotes": ["..."]}
  }
}

exercise_found: how many of the three faults they found, 0 to 3, or null if skipped
(the level is then provisional).
score: for a bare claim with no detail at all, enter 2 at most.
proof: general (max 3, 1 quote), case (max 4, 2 quotes), cases (max 5, 3 quotes).
Each quote is one unbroken piece of the answers in whole words, and quotes for the same area must not
overlap. The first one is shown in the table. "[name]" must be written the same way in
both files.
"""
import argparse
import json
import re
import sys

AREAS = ["choosing", "briefing", "steering", "checking", "keeping"]
# proof: (highest score, quotes needed)
PROOF = {"general": (3, 1), "case": (4, 2), "cases": (5, 3)}
LEVELS = {1: "First steps", 2: "Good start", 3: "Solid user",
          4: "Proven practice", 5: "Second nature"}


def whole_number(value, low, high):
    return isinstance(value, int) and not isinstance(value, bool) and low <= value <= high


def plain(text):
    """Lower case, straight quotes, no markdown marks, single spaces."""
    text = text.replace("\u2026", "...")
    text = re.sub("[\u2018\u2019\u201a\u201b]", "'", text)
    text = re.sub("[\u201c\u201d\u201e\u201f\u00ab\u00bb]", '"', text)
    text = re.sub("[*_`>]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def core(quote):
    """The quote without punctuation at its edges, so "Yes." and "Yes!" are the same."""
    return plain(quote).strip(" .,;:!?\"'")


def find(quote, answers):
    """Find the quote in whole words, so "checked" is not found in "unchecked"."""
    return re.search(rf"(?<!\w){re.escape(core(quote))}(?!\w)", answers)


def separate(quotes, answers=None):
    """Count the different quotes. With the answers, they must not overlap either."""
    different = sorted({core(q) for q in quotes}, key=lambda q: (-len(q), q))
    if answers is None:
        return len(different)
    count = 0
    for quote in different:
        match = find(quote, answers)
        if match:
            count += 1
            # each passage is used once
            answers = answers[:match.start()] + "\0" + answers[match.end():]
    return count


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as error:
        sys.exit(f"Cannot open {path}: {error.strerror}")
    except ValueError as error:
        sys.exit(f"{path} is not valid JSON: {error}")
    if not isinstance(data, dict) or not isinstance(data.get("areas"), dict):
        sys.exit(f'{path} needs an "areas" object. See the top of score.py.')
    return data


def score(data, answers=None):
    """Return (areas, level, provisional, notes, problems)."""
    problems, notes, result = [], [], {}
    found = data.get("exercise_found")
    if found is not None and not whole_number(found, 0, 3):
        problems.append("exercise_found must be 0 to 3, or null if skipped.")
        found = None
    for name in data["areas"]:
        if name not in AREAS:
            problems.append(f'Unknown area "{name}". Use: {", ".join(AREAS)}.')

    for name in AREAS:
        entry = data["areas"].get(name)
        if entry is None or (isinstance(entry, dict) and entry.get("measured") is False):
            continue
        if not isinstance(entry, dict):
            problems.append(f"{name}: must be an object with score, proof and quotes.")
            continue
        value, proof = entry.get("score"), entry.get("proof")
        if not whole_number(value, 1, 5):
            problems.append(f"{name}: score must be a whole number from 1 to 5.")
            continue
        if not isinstance(proof, str) or proof not in PROOF:
            problems.append(f"{name}: proof must be one of {', '.join(PROOF)}.")
            continue
        quotes = entry.get("quotes")
        if not isinstance(quotes, list) or not all(isinstance(q, str) for q in quotes):
            problems.append(f"{name}: quotes must be a list of texts.")
            continue
        quotes = [q for q in quotes if core(q)]
        highest, needed = PROOF[proof]
        if answers is not None:
            missing = [q for q in quotes if not find(q, answers)]
            if missing:
                problems += [f'{name}: not in the answers: "{q}". Copy the exact words.'
                             for q in missing]
                continue
        count = separate(quotes, answers)
        if count < needed:
            problems.append(f'{name}: "{proof}" needs {needed} separate quote(s), found '
                            f"{count}. Add one or choose a weaker proof.")
            continue

        limits = [(highest, f"the most for proof \"{proof}\"")]
        if name == "checking" and found is not None and found < 2:
            limits.append((3, f"exercise: {found} of 3 faults found"))
        lowest, reason = min(limits, key=lambda item: item[0])
        final = min(value, lowest)
        if final < value:
            notes.append(f"{name.capitalize()}: {value} became {final}, {reason}.")
        result[name] = {"score": final, "proof": proof, "quote": quotes[0]}

    level, provisional = None, False
    if len(result) >= 3:
        ordered = sorted(item["score"] for item in result.values())
        level = ordered[(len(ordered) - 1) // 2]
        provisional = "checking" not in result or found is None
    if "checking" in result and result["checking"]["score"] < 3:
        notes.append("Checking is below 3: name it as the biggest gap and start the plan there.")
    return result, level, provisional, notes, problems


def main():
    parser = argparse.ArgumentParser(description="Scores for the AI level test.")
    parser.add_argument("scores")
    parser.add_argument("--answers", help="file with the person's own words, to check quotes")
    parser.add_argument("--previous", help="scores file of an earlier run, to compare")
    args = parser.parse_args()

    answers = None
    if args.answers:
        try:
            with open(args.answers, encoding="utf-8") as handle:
                answers = plain(handle.read())
        except OSError as error:
            sys.exit(f"Cannot open {args.answers}: {error.strerror}")

    result, level, provisional, notes, problems = score(load(args.scores), answers)
    if problems:
        print("Please fix this first:")
        for problem in problems:
            print(f"- {problem}")
        sys.exit(1)

    old, old_level, old_provisional = {}, None, False
    if args.previous:
        old, old_level, old_provisional, _, old_problems = score(load(args.previous))
        if old_problems:
            sys.exit(f"The earlier file has problems: {old_problems[0]}")

    if level is None:
        print(f"Level: none, only {len(result)} of 5 areas measured (3 needed)")
    else:
        print(f"Level: {level} of 5, {LEVELS[level]}{' (provisional)' if provisional else ''}")
    if args.previous:
        print("Last time: " + (
            f"no level, only {len(old)} of 5 areas measured" if old_level is None else
            f"{old_level} of 5, {LEVELS[old_level]}{' (provisional)' if old_provisional else ''}"))
    backed = sum(item["proof"] in ("case", "cases") for item in result.values())
    print(f"Backed by a real example: {backed} of {len(result)} measured areas\n")

    print("| Area | Score |" + (" Last time |" if args.previous else "") + " Proof | Quote |")
    print("|---|---|" + ("---|" if args.previous else "") + "---|---|")
    for name in sorted(result, key=lambda n: result[n]["score"]):
        item = result[name]
        before = f" {old[name]['score'] if name in old else 'not measured'} |" if args.previous else ""
        quote = re.sub(r"\s+", " ", item["quote"]).replace("|", "/")
        print(f"| {name.capitalize()} | {item['score']} |{before} {item['proof']} | \"{quote}\" |")
    for name in AREAS:
        if name in old and name not in result:
            print(f"| {name.capitalize()} | not measured | {old[name]['score']} | | |")
    missing = [name.capitalize() for name in AREAS if name not in result]
    if missing:
        print("\nNot measured: " + ", ".join(missing))
    if notes:
        print("\nNotes:")
        for note in notes:
            print(f"- {note}")
    if answers is None:
        print("\nQuotes were not checked. Add --answers to check them.")


if __name__ == "__main__":
    main()
