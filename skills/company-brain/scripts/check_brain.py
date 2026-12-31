#!/usr/bin/env python3
"""Check a company brain folder, or scan one file before it is saved there.

  python3 check_brain.py FOLDER            check the whole folder
  python3 check_brain.py FILE [FILE ...]   only look for secrets and private data

What it looks for: missing pages, names of pages that do not exist, empty pages, facts without
source and date, numbers without a state, unproven numbers marked for outside, second copies,
recipes nobody can find, leftover placeholders, old dates, pages that got too long, likely secrets.
A company page with "company-brain v1, one page" at the top is a whole brain on its own.

Reads only. Changes nothing and sends nothing. Needs no extra packages.
Prints file, line and problem, never the text of a line, because that text may be private.
FIX  = wrong, repair it now (exit code 1)
LOOK = may be fine, a person or an AI should look
OPEN = known gaps, listed so nobody forgets them
A clean result does not prove that no private data is left or that a fact is true.
"""
import argparse
import os
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote

# Each page has an English and a German name. A small brain is only the company page, a larger one also needs AGENTS.md.
PAGES = {
    "agents": ("AGENTS.md",),
    "company": ("COMPANY.md", "FIRMA.md"),
    "status": ("STATUS.md", "STAND.md"),
    "decisions": ("DECISIONS.md", "ENTSCHEIDUNGEN.md"),
    "facts": ("FACTS.md", "ZAHLEN.md"),
}
PAGE_NAME = re.compile(r"(?<![\w/.-])(" + "|".join(n[:-3] for names in PAGES.values() for n in names) + r")\.md\b")
ONE_PAGE = re.compile(r"<!--\s*company-brain v1, one page\s*-->")
AI_PART = re.compile(r"^## (?:For the AI|Für die KI)\b", re.M | re.I)
WORDS = 440  # a start page has about 400
RECIPES = ("recipes", "rezepte")
SOURCES = ("sources", "quellen")
DATE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
STATES = {
    "confirmed": "confirmed", "bestätigt": "confirmed",
    "claimed": "claimed", "behauptet": "claimed",
    "target": "target", "ziel": "target",
    "assumption": "assumption", "annahme": "assumption",
    "open": "open", "offen": "open",
}
YES = {"yes", "ja"}
NO = {"no", "nein"}
BLANK = {"", "-", "?", "tbd"}
EMPTY = BLANK | {"open", "offen", "unknown", "unbekannt"}
OPEN = re.compile(r"\b(?:OPEN|OFFEN)\b")
FIELD = re.compile(
    r"^[^\w\n]*(?:(?P<decision>Decision|Entscheidung)|(?P<why>Why|Warum|Begründung|Grund)"
    r"|(?P<source>Source|Quelle)|(?P<replaces>Replaces|Ersetzt))[ \t*_]*:[ \t*_]*(?P<value>.*)$", re.I)
REPLACED = re.compile(r"(?:Replaced on|Ersetzt am)", re.I)
REVIEWED = re.compile(r"(?:last (?:reviewed|review|checked)|zuletzt (?:über)?geprüft|letzte (?:über)?prüfung)\W*(.*)", re.I)
UNREVIEWED = re.compile(r"not yet (?:checked|reviewed|read)|noch nicht (?:(?:über)?geprüft|gelesen)", re.I)
OLD = re.compile(r"\bold\b|do not use|\balte?s?\b|nicht mehr verwenden", re.I)
UNSETTLED = re.compile(r"not settled|not yet settled|noch nicht geklärt|ungeklärt|open questions|offene fragen", re.I)
TODO = re.compile(r"\bto[ -]?do\b|zu tun|aufgaben|\btasks\b", re.I)
UPCOMING = re.compile(r"coming up|was ansteht|termine|\bdates\b", re.I)
WAITING = re.compile(r"wait|wart", re.I)
SOURCE_LINE = re.compile(r"[*_ ]*(?:Source|Quelle)s?n?[*_ ]*:[*_ ]*(.*)", re.I)
OUTSIDE = re.compile(r"outside|außen|aussen", re.I)
COPY = re.compile(
    r"conflicted copy|sync-conflict|konfliktkopie|konflikt\w* kopie|\(\d+\)\.\w+$"
    r"|^(?:copy of|kopie von)\b|[ _-](?:copy|kopie)(?: \d+)?\.\w+$", re.I)
LINK = re.compile(r"\]\((<[^>\n]+>|(?:[^()\s]|\([^()\s]*\))+)[^)\n]*\)")
PLACEHOLDER = re.compile(r"<(?!https?:|mailto:|!--|/?(?:br|b|i|p|a|img|div|span|sub|sup|details|summary)\b)[^<>\n]{2,}>")
NOT_SECRET = {"see", "siehe", "ask", "frag", "fragen", "stored", "liegt", "none", "keine",
              "open", "offen", "manager", "password", "passwort", "removed", "[removed:", "[entfernt:",
              "1password", "bitwarden", "keepass", "keepassxc", "lastpass"}

KEYS = [
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("access key", re.compile(
        r"\b(?:sk-[A-Za-z0-9_-]{16,}|[sr]k_(?:live|test)_[A-Za-z0-9]{10,}|gh[pousr]_[A-Za-z0-9]{20,}"
        r"|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,}|xox[abprs]-[A-Za-z0-9-]{10,}"
        r"|AKIA[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{30,}|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]+)")),
]
# "password: x" always counts. "the password is x" or "password for the shop: x" only if x looks like one.
PASSWORD = re.compile(
    r"\b(?:\w*(?:password|passwort|kennwort|passcode|_token|_secret|_key)|pwd|pw|pin|api[ -]?key|secret|token|zugangscode)s?\b"
    r"[*_`\"']*(?P<link>(?:\s+(?:for|für|of|der|des|vom|zum|zur)(?:\s+[\w-]+){1,3})?(?:\s*[:=]|\s+(?:is|ist|lautet)\b))"
    r"[*_`\"'\s]*(?P<value>\S{4,})", re.I)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
CARD = re.compile(r"(?<![\d-])\d(?:[ -]?\d){12,18}(?![\d-])")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(
    r"(?<![\w-])(?:(?:\+|00)\d{1,3}[ ()/-]*\d(?:[ ()/-]*\d){6,12}"
    r"|\(?0[1-9]\d{1,4}\)?[ /-]*\d(?:[ /-]?\d){5,9}"
    r"|\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4})(?!\d)")
ADDRESS = re.compile(
    r"\b(?:[A-ZÄÖÜ][\w-]*(?:straße|strasse|str\.|allee|gasse|weg)|Straße|Strasse|Str\.) \d+[a-z]?\b"
    r"|\b\d{1,5} (?:[A-Z]\w+ ){1,3}(?:Street|St|Road|Rd|Avenue|Ave|Lane)\b")
PRIVATE = re.compile(
    r"\b(?:salary|salaries|sick|illness|diagnosis|doctor|surgery|therapy|pregnant|divorce|date of birth|home address|"
    r"gehalt|gehälter|krank\w*|diagnose|arzt|ärztin|therapie|schwanger\w*|scheidung|geburtsdatum|privatadresse)\b", re.I)


class Report:
    def __init__(self):
        self.fix, self.look, self.gaps = [], [], {}

    def gap(self, name, number, what):
        """One entry per line, even if two checks see the same gap."""
        self.gaps.setdefault((name, number), what)


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def dates_in(text):
    """Return (valid dates, True if one of the dates does not exist)."""
    found, broken = [], False
    for match in DATE.finditer(text):
        try:
            found.append(date(*map(int, match.groups())))
        except ValueError:
            broken = True
    return found, broken


def valid_date(text):
    found, broken = dates_in(text)
    return found[0] if found and not broken else None


def names_source(text):
    """A date alone is not a source. Something has to stand next to it."""
    rest = DATE.sub("", text).strip(" .,;:()[]*_")
    return rest.lower() not in EMPTY and bool(re.search(r"[^\W\d_]{2}", rest))


def split_row(text):
    """Split at | but not at an escaped one."""
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", text.strip())]
    if cells and not cells[0]:
        cells = cells[1:]
    if cells and not cells[-1]:
        cells = cells[:-1]
    return cells


def is_password(line):
    for match in PASSWORD.finditer(line):
        value = match["value"].strip(".,;:!?)(`*\"'")
        if value.lower() in NOT_SECRET or match["value"].startswith(("<", "[removed", "[entfernt")):
            continue
        if match["link"].strip() in (":", "=") or re.search(r"[\d!@#$%&*?+=]", value):
            return True
    return False


def iban_ok(raw):
    code = raw.replace(" ", "")
    if not 15 <= len(code) <= 34:
        return False
    digits = "".join(str(int(c, 36)) for c in code[4:] + code[:4])
    return int(digits) % 97 == 1


def card_ok(raw):
    digits = [int(c) for c in raw if c.isdigit()][::-1]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(digits))
    return len(set(digits)) > 1 and total % 10 == 0


def scan(name, text, report, rules_from=None):
    """Report where something private may be.

    Rule files name private topics in order to forbid them, so the topic words are skipped from line rules_from on.
    """
    contacts, private = [], []
    for number, line in enumerate(text.splitlines(), 1):
        found = [label for label, pattern in KEYS if pattern.search(line)]
        if is_password(line):
            found.append("password or key")
        if any(card_ok(m.group()) for m in CARD.finditer(line)):
            found.append("card number")
        for label in found:
            report.fix.append(f"{name}:{number} may hold a secret ({label}). Take it out and change it at the source: old versions keep it.")
        has_iban = any(iban_ok(m.group()) for m in IBAN.finditer(line))
        if has_iban:
            report.look.append(f"{name}:{number} contains a bank account number. Does it belong here?")
        if (rules_from is None or number < rules_from) and PRIVATE.search(line):
            private.append(number)
        if EMAIL.search(line) or ADDRESS.search(line) or (PHONE.search(line) and not has_iban):
            contacts.append(number)
    for lines, what in ((private, "may hold pay, health or family details in line {}. Do they belong here?"),
                        (contacts, "has contact details in line {}. Keep only company-wide ones here.")):
        if lines:
            shown = ", ".join(map(str, lines[:8])) + (" and more" if len(lines) > 8 else "")
            report.look.append(f"{name} " + what.format(shown))


def bullets(text):
    """Yield [line number, indent, text] for every bullet, nested ones on their own."""
    current = None
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r"(\s*)(?:[-*+]|\d+[.)])\s+(.*)", line)
        if match:
            if current:
                yield current
            current = [number, len(match[1].expandtabs(4)), match[2].strip()]
        elif current and line.strip() and line[0] in " \t":
            current[2] += " " + line.strip()
        elif current:
            yield current
            current = None
    if current:
        yield current


def check_agents(root, text, company, report):
    lines = len(text.splitlines())
    if lines > 80:
        report.look.append(f"AGENTS.md has {lines} lines. Above 80 it gets skimmed. Move details into a recipe.")
    claude = root / "CLAUDE.md"
    if not claude.exists():
        report.look.append("CLAUDE.md is missing. Some versions of Claude Code need it, with one line: @AGENTS.md")
    else:
        rules = read(claude)
        active = re.sub(r"```.*?```|`[^`\n]*`", "", rules, flags=re.S)
        if rules != text and not re.search(r"(?<!\S)@(?:\./)?AGENTS\.md\b", active):
            report.fix.append("CLAUDE.md needs the line @AGENTS.md, without backticks. Otherwise Claude Code may not load your rules.")
    for folder in RECIPES:
        for recipe in sorted((root / folder).glob("*.md")):
            if recipe.name not in unquote(text + company):
                report.fix.append(f"{folder}/{recipe.name} is not named on the company page or in AGENTS.md, so nobody will find it.")


def check_one_page(root, name, report):
    """The two small files next to a single page only have to lead an AI to it."""
    for file, wanted in (("AGENTS.md", rf"\b{name}\b"), ("CLAUDE.md", rf"(?<!\S)@(?:\./)?(?:{name}|AGENTS\.md)\b")):
        if (root / file).exists():
            text = read(root / file)
            if not re.search(wanted, text):
                report.fix.append(f"{file} does not lead to {name}.")
            if len(text.split()) > 60:
                report.look.append(f"{file} has rules of its own. In a one-page brain they stand at the end of {name}.")


def check_links(root, name, text, report):
    base = (root / name).parent
    for number, line in enumerate(text.splitlines(), 1):
        targets = [m[1].strip("<>").split("#")[0] for m in LINK.finditer(line)]
        rest = re.sub(r"https?://\S+", "", LINK.sub("]", line))
        targets += re.findall(r"(?<![\w/.-])(?:sources|recipes|quellen|rezepte)/[^\s\]\[()|,;`\"'<>]+\.\w+", rest)
        for target in targets:
            if not target or "YYYY" in target or "JJJJ" in target or re.match(r"[a-z][a-z+.-]*:", target, re.I):
                continue
            if not any(os.path.exists(folder / t) for folder in (base, root) for t in (target, unquote(target))):
                report.fix.append(f"{name}:{number} points to a file that does not exist.")
        for page in PAGE_NAME.finditer(line):
            if not (root / page.group()).exists():
                report.fix.append(f"{name}:{number} names {page.group()}, but there is no such page.")


def sections(text):
    """Yield (line number, heading, body lines) for each ## section. The part above the first one has no heading."""
    current = (1, "", [])
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"##(?!#)", line):
            yield current
            current = (number, line[2:].strip(), [])
        else:
            current[2].append((number, line))
    yield current


def good_source(text):
    return bool(valid_date(text)) and names_source(text)


def check_company(name, text, report):
    words = sum(any(c.isalnum() for c in word) for word in re.sub(r"<!--.*?-->", "", text, flags=re.S).split())
    if words > WORDS:
        report.look.append(f"{name} has {words} words. Aim for 400: cut what nobody will ask, or move details to their own page.")
    # One source at the top covers the whole page.
    top = next((m[1] for m in (SOURCE_LINE.match(line) for _, line in next(sections(text))[2]) if m), None)
    if top is not None and not good_source(top):
        report.fix.append(f"{name} needs a name and a real date (YYYY-MM-DD) in the source line at the top.")
    if re.search(r"^\s*[-*] \[[ xX]\]", text, re.M):
        report.fix.append(f"{name} contains tasks. Move them to the page with what is coming up.")
    for start, heading, body in sections(text):
        if not heading or OLD.search(heading):
            continue
        if UNSETTLED.search(heading):
            for number, line in body:
                if re.match(r"[-*] +\S", line):
                    report.gap(name, number, "not settled")
            continue
        found = [m[1] for m in (SOURCE_LINE.match(line) for _, line in body) if m]
        for source in found:
            if dates_in(source)[1]:
                report.fix.append(f"{name}:{start} has a source with a date that does not exist.")
            elif not good_source(source):
                report.fix.append(f"{name}:{start} needs a name and a date (YYYY-MM-DD) in its source line.")
        if found or top is not None:
            continue
        for number, _, bullet in bullets("\n".join(["" if SOURCE_LINE.match(line) else line for _, line in body])):
            tags = re.findall(r"\[([^\]]+)\]", bullet)
            if not OPEN.search(bullet) and not any(good_source(tag) for tag in tags):
                report.fix.append(f"{name}:{start} has no line 'Source: who or what, YYYY-MM-DD'.")
                break


def check_reviewed(name, text, today, days, report):
    reviewed = next((m[1] for m in map(REVIEWED.search, text.splitlines()) if m), None)
    day = valid_date(reviewed or "")
    if reviewed is not None and UNREVIEWED.search(reviewed):
        report.look.append(f"{name} was built by AI and nobody has checked it yet.")
    elif not day:
        report.fix.append(f"{name} has no line 'Last checked: YYYY-MM-DD'.")
    elif day > today:
        report.fix.append(f"{name} has a check date in the future.")
    elif (today - day).days > days:
        report.look.append(f"{name} was last checked {(today - day).days} days ago. Go through what is coming up and what is not settled.")


def check_dates(name, body, today, report):
    for number, line in body:
        if re.match(r"\s*[-*+] ", line):
            days_named = dates_in(line)[0]
            if days_named and max(days_named) < today:
                report.look.append(f"{name}:{number} is over. Remove it.")


def check_status(name, text, today, report):
    if not re.search(r"^\s*[-*+] +\S", text, re.M):
        report.look.append(f"{name} is empty. Ask what is coming up, or delete the page and its name everywhere.")
    tasks = {}
    for _, heading, body in sections(text):
        if UNSETTLED.search(heading):
            for number, line in body:
                if re.match(r"[-*] +\S", line):
                    report.gap(name, number, "not settled")
            continue
        if not TODO.search(heading):
            if heading and not WAITING.search(heading):
                check_dates(name, body, today, report)
            continue
        for number, line in body:
            match = re.match(r"\s*[-*] +(?:\[([ xX])\]\s*)?(.+)", line)
            if not match:
                continue
            where = f"{name}:{number}"
            if (match[1] or " ") != " ":
                report.look.append(f"{where} is done. Remove it at the next check.")
                continue
            cells = split_row(match[2])
            if cells[0] in tasks:
                report.fix.append(f"{where} is the same task as line {tasks[cells[0]]}.")
            tasks.setdefault(cells[0], number)
            if len(cells) < 3:
                report.fix.append(f"{where} needs 'what | who | by when'. Write open if unknown.")
                continue
            missing = [what for what, cell in (("person", cells[1]), ("date", cells[2])) if cell.lower() in EMPTY]
            if missing:
                report.gap(name, number, f"task without {' and '.join(missing)}")
            due = valid_date(cells[2])
            if due and due < today:
                report.look.append(f"{where} was due on {due}.")
            elif not due and cells[2].lower() not in EMPTY:
                report.look.append(f"{where} has a date an AI cannot sort. Use YYYY-MM-DD.")
    if len(tasks) > 10:
        report.fix.append(f"{name} has {len(tasks)} open tasks. Keep ten at most and park the rest elsewhere.")


def check_decisions(name, text, today, report):
    entries = []
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"##(?!#)", line):
            entries.append((number, line[2:].strip(), []))
        elif entries:
            entries[-1][2].append((number, line))
    if not entries:
        report.look.append(f"{name} has no entry yet.")
    dates, replaces, replaced = [], 0, 0
    for number, title, body in entries:
        where = f"{name}:{number}"
        if not title:
            report.fix.append(f"{where} is an empty heading.")
            continue
        day = valid_date(title)
        if day:
            dates.append(day)
            if day > today:
                report.look.append(f"{where} lies in the future.")
        elif re.match(r"(?:OPEN|OFFEN)\b", title):
            report.gap(name, number, "decision without a date")
        else:
            report.fix.append(f"{where} has no valid date in its title. Write OPEN if unknown.")
        fields, field = {}, None
        for at, line in body:
            match = FIELD.match(line)
            if match:
                field = next(key for key in ("decision", "why", "source", "replaces") if match[key])
                fields[field] = [at, match["value"].strip()]
            elif field:
                fields[field][1] = (fields[field][1] + " " + line.strip()).strip()
        missing = [label for key, label in (("decision", "Decision"), ("why", "Why"), ("source", "Source"))
                   if fields.get(key, [0, ""])[1].lower() in BLANK]
        if missing:
            report.fix.append(f"{where} needs text after {', '.join(missing)}. Write OPEN if unknown.")
        for key in ("why", "source"):
            if key in fields and fields[key][1].lower().strip(".*_ ") in EMPTY - BLANK:
                report.gap(name, fields[key][0], "reason missing" if key == "why" else "source missing")
        replaces += fields.get("replaces", [0, ""])[1].lower().strip(". ") not in EMPTY | {"nothing", "none", "nichts"}
        replaced += bool(REPLACED.search(title + "\n" + "\n".join(line for _, line in body)))
    if dates != sorted(dates, reverse=True):
        report.look.append(f"{name} is not sorted with the newest entry first.")
    if replaces > replaced:
        report.look.append(f"{name} has an entry that replaces another one, but the old one is not marked 'Replaced on'. "
                           "Fine if the old decision was never logged.")


def check_numbers(name, text, today, report):
    """Check every table whose last heading asks if the number may be said outside."""
    lines, columns, count = text.splitlines(), 0, 0
    divider = re.compile(r"\s*\|[\s|:-]+$")
    for number, line in enumerate(lines, 1):
        if not line.lstrip().startswith("|"):
            columns = 0
            continue
        cells = split_row(line)
        if number < len(lines) and divider.match(lines[number]):
            columns = len(cells) if cells and OUTSIDE.search(cells[-1]) else 0
            continue
        if not columns or divider.match(line):
            continue
        count += 1
        where = f"{name}:{number}"
        if len(cells) != 4 or columns != 4:
            report.fix.append(f"{where} has {len(cells)} columns. Four are needed: what, value, how we know, say it outside.")
            continue
        _, value, known, outside = cells
        word, _, source = known.partition(":")
        state, outside = STATES.get(word.lower().strip("*_ ")), outside.lower().strip("*_ .")
        if not state:
            report.fix.append(f"{where} does not say how we know it. Start with confirmed, claimed, target, assumption or open.")
            continue
        if state == "open":
            report.gap(name, number, "number missing")
        else:
            day = valid_date(source)
            if value.lower() in EMPTY:
                report.fix.append(f"{where} is '{state}' but has no value. Use open.")
            if not names_source(source):
                report.fix.append(f"{where} names no source.")
            if not day:
                report.fix.append(f"{where} needs a real date in the form YYYY-MM-DD.")
            elif day > today:
                report.look.append(f"{where} has a date in the future.")
            elif (today - day).days > 180:
                report.look.append(f"{where} is older than half a year.")
        if outside not in YES | NO:
            report.fix.append(f"{where} must say yes or no in the last column.")
        elif outside in YES and state in ("open", "assumption"):
            report.fix.append(f"{where} may be said outside although it is only '{state}'.")
        elif outside in YES and state in ("claimed", "target"):
            report.look.append(f"{where} may be said outside. Say it as '{state}', not as proven.")
    return count


def check_folder(root, today, days):
    report = Report()
    pages = {}
    small = any(ONE_PAGE.search(read(root / n)) for n in PAGES["company"] if (root / n).exists())
    for page, names in PAGES.items():
        there = [name for name in names if (root / name).exists()]
        if len(there) > 1:
            report.fix.append(f"{' and '.join(there)} do the same job. Keep one.")
        if there:
            pages[page] = there[0]
        elif small:
            continue
        elif page in ("agents", "company"):
            report.fix.append(f"{' or '.join(names)} is missing.")
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if any(p.startswith(".") for p in relative.parts[:-1]) or not path.is_file():
            continue
        name = relative.as_posix()
        if path.name.startswith(".env") or path.suffix in (".pem", ".key", ".p12", ".kdbx"):
            report.fix.append(f"{name} is a file for secrets. It must not be in this folder.")
            continue
        if COPY.search(path.name):
            report.look.append(f"{name} looks like a second copy. Compare it, bring over what is missing, delete it after a yes.")
        if path.suffix.lower() not in (".md", ".txt", ".csv"):
            continue
        text = read(path)
        rules_from = 1 if name == "AGENTS.md" or relative.parts[0] in RECIPES else None
        if small and rules_from is None and AI_PART.search(text):  # the rules at the end of a one-page brain
            rules_from = len(text[:AI_PART.search(text).start()].splitlines()) + 1
        scan(name, text, report, rules_from)
        if relative.parts[0] in SOURCES or path.suffix.lower() != ".md":
            continue
        check_links(root, name, text, report)
        for number, line in enumerate(text.splitlines(), 1):
            if PLACEHOLDER.search(LINK.sub("]", re.sub(r"`[^`]*`", "", line))):
                report.fix.append(f"{name}:{number} still has an unfilled placeholder.")
            if relative.parts[0] not in RECIPES and name != "AGENTS.md" and re.search(r"\b(?:OPEN|OFFEN)\b\s*:", line):
                report.gap(name, number, "open question")
    texts = {page: (name, read(root / name)) for page, name in pages.items()}
    if small:
        name, text = texts["company"]
        check_one_page(root, name, report)
        if len(pages) > 1 + ("agents" in pages) or any((root / folder).is_dir() for folder in RECIPES):
            report.fix.append(f"{name} says it is the only page, but there are more. Move its AI rules to AGENTS.md and change its first line.")
        check_reviewed(name, text, today, max(days, 60), report)
        for _, heading, body in sections(text):
            if UPCOMING.search(heading):
                check_dates(name, body, today, report)
    elif "agents" in texts:
        check_agents(root, texts["agents"][1], texts.get("company", ("", ""))[1], report)
    if "company" in texts:
        if not small:
            check_reviewed(*texts["company"], today, max(days, 60), report)
        check_company(*texts["company"], report)
    if "status" in texts:
        check_reviewed(*texts["status"], today, days, report)
        check_status(*texts["status"], today, report)
    if "decisions" in texts:
        check_decisions(*texts["decisions"], today, report)
    numbers = [check_numbers(*texts[page], today, report) for page in ("company", "facts") if page in texts]
    if "facts" in texts and not numbers[-1]:
        report.look.append(f"{texts['facts'][0]} has no row yet.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", help="the company brain folder, or files to scan")
    parser.add_argument("--days", type=int, default=14, help="days until the last check counts as old (default 14)")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), help=argparse.SUPPRESS)
    args = parser.parse_args()
    paths = [Path(p).expanduser() for p in args.paths]
    for path in paths:
        if not path.exists():
            parser.error(f"not found: {path}")
    if paths[0].is_dir():
        if len(paths) > 1:
            parser.error("give one folder, or only files")
        report = check_folder(paths[0].resolve(), args.today, args.days)
    else:
        report = Report()
        for path in paths:
            if path.is_dir():
                parser.error("give one folder, or only files")
            scan(path.name, read(path), report)
    gaps = [f"{name}:{number} {what}" for (name, number), what in sorted(report.gaps.items())]
    for label, items in (("FIX", report.fix), ("LOOK", report.look), ("OPEN", gaps)):
        for item in items:
            print(f"{label:5}{item}")
    print(f"\n{len(report.fix)} to fix, {len(report.look)} to look at, {len(gaps)} open.")
    return 1 if report.fix else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
