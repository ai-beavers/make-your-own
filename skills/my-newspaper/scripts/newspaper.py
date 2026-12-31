#!/usr/bin/env python3
"""Check and print a one-page newspaper. Python 3.8+, standard library only.

  newspaper.py new   FOLDER [--paper a4|letter] [--type normal|large] [--look loud|calm] [--lang en]
                            [--min PT] [--for self|gift] [--strip MM]
                                 creates the issue and prints the word plan
  newspaper.py check FOLDER      text against claims.json, fills source lines and list
  newspaper.py links FOLDER      opens every printed link again, looks for the passage,
                                 saves the result in links.json
  newspaper.py pdf   FOLDER [--back] [the options of "new" except --paper and --lang]
                                 check, measure, print to PDF, take pictures. Options change page.html
  --min    smallest type the reader can read, for example 16. Holds for source lines, the list on the back and the note too
  --for    gift: colour, pattern band, plain source lines. Labels are only in the source list for the giver
  --strip  empty space at the bottom for writing by hand, for example 40
  --back   prints the source list on the back of the same sheet

FOLDER holds page.html and claims.json. "pdf" writes page.pdf (one page) and sources.pdf only when
the text, every link and the layout pass, and puts a copy named after the paper next to the folder
"issues". Otherwise it writes page-draft.pdf. A link the script cannot confirm passes once its
source in claims.json has "by_eye": "date you read the page". A changed link or passage needs a new reading.
Exit codes: 0 fine, 1 problems to fix, 2 wrong use, 3 text is fine but no browser could measure the page.
"""
import argparse
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "page.html"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK = {"p", "li", "div", "h1", "h2", "h3", "td", "th", "tr", "ul", "ol", "table", "article", "br"}
PRINTABLE = {"confirmed", "single", "own"}
EMPTY_CLAIMS = {"sources": {}, "claims": []}
# Unit symbols that belong to a number. Units written as words are left to the reader.
UNIT = r"(?:[km]?m[23]|[kcm]?m|mi|ft|[km]?g|t|lbs?|oz|[mcd]?l|ha|h|min|m?s|mph|[kmgt]?wh?|[kmg]?hz|[kmgt]b|kcal|kj)"
# A letter or digit, except in scripts that put no spaces between words (Thai, Chinese, Japanese).
LETTER = r"[^\W\u0e00-\u0eff\u3000-\u9fff]"
TRACKING = re.compile(r"utm_|(?:fbclid|gclid|msclkid|igshid|mc_cid|mc_eid)$", re.I)
# Words per slot, measured at the upper end in both looks and paper sizes. The same table is in references/writing.md.
WORDS = {
    "normal": {"headline": (3, 9), "standfirst": (12, 18), "lead": (110, 135), "short headline": (2, 7), "short": (36, 44), "box": (24, 34), "light": (26, 36), "note": (0, 34)},
    "large": {"headline": (3, 8), "lead": (85, 105), "short headline": (2, 7), "short": (45, 55), "box": (30, 40), "light": (32, 42), "note": (0, 24)},
}
# For languages with long words, such as German.
SHORTER = .85
PLANNED_SIZE = {"normal": 10, "large": 13.5}   # the word plan still fits at this type size
SHOWN = 3   # outlets in a source line, one less on a gift. The list has all of them
LONG_WORDS = ("de", "nl", "sv", "da", "no", "nb", "nn", "fi", "et", "hu", "pl", "cs", "sk", "ru", "uk", "el", "tr", "lt", "lv")
GERMAN = {
    "data-labels": "Quellen|Eine Quelle|Je Angabe eine Quelle|Teils nur eine Quelle|Diese Angaben stehen nur in einer Quelle",
    "data-bar": "Passt auf eine Seite|Zu lang f\u00fcr eine Seite, bitte k\u00fcrzen|Etwas ist zu breit, such ein langes Wort|Drucken|Andere Aufmachung|"
                "Mit 100 % drucken, ohne Kopf- und Fu\u00dfzeilen. Die Vorschau muss 1 Seite zeigen.",
}

# ---------- reading ----------

def ids_in(value):
    return [x for x in re.split(r"[\s,]+", value.strip()) if x]


class Page(HTMLParser):
    """Collects the text of each <article>, its source line, the text outside, and word counts per slot."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.articles, self.slots, self.remote, self.outside = [], [], [], [], ""

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        cls = a.get("class", "").split()
        if tag == "article":
            self.articles.append({"ids": ids_in(a.get("data-claims", "")), "text": "", "title": "", "refs": ""})
        if tag in ("img", "script", "link", "iframe") and re.match(r"(https?:)?//", a.get("src", a.get("href", ""))):
            self.remote.append(a.get("src", a.get("href", "")))
        if tag in VOID:
            self._add(" ")
            return
        slot = None
        if "data-slot" in a:
            slot = {"name": a["data-slot"], "text": "", "article": len(self.articles) - 1 if self._in("article") else -1}
            self.slots.append(slot)
        self.stack.append({"tag": tag, "cls": cls, "id": a.get("id"), "slot": slot})

    def handle_endtag(self, tag):
        if tag in BLOCK:
            self._add("\n")
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        self._add(data)

    def _in(self, tag):
        return any(s["tag"] == tag for s in self.stack)

    def _add(self, data):
        if self._in("article") and any("src" in s["cls"] for s in self.stack):
            self.articles[-1]["refs"] += data
        if any({"src", "source-list", "one-source"} & set(s["cls"]) or s["id"] == "fit" or s["tag"] in ("script", "style", "title") for s in self.stack):
            return
        for s in self.stack:
            if s["slot"] is not None:
                s["slot"]["text"] += data
        if self._in("article"):
            self.articles[-1]["text"] += data
            if self._in("h2") or self._in("h3"):
                self.articles[-1]["title"] += data
        else:
            self.outside += data


def norm(text):
    """Same words, whatever the quote marks, dashes, spaces or letter case."""
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "").replace("\u200b", "")
    text = re.sub(r"[\u2018\u2019\u201a\u201b\u2032`]", "'", text)
    text = re.sub(r"[\u201c\u201d\u201e\u201f\u00ab\u00bb]", '"', text)
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def numbers(text):
    """Every number with its sign and its percent, currency or unit symbol: "-12%", "40", "$5", "12km"."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"\u2212\s+(?=[\d$\u20ac\u00a3])", "-", text)   # a real minus sign, not a dash between words
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    found = set()
    for m in re.finditer(r"((?<![^\s(\[\"'])[+-])?(?:([$\u20ac\u00a3])\s?)?(\d[\d.,:]*)"
                         r"(?:\s?(%|per ?cent\b|prozent\b|[$\u20ac\u00a3])|(?<=\d)[\s-]?((?:\u00b0(?:\s?[cf])?|" + UNIT + "(?:/" + UNIT + r")?)(?![\w'\u2019])))?", text, flags=re.I):
        sign, before, number, after, unit = (g or "" for g in m.groups())
        found.add(sign + before + number.rstrip(".,:") + (after if after in ("", "$", "\u20ac", "\u00a3") else "%") + re.sub(r"\s", "", unit).lower())
    return found


def bare(text):
    """The numbers alone, so that 1,200 and 1.200 km are the same."""
    return {re.sub(r"\D", "", n) for n in re.findall(r"\d[\d.,:]*", unicodedata.normalize("NFKC", text))}


def on_page(passage, text):
    """Is the passage there in whole words? "2 km" is not in "12 km" or in "1.2 km"."""
    return re.search(r"(?<!%s(?=%s))(?<!\d[.,](?=\d))%s(?!(?<=%s)%s)(?!(?<=\d)[.,]\d)"
                     % (LETTER, LETTER, re.escape(norm(passage)), LETTER, LETTER), text)


def quotes(text):
    found = re.findall(r"[\u201c\u201e\u00ab\u00bb\"]([^\u201c\u201d\u201e\u00ab\u00bb\"]+)[\u201c\u201d\u00ab\u00bb\"]", text)
    # Single quote marks. An apostrophe inside a word neither opens nor closes a quote.
    for opening, closing in (("\u2018", "\u2019"), ("\u201a", "\u2018"), ("\u2039", "\u203a"), ("\u203a", "\u2039"), ("'", "'")):
        found += re.findall(r"(?<!\w)%s((?:(?!%s(?!\w))[^\n])+)%s(?!\w)" % (opening, closing, closing), text)
    return [q.strip() for q in found if len(q.split()) >= 3]


def attr(text, name, default=""):
    """An attribute of the <html> tag."""
    m = re.search(r'<html\b[^>]*?\b%s="([^"]*)"' % name, text, flags=re.S)
    return html.unescape(m.group(1)) if m else default


def set_attr(text, name, value):
    value = html.escape(value, quote=True)
    text, n = re.subn(r'(<html\b[^>]*?\b%s=")[^"]*' % name, lambda m: m.group(1) + value, text, count=1, flags=re.S)
    return text if n else re.sub(r"<html(?=\s)", lambda m: '<html %s="%s"' % (name, value), text, count=1)


def host(url):
    h = (urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def same_page(url):
    """What identifies a page, without tracking marks such as utm_source."""
    u = urlsplit(url)
    return host(url), u.path.rstrip("/"), sorted(q for q in parse_qsl(u.query, keep_blank_values=True) if not TRACKING.match(q[0]))


def parts_of(claim):
    """The sources a claim rests on. A second source left over on a "single" claim does not count."""
    return ("first", "second") if claim.get("status") == "confirmed" else ("first",)


def load(folder):
    page, claims = folder / "page.html", folder / "claims.json"
    for f in (page, claims):
        if not f.is_file():
            sys.exit("Missing file: %s. Start with: newspaper.py new %s" % (f, folder))
    try:
        data = json.loads(claims.read_text(encoding="utf-8"))
    except ValueError as e:
        print("claims.json is not valid JSON: %s" % e)
        sys.exit(1)
    if not isinstance(data, dict) or not isinstance(data.get("sources"), dict) or not isinstance(data.get("claims"), list):
        print('claims.json needs {"sources": {...}, "claims": [...]}')
        sys.exit(1)
    return page, data


# ---------- check ----------

def check_claims(data):
    bad, src = [], data["sources"]
    status_of = {c.get("id"): c.get("status") for c in data["claims"]}
    for sid, s in src.items():
        for key in ("outlet", "title", "url", "date"):
            if not str(s.get(key, "")).strip():
                bad.append("source %s: '%s' is empty (use \"undated\" when the page shows no date)" % (sid, key))
        if not re.match(r"https?://", str(s.get("url", ""))) and s.get("url") != "pasted by reader":
            bad.append("source %s: url must start with http, or be \"pasted by reader\"" % sid)
    seen = set()
    for c in data["claims"]:
        cid, status = c.get("id", "?"), c.get("status")
        if cid in seen:
            bad.append("claim %s: id used twice" % cid)
        seen.add(cid)
        if status not in PRINTABLE | {"dropped", "open"}:
            bad.append("claim %s: status must be confirmed, single, own, open or dropped" % cid)
        if status not in PRINTABLE:
            continue
        if not str(c.get("text", "")).strip():
            bad.append("claim %s: text is empty" % cid)
        if status == "own":
            if not c.get("from") or not c.get("how"):
                bad.append("claim %s: our own count needs \"from\" (claim ids) and \"how\"" % cid)
            for x in c.get("from") or []:
                if status_of.get(x) not in ("confirmed", "single"):
                    bad.append("claim %s: \"from\" names %s, which is not a confirmed or single claim" % (cid, x))
            continue
        used = []
        for part in parts_of(c):
            p = c.get(part) or {}
            sid = p.get("source")
            if sid not in src:
                bad.append("claim %s: %s source is missing or unknown" % (cid, part))
                continue
            used.append(src[sid])
            if not str(p.get("passage", "")).strip():
                bad.append("claim %s: %s source has no passage copied from the page" % (cid, part))
            if p.get("check") != "ok":
                bad.append("claim %s: %s source is not checked (check is not \"ok\")" % (cid, part))
        if len(used) == 2:
            a, b = used
            origin = norm(str(a.get("origin") or "")), norm(str(b.get("origin") or ""))
            urls = str(a.get("url", "")), str(b.get("url", ""))
            if not all(origin):
                bad.append("claim %s: \"confirmed\" needs \"origin\" (who first said it) in both sources" % cid)
            elif a is b or origin[0] == origin[1] or (urls[0].startswith("http") and same_page(urls[0]) == same_page(urls[1])):
                bad.append("claim %s: both sources go back to one origin, so this is \"single\", not \"confirmed\"" % cid)
    return bad


def word_plan(text):
    """Words per slot for this page: fewer for long words, for a bigger smallest type and for a strip at the bottom."""
    kind = "large" if attr(text, "data-type") == "large" else "normal"
    factor = SHORTER if attr(text, "lang").lower().split("-")[0] in LONG_WORDS else 1
    least = float(attr(text, "data-min", "0") or 0)
    if least > PLANNED_SIZE[kind]:
        factor *= (PLANNED_SIZE[kind] / least) ** 2
    items = 4 if kind == "large" else 6
    if attr(text, "data-gift") == "yes" and kind == "large":
        factor *= 1.05   # no labels, no "For you"
    if attr(text, "data-paper") == "letter":
        factor *= .88
    if float(attr(text, "data-strip", "0") or 0) >= 20:   # one story less, not five thin ones
        items, factor = items - 1, factor * (1.09 if kind == "large" else .77) * (.74 if least >= 18 else 1)
    elif least >= 18:
        items, factor = items - 1, factor * 1.28
    plan = {name: tuple(round(x * factor) for x in pair) for name, pair in WORDS[kind].items()}
    for name in ("headline", "short headline"):
        plan[name] = WORDS[kind][name] if factor > .7 else (2, WORDS[kind][name][1] - 1)
    return plan, items


def show_plan(text):
    plan, items = word_plan(text)
    print("Words that fill the page, without source lines: %s. At most %d items."
          % (", ".join("%s %d to %d" % (name, low, high) for name, (low, high) in plan.items() if low), items))


def too_long(p, text, notes):
    """Compares words with the plan. Returns what is over it: without a browser that is the only sign of a second sheet."""
    plan, limit = word_plan(text)
    over, thin = [], []
    stacked, total = attr(text, "data-type") == "large", 0   # stories below each other: only the sum counts
    parts = [(s["name"], s["text"], s["article"]) for s in p.slots]
    parts += [("headline" if i == 0 else "short headline", a["title"], i) for i, a in enumerate(p.articles)]
    for name, words, i in parts:
        if name not in plan:
            continue
        low, high = plan[name]
        title = " ".join(p.articles[i]["title"].split())[:50] if i >= 0 else "page"
        n = len(words.split())
        if "headline" in name:
            longest = max(re.split(r"[\s\u00ad-]+", words), key=len)
            if len(longest) > (22 if name == "headline" else 17):
                over.append("'%s': '%s' may be too wide, use a shorter word or &shy;" % (title, longest))
        total += n if name in ("lead", "short", "box", "light") else 0
        if n > high + (1 if "headline" in name else 2) and (not stacked or "headline" in name or name == "note"):
            over.append("'%s' %s: %d words, room for %d" % (title, name, n, high))
        elif n < low and "headline" not in name:
            thin.append("'%s' %s: %d words, planned %d to %d" % (title, name, n, low, high))
    room = plan["lead"][1] + 2 * plan["short"][1] + (plan["light"][1] if limit > 3 else 0)
    if stacked and total > room:
        over.append("all stories together: %d words, room for %d" % (total, room))
    if len(p.articles) > limit:
        over.append("%d items, room for %d" % (len(p.articles), limit))
    return over, thin


def check_page(text, data):
    bad, notes = [], []
    for c in data["claims"]:
        pair = [data["sources"].get((c.get(k) or {}).get("source")) or {} for k in ("first", "second")]
        if c.get("status") == "confirmed" and host(pair[0].get("url", "")) and host(pair[0].get("url", "")) == host(pair[1].get("url", "")):
            notes.append("claim %s: both sources are on %s. Are they really independent?" % (c.get("id"), host(pair[0]["url"])))
        for p in [c.get(k) or {} for k in parts_of(c)] if c.get("status") in ("confirmed", "single") else []:
            lost = bare(str(c.get("text", ""))) - bare(str(p.get("passage", "")))
            if lost:
                notes.append("claim %s: %s is not in the passage from %s. Does that page really say so?" % (c.get("id"), ", ".join(sorted(lost)), p.get("source")))
    p = Page()
    p.feed(re.sub(r"<!--.*?-->", "", text, flags=re.S))
    claims = {c.get("id"): c for c in data["claims"]}
    left = re.findall(r"\[\[.*?\]\]", re.sub(r"<!--.*?-->|<style.*?</style>|<script.*?</script>", "", text, flags=re.S), flags=re.S)
    if left:
        bad.append("%d placeholder(s) left, first: %s" % (len(left), " ".join(left[0].split())))
    for url in p.remote:
        bad.append("the page loads something from the web, copy it next to page.html or remove it: %s" % url)
    n = len(p.articles)
    if not n:
        bad.append("no <article> found")
    elif not 3 <= n <= 6:
        notes.append("%d items on the page. The layout is made for 4 to 6, in large type 4." % n)
    home = {}
    for i, a in enumerate(p.articles):
        name = " ".join(a["title"].split())[:50] or "item %d" % (i + 1)
        if not a["ids"]:
            bad.append("'%s': data-claims is empty" % name)
        mine = []
        for cid in a["ids"]:
            c = claims.get(cid)
            if c is None:
                bad.append("'%s': claim %s does not exist" % (name, cid))
                continue
            if c.get("status") not in PRINTABLE:
                bad.append("'%s': claim %s is '%s' and must not be printed" % (name, cid, c.get("status")))
            if c.get("status") == "own":
                notes.append("'%s': work out the count in claim %s again: %s" % (name, cid, c.get("how")))
            if c.get("status") == "single" and i == 0:
                notes.append("the first story uses a claim with one source (%s). Its main news needs two." % cid)
            if cid in home:
                notes.append("claim %s is used in '%s' and '%s'. Does the page repeat itself?" % (cid, home[cid], name))
            home.setdefault(cid, name)
            mine.append(c)
        if mine and not a["refs"].strip():
            bad.append("'%s': no source line is printed. Keep <p class=\"src\"></p>" % name)
        singles = [c["id"] for c in mine if c.get("status") == "single"]
        if singles and len(singles) < len(mine):
            notes.append("'%s': only one source has %s. Does the sentence say who says so?" % (name, ", ".join(singles)))
        if i == 0 and mine and not any(c.get("status") == "confirmed" for c in mine):
            urls = [str((data["sources"].get((c.get("first") or {}).get("source")) or {}).get("url")) for c in mine if c.get("first")]
            if urls and all(u == "pasted by reader" for u in urls):
                notes.append("the first story rests on one pasted article. Say so on the page, or ask for a second one.")
            else:
                bad.append("the first story has no confirmed claim. Its main news needs two independent sources.")
        known = set().union(*[numbers(str(c.get("text", ""))) for c in mine]) if mine else set()
        for num in sorted(numbers(a["text"]) - known):
            bad.append("'%s': the number %s is in no claim of this item, with this sign and unit" % (name, num))
        passages = norm(" | ".join(str((c.get(k) or {}).get("passage", "")) for c in mine for k in parts_of(c)))
        for q in quotes(a["text"]):
            if not re.search(r"(?<!\w)%s(?!\w)" % re.escape(norm(q).rstrip(".,!?")), passages):
                bad.append("'%s': these quoted words are in no source passage: \"%s\"" % (name, q))
        said = norm(" ".join(str(c.get("text", "")) for c in mine))
        for person in sorted(set(re.findall(r"(?<=[\w,;:] )[^\W\d_a-z][\w'-]+(?: [^\W\d_a-z][\w'-]+)+", a["text"].replace("\n", " . ")))):
            if norm(person) not in said and person.split()[0][0].isupper() and all(w[0].isupper() for w in person.split()):
                notes.append("'%s': is the name '%s' covered by a claim?" % (name, person))
    notes.append("no claim covers the text outside the stories, read it yourself: \"%s\"" % " / ".join(
        " ".join(x.split()) for x in p.outside.split("\n") if x.strip()))
    return (bad, notes, home) + too_long(p, text, notes)


def fill_sources(text, data):
    """Numbers sources in the order they appear and writes the source lines and the list."""
    claims, src, order = {c.get("id"): c for c in data["claims"]}, data["sources"], []
    esc = lambda v: html.escape(str(v), quote=True)
    labels = attr(text, "data-labels", "Sources|One source|One source for each fact|Partly one source").split("|")
    gift, alone = attr(text, "data-gift") == "yes", []
    shown = SHOWN - gift

    def on_one(cid):
        c = claims.get(cid) or {}
        return c.get("status") == "single" or c.get("status") == "own" and any(
            (claims.get(x) or {}).get("status") == "single" for x in c.get("from") or [])

    def sources_of(cid, depth=0):
        c = claims.get(cid) or {}
        if c.get("status") == "own" and depth < 5:
            return [s for x in c.get("from") or [] for s in sources_of(x, depth + 1)]
        return [s for s in ((c.get(k) or {}).get("source") for k in parts_of(c)) if s in src]

    def article(m):
        ids = re.search(r"""data-claims\s*=\s*("[^"]*"|'[^']*'|[^\s>"']+)""", m.group(1), flags=re.I)
        mine = []
        ids = ids_in(ids.group(1).strip("\"'")) if ids else []
        for cid in ids:
            for sid in sources_of(cid):
                if sid not in mine:
                    mine.append(sid)
                if sid not in order:
                    order.append(sid)
        outlets = {}   # per outlet and date the numbers in the list
        for s in mine:
            when = str(src[s].get("date", ""))
            outlets.setdefault(str(src[s].get("outlet", "")), {}).setdefault(when if re.search(r"\d", when) else "", []).append(s)
        parts = []
        for outlet, when, group in [(o, w, g) for o, dates in list(outlets.items())[:shown] for w, g in dates.items() if w or not gift or len(dates) == 1]:
            first, _, rest = outlet.partition(" ")   # keep the number and the first word on one line
            mark = "" if gift else "<b>%s</b> " % ", ".join(str(order.index(s) + 1) for s in group)
            parts.append("<em>%s%s</em>%s%s" % (mark, esc(first), esc(" " + rest if rest else ""), esc(", " + when if when else "")))
        if len(outlets) > shown and not gift:
            parts.append("+ %s" % ", ".join(str(order.index(s) + 1) for dates in list(outlets.values())[shown:] for group in dates.values() for s in group))
        for cid in ids:
            c = claims.get(cid) or {}
            if c.get("status") == "single" and mine and cid not in [x[0] for x in alone]:
                alone.append((cid, c.get("text", ""), [order.index(s) + 1 for s in sources_of(cid)]))
        states = [on_one(cid) for cid in ids if cid in claims]
        kind = 0 if gift or not any(states) else 3 if not all(states) else 1 if len(mine) == 1 else 2
        label = esc(labels[kind]) if len(labels) > 3 else ""
        line = "%s %s" % (("<b>%s:</b>" if kind else "%s:") % label, "; ".join(parts)) if parts else ""
        return m.group(1) + re.sub(r'(<p class="src">).*?(</p>)', lambda r: r.group(1) + line + r.group(2), m.group(2), flags=re.S)

    comments = []

    def hide(m):
        comments.append(m.group(0))
        return "\0%d\0" % (len(comments) - 1)

    text = re.sub(r"<!--.*?-->", hide, text, flags=re.S)
    text = re.sub(r"(<article\b[^>]*>)(.*?</article>)", article, text, flags=re.S | re.I)
    items = ""
    for sid in order:
        s = src[sid]
        url = str(s.get("url", ""))
        link = '<a href="%s">%s</a>' % (esc(url), esc(url)) if url.startswith("http") else esc(url)
        items += "\n    <li>%s: <i>%s</i>, %s. %s</li>" % (esc(s.get("outlet", "")), esc(s.get("title", "")), esc(s.get("date", "")), link)
    text = re.sub(r'(<ol class="source-list">).*?(</ol>)', lambda r: r.group(1) + items + "\n  " + r.group(2), text, flags=re.S)
    facts = "".join("\n    <li>%s (%s)</li>" % (esc(said), ", ".join(map(str, nums))) for _, said, nums in alone)
    facts = "<h3>%s</h3>\n  <ul>%s\n  </ul>" % (esc(labels[4] if len(labels) > 4 else labels[1] if len(labels) > 1 else ""), facts) if facts else ""
    text = re.sub(r'(<div class="one-source">).*?(</div>)', lambda r: r.group(1) + facts + r.group(2), text, flags=re.S)
    return re.sub("\0(\\d+)\0", lambda m: comments[int(m.group(1))], text), order


def run_check(folder):
    page, data = load(folder)
    text = page.read_text(encoding="utf-8")
    filled, order = fill_sources(text, data)
    if filled != text:
        page.write_text(filled, encoding="utf-8")
    bad = check_claims(data)
    more, notes, used, over, thin = check_page(filled, data)
    bad += more
    if not order:
        bad.append("no sources on the page")
    elif not re.search(r'<ol class="source-list">\s*<li>', filled):
        bad.append("the source list is empty. Keep <ol class=\"source-list\"></ol>")
    show("Fix before printing", bad)
    show("Longer than planned, cut unless the page was measured and fits", over)
    show("Too thin, the page will have a gap. Add a checked fact that explains how or why", thin)
    show("Look at", notes)
    if not bad:
        count = lambda st: sum(1 for c in data["claims"] if c.get("status") == st and c.get("id") in used)
        print("Text check passed: %d confirmed, %d with one source, %d own counts, %d sources printed."
              % (count("confirmed"), count("single"), count("own"), len(order)))
        print("This compares numbers, quotes and ids only. Words like 'only', 'rose' or 'fell' still need a reader.")
    return not bad, over


def show(title, lines):
    if lines:
        print("%s:" % title)
        for line in lines:
            print("  - " + line)


# ---------- links ----------

def passages_of(sid, data):
    return [(c["id"], c[k]["passage"]) for c in data["claims"] if c.get("status") in ("confirmed", "single")
            for k in ("first", "second") if (c.get(k) or {}).get("source") == sid and c[k].get("passage")]


def fingerprint(sid, data):
    """Changes when the link or a passage changes, so an old result does not count."""
    return [data["sources"][sid].get("url", "")] + sorted(q for _, q in passages_of(sid, data))


def saved_links(folder):
    try:
        return json.loads((folder / "links.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_links(folder, saved):
    (folder / "links.json").write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_by_eye(sid, data, saved):
    """A reading by eye counts for the link and passages it was made for. After a change "by_eye" needs a new text."""
    mark, key = data["sources"][sid].get("by_eye"), sid + " by eye"
    if not mark or key in saved and saved[key][0] == mark and saved[key][1:] != fingerprint(sid, data):
        return False
    saved[key] = [mark] + fingerprint(sid, data)
    return True


def one_page_twice(data, saved):
    """Confirmed claims whose two links lead to the same page, as {second source: claim ids}."""
    def address(sid):
        url = str((data["sources"].get(sid) or {}).get("url", ""))
        asked, final = saved.get("%s address" % sid) or (url, url)
        return final if asked == url else url

    twice = {}
    for c in data["claims"]:
        a, b = ((c.get(k) or {}).get("source") for k in ("first", "second"))
        if c.get("status") == "confirmed" and address(a).startswith("http") and same_page(address(a)) == same_page(address(b)):
            twice.setdefault(b, []).append(c.get("id"))
    return twice


def open_links(folder):
    """Printed sources that neither the last "links" run nor a reader has confirmed, or that lead to the other source's page."""
    page, data = load(folder)
    saved = saved_links(folder)
    twice = one_page_twice(data, saved)
    left = [sid for sid in fill_sources(page.read_text(encoding="utf-8"), data)[1] if data["sources"][sid].get("url") != "pasted by reader"
            and (sid in twice or not read_by_eye(sid, data, saved) and saved.get(sid) != fingerprint(sid, data))]
    save_links(folder, saved)
    return left


def run_links(folder):
    page, data = load(folder)
    _, order = fill_sources(page.read_text(encoding="utf-8"), data)
    old = saved_links(folder)
    keep = [sid + kind for sid, s in data["sources"].items() if s.get("by_eye") for kind in (" by eye", " address")]
    trouble, good = 0, {key: old[key] for key in keep if key in old}
    for sid in order:
        s = data["sources"][sid]
        url = s.get("url", "")
        if not url.startswith("http"):
            print("PASTED      %s" % sid)
            continue
        if read_by_eye(sid, data, good):
            print("READ BY EYE %s %s (%s)" % (sid, url, s["by_eye"]))
            continue
        if s.get("by_eye"):
            print("CHANGED     %s: the link or a passage changed after you read it (%s). If the next line is not OK, read the page again "
                  "and write a new text, for example \"by_eye\": \"3 May 2027, second reading\"." % (sid, s["by_eye"]))
        wanted = passages_of(sid, data)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; link check)", "Accept-Language": "*"})
            with urllib.request.urlopen(req, timeout=20) as r:
                raw, kind = r.read(4000000), r.headers.get_content_type()
                body = raw.decode(r.headers.get_content_charset() or "utf-8", "replace")
                final = r.geturl()
        except (urllib.error.URLError, OSError, ValueError, LookupError) as e:
            print("NOT OPENED  %s %s (%s)" % (sid, url, e))
            trouble += 1
            continue
        if "html" not in kind and "text" not in kind and "json" not in kind:
            print("OPEN BY EYE %s %s (%s)" % (sid, url, kind))
            trouble += 1
            continue
        body = re.sub(r"<(script|style)\b.*?</\1>", " ", body, flags=re.S | re.I)
        plain = norm(html.unescape(re.sub(r"<[^>]+>", " ", body)))
        body = re.sub(r"</?(?:%s)\b[^>]*>" % "|".join(BLOCK), " ", body, flags=re.I)
        tight = norm(html.unescape(re.sub(r"<[^>]+>", "", body)))
        missing = [cid for cid, q in wanted if not on_page(q, plain) and not on_page(q, tight)]
        moved = " (now at %s)" % final if final.rstrip("/") != url.rstrip("/") else ""
        if missing:
            trouble += 1
            print("NOT FOUND   %s %s%s: passage of %s" % (sid, url, moved, ", ".join(missing)))
        else:
            good[sid], good[sid + " address"] = fingerprint(sid, data), [url, final]
            print("OK          %s %s%s" % (sid, url, moved))
    save_links(folder, good)
    for sid, cids in one_page_twice(data, good).items():
        print("SAME PAGE   %s: leads to the same page as the first source of %s. Set the claim to \"single\" or find another source." % (sid, ", ".join(cids)))
    if trouble:
        print("%d not confirmed. Some sites block scripts or build the page in the browser, so open these yourself. "
              "Is the passage there? Add \"by_eye\": \"today's date\" to the source in claims.json. If not, repair or drop the claim." % trouble)
    return not open_links(folder)


# ---------- pdf ----------

def find_browser():
    given = os.environ.get("NEWSPAPER_BROWSER")
    if given:
        return given if Path(given).is_file() else shutil.which(given)
    home = Path.home()
    paths = []
    for app in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
        paths += [Path("/Applications/%s.app/Contents/MacOS/%s" % (app, app)), home / ("Applications/%s.app/Contents/MacOS/%s" % (app, app))]
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(var):
            for tail in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "Chromium/Application/chrome.exe",
                         "BraveSoftware/Brave-Browser/Application/brave.exe"):
                paths.append(Path(os.environ[var]) / tail)
    for p in paths:
        if p.is_file():
            return str(p)
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "microsoft-edge-stable", "brave-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    # Browsers that Playwright downloaded
    for base in (home / "Library/Caches/ms-playwright", home / ".cache/ms-playwright", home / "AppData/Local/ms-playwright"):
        for hit in sorted(base.glob("chromium*/**/*")) if base.is_dir() else []:
            if hit.name in ("chrome", "Chromium", "Google Chrome for Testing", "headless_shell", "chrome-headless-shell", "chrome.exe") and hit.is_file() and os.access(str(hit), os.X_OK):
                return str(hit)
    return None


def browse(browser, url, *args, **kw):
    """Runs a separate headless browser with an empty profile and no network. Returns its output."""
    done = kw.get("done")
    with tempfile.TemporaryDirectory(prefix="newspaper-", ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory(prefix="newspaper-") as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
               "--hide-scrollbars", "--host-resolver-rules=MAP * ~NOTFOUND", "--user-data-dir=" + profile]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            cmd.append("--no-sandbox")
        own_group = {"start_new_session": True} if os.name == "posix" else {}
        proc = subprocess.Popen(cmd + list(args) + [url], stdout=subprocess.PIPE, stderr=subprocess.PIPE, **own_group)
        err = b""
        try:
            out, err = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)   # only the browser started above
            else:
                proc.kill()
            out, err = proc.communicate()
        if done and not done.is_file():
            raise RuntimeError(err.decode("utf-8", "replace").strip()[-400:] or "the browser wrote no file")
        return out.decode("utf-8", "replace")


def pdf_pages(path):
    raw = path.read_bytes()
    boxes = re.findall(rb"/MediaBox\s*\[\s*([\d.\s-]+)\]", raw)
    count = len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", raw))
    size = tuple(round(float(x)) for x in boxes[0].split()[2:4]) if boxes else None
    return count, size


def unmeasured(folder, over, why):
    """No browser here. The word counts decide, and the page fits its own type when the reader opens it."""
    print(why)
    if over:
        print("Not measured, and longer than planned (see above), so it could take a second sheet. Cut first, then run again.")
        return 1
    print("NOT MEASURED. The text is within the plan, and page.html picks a type size that fits when it is opened.\n"
          "Give the reader: %s\nTell them you could not see the page. The preview must show %s, the black bar on top must say it fits."
          % (reader_copy(folder, folder / "page.html"), "2 pages, one sheet" if attr((folder / "page.html").read_text(encoding="utf-8"), "data-back") == "yes" else "1 page"))
    return 3


def copy_names(folder):
    """Where the reader finds the page: my-newspaper/<title>.pdf when the issue sits in my-newspaper/issues/."""
    text = (folder / "page.html").read_text(encoding="utf-8")
    m = re.search(r"<title>(.*?)</title>", text, flags=re.S)
    name = re.sub(r'[\\/:*?"<>|\s]+', " ", html.unescape(m.group(1)) if m else "").strip(" .")
    home = folder.resolve().parent
    return home.parent if home.name == "issues" and name else None, name


def reader_copy(folder, file):
    place, name = copy_names(folder)
    if not place:
        return file.resolve()
    return Path(shutil.copyfile(str(file), str(place / (name + file.suffix))))


def run_pdf(folder, changes):
    page, final, draft, sources = (folder / n for n in ("page.html", "page.pdf", "page-draft.pdf", "sources.pdf"))
    source = page.read_text(encoding="utf-8")
    wanted = source
    for key, value in changes.items():
        wanted = set_attr(wanted, key, value)
    if wanted != source:
        page.write_text(wanted, encoding="utf-8")
    text_ok, over = run_check(folder)
    place, name = copy_names(folder)
    old = [final, draft, sources, folder / "page-front.png", folder / "page-sources.png"]
    for f in old + ([place / (name + ".pdf"), place / (name + ".html")] if place else []):
        if f.exists():
            f.unlink()
    source = page.read_text(encoding="utf-8")
    unread = open_links(folder)
    if unread:
        print("Links not confirmed yet: %s. Run \"links\" before the final PDF." % ", ".join(unread))
    text_ok = text_ok and not unread
    browser = find_browser()
    if not browser and not text_ok:
        print("Not ready to print. Fix the points above and run again.")
        return 1
    if not browser:
        return unmeasured(folder, over, "No Chrome, Edge or Chromium found.")
    letter = attr(source, "data-paper") == "letter"
    two = attr(source, "data-back") == "yes"
    temp = folder / ".part.html"

    def only(part, css=""):
        other = "sources" if part == "front" else "front"
        temp.write_text(source.replace("</head>", "<style>#%s, #fit { display: none !important; } %s</style></head>" % (other, css), 1), encoding="utf-8")
        return temp.resolve().as_uri()

    try:
        dom = browse(browser, page.resolve().as_uri(), "--dump-dom", "--window-size=1200,2400")
        if "<html" not in dom:
            raise RuntimeError("it did not start")
        m = re.search(r'data-fit="([^"]*)"', dom)
        if not m:
            print("The page did not measure itself. Keep the <script> at the end of the template.")
            return 1
        fit = json.loads(html.unescape(m.group(1)).replace("\u2060", ""))
        browse(browser, page.resolve().as_uri(), "--no-pdf-header-footer", "--print-to-pdf=%s" % draft.resolve(), done=draft)
        browse(browser, only("sources", "@media print { #sources { display: flex !important; } }"),
               "--no-pdf-header-footer", "--print-to-pdf=%s" % sources.resolve(), done=sources)
        for part in ("front", "sources"):
            shot = folder / ("page-%s.png" % part)
            browse(browser, only(part, "body { padding: 0; } .sheet { margin: 0; }"), "--screenshot=%s" % shot.resolve(),
                   "--window-size=%d,%d" % ((816, 1056) if letter else (794, 1123)), "--force-device-scale-factor=2", done=shot)
    except (RuntimeError, OSError) as e:
        for f in (draft, sources):
            if f.exists():
                f.unlink()
        if not text_ok:
            print("The browser could not run here (%s). Fix the points above first." % e)
            return 1
        return unmeasured(folder, over, "The browser could not run here (%s)." % e)
    finally:
        if temp.exists():
            temp.unlink()

    bad, notes, front = [], [], fit["front"]
    if front["wide"] > .5:
        bad.append("something is %s mm too wide. Look for a long word or a table." % front["wide"])
    elif front["free"] < 0 or fit["size"] < fit["least"]:
        bad.append("too long: it would need %s pt type, %s is the minimum. Cut words." % (fit["size"], fit["least"]))
    elif front["free"] > 20:
        notes.append("%s mm empty at the largest type. Explain more: add a checked how or why to the thinnest story." % front["free"])
    rows = {}
    for it in front["items"]:
        rows.setdefault(it["row"], []).append(it)
    large = attr(source, "data-type") == "large"
    for row, items in rows.items():
        if len(items) > 1 and not large and (attr(source, "data-look") == "loud" or row == "extras"):
            tall, low = max(items, key=lambda x: x["height"]), min(items, key=lambda x: x["height"])
            if low["height"] < .7 * tall["height"]:
                notes.append("%s: '%s' (%s mm) is much shorter than '%s' (%s mm). Even them out." % (row, low["title"][:40], low["height"], tall["title"][:40], tall["height"]))
    count, size = pdf_pages(draft)
    want = (612, 792) if letter else (595, 842)
    if two and count > 2 and fit["sources"]["free"] < 0:
        bad.append("the source list is too long for the back in the smallest type this reader can read. Print fewer sources, "
                   "or set data-back=\"no\" in page.html and hand over sources.pdf.")
    elif two and count > 2 or not two and count != 1:
        bad.append("the PDF has %d pages, expected %d" % (count, 2 if two else 1))
    if size and max(abs(size[0] - want[0]), abs(size[1] - want[1])) > 2:
        bad.append("the PDF paper is %s x %s pt, expected %s x %s" % (size + want))
    show("Layout, fix", bad)
    show("Layout, look at", notes)
    print("Measured: %s pt type, %s mm free. Item heights in mm: %s"
          % (fit["size"], front["free"], ", ".join("%s %s" % (it["title"][:24], it["height"]) for it in front["items"])))
    if text_ok and not bad:
        draft.replace(final)
        print("Ready, %d page%s: %s\nSources to click: %s\nLook at %s before you say it is done."
              % (count, "" if count == 1 else "s", reader_copy(folder, final), sources.resolve(), folder / "page-front.png"))
        return 0
    print("Draft only: %s. Fix the points above and run again." % draft)
    return 1


def run_new(folder, paper, lang, changes):
    folder.mkdir(parents=True, exist_ok=True)
    page, claims = folder / "page.html", folder / "claims.json"
    if page.exists() or claims.exists():
        print("There is already an issue in %s. Nothing changed." % folder)
        return 1
    text = TEMPLATE.read_text(encoding="utf-8")
    wanted = dict(changes, **{"lang": lang, "data-paper": paper})
    if lang.lower().split("-")[0] == "de":
        wanted.update(GERMAN)
    for name, value in wanted.items():
        text = set_attr(text, name, value)
    # Large type holds two short stories and one extra.
    text = re.sub(r"[ \t]*<!-- normal type only -->\n(.*?)[ \t]*<!-- end -->\n", "" if changes.get("data-type") == "large" else r"\1", text, flags=re.S)
    if changes.get("data-gift") == "yes":
        text = re.sub(r'[ \t]*<p class="foryou">.*?</p>\n', "", text)
    page.write_text(text, encoding="utf-8")
    claims.write_text(json.dumps(EMPTY_CLAIMS, indent=2) + "\n", encoding="utf-8")
    print("Created %s and %s" % (page, claims))
    show_plan(text)
    if attr(text, "data-labels").startswith("Sources") and not lang.lower().startswith("en"):
        print("Translate data-labels and data-bar in the <html> tag.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("new", "check", "links", "pdf"))
    ap.add_argument("folder", type=Path)
    ap.add_argument("--paper", choices=("a4", "letter"), default="a4")
    ap.add_argument("--type", choices=("normal", "large"))
    ap.add_argument("--look", choices=("loud", "calm"))
    ap.add_argument("--lang", default="en")
    ap.add_argument("--min", type=float, help="smallest type in pt the reader can read")
    ap.add_argument("--for", dest="reader", choices=("self", "gift"))
    ap.add_argument("--strip", type=float, help="empty space in mm at the bottom")
    ap.add_argument("--back", action="store_true", help="two pages: the source list goes on the back")
    a = ap.parse_args()
    folder = a.folder.expanduser()
    if a.min and not 6 <= a.min <= 24 or a.strip and not 0 <= a.strip <= 120:
        ap.error("--min takes 6 to 24 pt, --strip 0 to 120 mm")
    if a.min and a.min > 12 and a.command == "new" and not a.type:
        a.type = "large"
    given = {"data-type": a.type, "data-look": a.look, "data-min": a.min, "data-strip": a.strip,
             "data-gift": {"self": "no", "gift": "yes"}.get(a.reader), "data-back": "yes" if a.back else None}
    changes = {k: "%g" % v if isinstance(v, float) else v for k, v in given.items() if v is not None}
    if a.command == "new":
        return run_new(folder, a.paper, a.lang, changes)
    if a.command == "check":
        return 0 if run_check(folder)[0] else 1
    if a.command == "links":
        return 0 if run_links(folder) else 1
    return run_pdf(folder, changes)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
