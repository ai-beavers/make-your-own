#!/usr/bin/env python3
"""Measure how a person writes, and check a draft against their voice file.

  python3 voice.py measure posts.txt            your posts, separated by a line with ---
  python3 voice.py measure Shares.csv           the file from the LinkedIn data export
  python3 voice.py check draft.txt --voice voice.md --facts material.md --samples samples.md
  python3 voice.py calibrate samples.md --voice voice.md
                                                which rules would flag the person's own posts,
                                                and which of them hold a name from the never list?

Runs offline, needs only Python 3.8 or newer, sends nothing anywhere, writes no files.
"""
import argparse
import csv
import datetime
import io
import re
import statistics as st
import sys
import unicodedata
from collections import Counter
from decimal import Decimal
from pathlib import Path

# ---------------------------------------------------------------- word lists

# Stock phrases that read as machine-written. A person may still use one of them:
# "- allow: phrase" in the voice file switches it off.
STOCK = {
    "en": """delve|tapestry|testament to|game changer|game-changer|game changing|leverage|leveraging|
unlock the|unlocking|utilize|synergy|synergies|moreover|furthermore|seamlessly|
ever-evolving|fast-paced world|in today's world|in today's digital|navigate the complexities|
here's the thing|here's the kicker|here's what nobody|nobody tells you|nobody is talking about|
let that sink in|read that again|let me explain|plot twist|the bottom line|the key is to|
thrilled to announce|thrilled to share|excited to announce|excited to share|proud to announce|
humbled to|humbled and honored|humbled and honoured|i am humbled|the future belongs to|
this changes everything|the real lesson|the takeaway|the truth is|
steal this|don't sleep on|buckle up|supercharge|elevate your|
more than just|serves as a reminder|a powerful reminder|speaks volumes""",
    "de": """in der heutigen schnelllebigen|in einer welt, in der|gamechanger|
game changer|game-changer|nahtlos|zusammenfassend lässt sich|
darüber hinaus|des weiteren|wegweisend|revolutioniert|bahnbrechend|entfesseln|
lass das mal sacken|lass das kurz wirken|lies das nochmal|das ändert alles|die wahrheit ist|
und genau das ist der punkt|genau hier liegt|der schlüssel liegt|die zukunft gehört|
ich freue mich, verkünden|freue mich sehr, bekannt|voller stolz|mit stolz verkünden|
stolz und dankbar|tauchen wir ein|spannende reise|auf das nächste level|aufs nächste level|
die eigentliche lektion|das eigentliche learning|mehr als nur""",
}
STOCK = {k: [p.strip() for p in v.replace("\n", "").split("|") if p.strip()] for k, v in STOCK.items()}

STOCK_ENDINGS = re.compile(
    r"^(any |your |what are your |deine |eure )?(thoughts|agree|agreed|who's with me|are you in|are you ready|"
    r"what do you think|what's your take|meinung|meinungen|gedanken|was denkst du|was denkt ihr|"
    r"was meinst du|was meint ihr|wie seht ihr das|wie siehst du das|bist du dabei|seid ihr dabei)"
    r"( about this| on this| dazu)?\s*[?!.]*$", re.I)

REVEAL = re.compile(
    r"\b(result|lesson|truth|problem|answer|twist|best part|worst part|reason|secret|catch|kicker|outcome|"
    r"ergebnis|lektion|wahrheit|problem|antwort|grund|geheimnis|haken|fazit|beste daran|schlimmste)"
    r"\s*[:?]\s*([^.!?\n]{1,60})[.!?]?\s*$", re.I)

CONTRAST = re.compile(
    r"(\b(it's|it is|this is|that's|this|it) (not|isn't|wasn't) [^.!?\n]{2,60}[.,;:]\s*(it's|it is|this is|that's|but)\b"
    r"|\bnot (just |only )?(about )?[^.!?\n]{2,40}[.,;:]\s*(it's|but)\b"
    r"|\b(es|das) (geht|ist) nicht [^.!?\n]{2,60}[.,;:]\s*(es|das|sondern)\b)", re.I)

CLAIMS = re.compile(
    r"\b(the first (?:[\w-]+ ){1,4}(?:to|in|that|who|with)|first ever|first-ever|the only|the best|the biggest|the largest|the fastest|the most|number one|#1|"
    r"everyone|everybody|nobody|no one|always|never|every (?:single )?(?!(?:day|week|month|year|time|morning|evening|night|hour|\w+day)\b)\w+|all (?:companies|customers|founders|clients|teams|people)|"
    r"proven|guaranteed|studies show|research shows|experts|"
    r"als erste[rs]?|(?:der|die|das) erste [\w-]+(?:, | in | mit )|die einzigen?|der einzige|das einzige|der beste|die beste|das beste|"
    r"größte[rns]?|schnellste[rns]?|jeder|alle|niemand|keiner|immer|niemals|nie|bewiesen|garantiert|"
    r"studien zeigen|experten)\b", re.I)

FRESH = re.compile(r"\b(just (?:launched|announced|released|published|dropped|raised)|breaking|today|yesterday|this week|"
                   r"heute|gestern|diese woche|gerade (?:erschienen|veröffentlicht|angekündigt)|soeben)\b", re.I)

PLACEHOLDER = re.compile(
    r"\[[^\]\n]*[^\W\d_][^\]\n]*\](?!\()|\{\{[^}\n]*\}\}|<(?:insert|your|name|company|firma|hier)[^>\n]*>|\b(?:TODO|TBD|XXX?|XY)\b", re.I)

FUNCTION_WORDS = {
    "en": "the and to of a in is that it for was on with as are this but have not you we they my be at from so an what when our",
    "de": "der die das und ist nicht ein eine zu den mit von es ich wir auf für im dem dass sich als auch aber wie hat war man noch",
    "es": "el la de que y en un una los las por con para es no se del lo como más pero sus le ya porque muy cuando",
    "fr": "le la les de des et en un une est que pour dans qui sur pas avec ce il je nous vous au du plus mais sont",
    "it": "il la di che e un una per non sono con del della si le ma come più anche questo gli nel ho abbiamo quando",
    "pt": "o a de que e do da em um uma para com não os as no na por mais mas foi ao são como eu nós quando",
    "nl": "de het een en van ik is dat niet op te zijn voor met die er maar om we ook als wat naar bij nog dan",
}
FUNCTION_WORDS = {k: set(v.split()) for k, v in FUNCTION_WORDS.items()}
ALL_FUNCTION = set().union(*FUNCTION_WORDS.values())

EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2B50\u2B06\u2B07\u27A1\u2705]")
URL = re.compile(r"https?://\S+|www\.\S+|\blnkd\.in/\S+")
HASHTAG = re.compile(r"(?<!\w)#[^\W\d]\w*")
DASH = re.compile(r"\u2014|(?<=\s)[\u2013-](?=\s)|(?<=[^\W\d])\u2013(?=[^\W\d])")
LIST_LINE = re.compile(r"^\s*(?:[-*\u2022\u2013\u25AA\u2192>]|\d{1,2}[.)])\s+|^\s*[\U0001F300-\U0001FAFF\u2705\u27A1]\s*\S")
# The first half reads 12 500 as one number, with a normal, nonbreaking, thin or narrow space.
NUMBER = re.compile(r"(?<![\d.,])[1-9]\d{0,2}(?:[ \u00a0\u2009\u202f]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,'\u2019\u00a0]\d+)*")
# A number with everything that changes its meaning: minus, thousand or million, percent, currency.
QUANTITY = re.compile(
    r"(?P<minus>(?<![\w.,)%])[-\u2212\u2013]|\bminus\s)?(?P<before>[€$£]\s?|\b(?:EUR|USD|GBP|CHF)\s?)?"
    r"(?P<n>" + NUMBER.pattern + r")"
    r"(?P<scale>(?:k|m|bn)(?!\w)|\s?(?:thousand|tausend|tsd|millions?|millionen|mio|billions?|milliarden?|mrd)\b\.?)?"
    r"(?P<after>\s?(?:%|€|\$|£|(?:percent|per cent|prozent|por ciento|pour cent|per cento|por cento|procent|"
    r"eur|euros?|usd|dollars?|gbp|pounds?|chf|franken)\b))?", re.I)
SCALE = (("k", 10**3), ("t", 10**3), ("milliard", 10**9), ("mrd", 10**9), ("b", 10**9), ("m", 10**6))   # first match counts
WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")
ABBREV = re.compile(r"\b(e\.g|i\.e|etc|vs|approx|Mr|Mrs|Ms|Dr|Prof|St|No|z\.\s?B|d\.\s?h|u\.\s?a|bzw|ca|inkl|Nr|usw|ggf|evtl)\.", re.I)
ORDINAL = re.compile(r"\b\d{1,2}\.(?=\s+(?:Jan|Feb|März|Apr|Mai|Jun|Jul|Aug|Sep|Okt|Nov|Dez|Quartal|Jahrhundert))")


# ---------------------------------------------------------------- reading

def read_text(path):
    try:
        raw = Path(path).read_bytes()
    except OSError as e:
        sys.exit(f"Cannot read {path}: {e.strerror}")
    for enc in ("utf-8-sig", "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "cp1252"):
        try:
            return raw.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def clean(text):
    text = unicodedata.normalize("NFC", text).replace("\u200b", "").replace("\u00a0", " ")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def load_csv(text):
    """LinkedIn wraps every line of a multi-line post in its own quotes. Undo that."""
    csv.field_size_limit(10_000_000)
    rows = list(csv.reader(io.StringIO(text)))
    wanted = ("sharecommentary", "commentary", "text", "content", "post")
    for i, row in enumerate(rows[:15]):
        names = [c.strip().lower().replace(" ", "") for c in row]
        col = next((names.index(w) for w in wanted if w in names), None)
        if col is not None:
            date_col = next((k for k, n in enumerate(names) if n.startswith("date") or n == "createdat"), None)
            break
    else:
        sys.exit("No column with post text found. Expected 'ShareCommentary' as in LinkedIn's Shares.csv.")
    posts = []
    for row in rows[i + 1:]:
        if len(row) <= col:
            continue
        body, wrapped = re.subn(r'"[ \t]*\r?\n[ \t]*"', "\n", row[col].strip())
        if wrapped and body.startswith('"') and body.endswith('"'):
            body = body[1:-1]
        date = ""
        if date_col is not None and len(row) > date_col:
            m = re.search(r"\d{4}-\d{2}-\d{2}", row[date_col])
            date = m.group() if m else ""
        posts.append({"text": clean(body), "date": date})
    return posts


def load_posts(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in (".txt", ".md", ".csv"))
        elif p.exists():
            files.append(p)
        else:
            sys.exit(f"File not found: {p}")
    posts = []
    for f in files:
        text = read_text(f)
        if f.suffix.lower() == ".csv":
            posts += load_csv(text)
            continue
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        for chunk in re.split(r"(?m)^\s*(?:-{3,}|={3,}|\*{3,})\s*$", text):
            date = ""
            m = re.match(r"\s*(?:#+\s*)?(?:date:\s*)?(\d{4}-\d{2}-\d{2})[^\n]*\n", chunk, re.I)
            if m:
                date, chunk = m.group(1), chunk[m.end():]
            chunk = re.sub(r"(?m)\A\s*#\s+[^\n]*\n", "", chunk)      # a file heading is not a post
            if clean(chunk):
                posts.append({"text": clean(chunk), "date": date})
    return posts


# ---------------------------------------------------------------- text helpers

def words(text):
    return WORD.findall(HASHTAG.sub(" ", URL.sub(" ", text)))


def lines_of(text):
    return [l.strip() for l in text.split("\n") if l.strip()]


def content_lines(text):
    """Lines without those that are only links or hashtags."""
    return [l for l in lines_of(text) if words(l) or NUMBER.search(URL.sub("", HASHTAG.sub("", l)))]


def sentences(text):
    text = HASHTAG.sub(" ", URL.sub(" ", text))
    for dots in (ABBREV, ORDINAL):
        text = dots.sub(lambda m: m.group().replace(".", "\u2024"), text)
    out = []
    for line in text.split("\n"):
        line = LIST_LINE.sub("", line) if re.match(r"^\s*\d", line) else line
        for s in re.split(r"(?<=[.!?\u2026])[\"')\u201d\u2019]*\s+", line):
            if words(s):
                out.append(s.strip().replace("\u2024", "."))
    return out


def first_sentence(line):
    return (sentences(line) or [line])[0]


def language(text, among=FUNCTION_WORDS):
    low = [w.lower() for w in words(text)]
    hits = {k: sum(w in FUNCTION_WORDS.get(k, ()) for w in low) for k in among}
    best = max(hits, key=hits.get)
    return best if hits[best] >= 2 else "?"


def has_phrase(text, phrase, gap=r"\s+", end=""):
    """Any space or line break may stand between the words of the phrase. casefold: ß and SS are the same."""
    text, phrase = (unicodedata.normalize("NFC", x).casefold().replace("\u2019", "'") for x in (text, phrase))
    return re.search(r"(?<!\w)" + gap.join(map(re.escape, phrase.split())) + end + r"(?!\w)", text)


def has_name(text, name):
    """Also finds Mint-Quay, #MintQuay and the genitive Mint Quays."""
    return has_phrase(text, name, gap=r"[\W_]*", end="s?")


def stock_hits(text):
    found = {p for group in STOCK.values() for p in group if has_phrase(text, p)}
    return sorted(p for p in found if not any(p != q and p in q for q in found))


def is_lower(text):
    """True when sentences start without a capital."""
    starts = [s.lstrip("\"'(\u201c\u201e ") for s in sentences(text)]
    starts = [s[0] for s in starts if s and s[0].isalpha()]
    return bool(starts) and sum(c.islower() for c in starts) / len(starts) >= 0.7


def short_runs(text):
    """Three or more tiny sentences in a row (five words at most, four on average), lists left out."""
    runs, run = [], []

    def close():
        if len(run) >= 3 and sum(len(words(x)) for x in run) <= 4 * len(run):
            runs.append(" ".join(run))
        run.clear()

    for line in text.split("\n"):
        if LIST_LINE.match(line):
            line_sentences = [None]
        else:
            line_sentences = sentences(line)
        for s in line_sentences:
            if s is not None and len(words(s)) <= 5 and not s.endswith(":"):
                run.append(s)
            else:
                close()
    close()
    return runs


def readings(n, lang):
    """The values a written number can have. 1.234 is two things as long as the language is unknown."""
    n = re.sub(r"['\u2019\s]", "", n)
    marks = re.findall(r"[.,]", n)
    if len(set(marks)) == 2 and marks.count(marks[-1]) == 1:           # 1,234.56
        whole, _, rest = n.rpartition(marks[-1])
        return {Decimal(re.sub(r"[.,]", "", whole) + "." + rest)}
    if marks and re.fullmatch(r"[1-9]\d{0,2}(?:[.,]\d{3})+", n):       # 1,234 or 1.234
        big = Decimal(re.sub(r"[.,]", "", n))
        if len(marks) > 1:
            return {big}
        small = Decimal(n.replace(",", "."))
        if lang == "?":
            return {big, small}
        return {big if (marks[0] == ",") == (lang == "en") else small}
    return {Decimal(n.replace(",", "."))} if len(marks) < 2 else {n}   # {n}: dates, versions


def numbers(text, lang):
    """(as written, possible values, minus and unit) for every number. A date such as 2026-03-14 counts as its year."""
    text = re.sub(r"\b(\d{4})-\d{2}-\d{2}\b", r"\1", URL.sub(" ", text))
    # "2. " is a list marker only if 1 or 3 also starts a line. A lone "38. " is a number at the end of a sentence.
    marker = re.compile(r"(?m)^[^\S\n]*(\d{1,2})[.)][^\S\n]+")
    marks = {int(n) for n in marker.findall(text)}
    text = marker.sub(lambda m: "" if {int(m[1]) - 1, int(m[1]) + 1} & marks else m[0], text)
    out = []
    for m in QUANTITY.finditer(text):
        scale = (m["scale"] or "").strip().lower()
        factor = next(v for k, v in SCALE if scale.startswith(k)) if scale else 1
        values = {v * factor if isinstance(v, Decimal) else v for v in readings(m["n"], lang)}
        unit = (m["before"] or m["after"] or "").strip().lower()
        unit = next((u for u, names in (("€", ("€", "eur")), ("$", ("$", "usd", "dollar")), ("£", ("£", "gbp", "pound")),
                                        ("chf", ("chf", "franken"))) if unit.startswith(names)), "%" if unit else "")
        out.append((" ".join(m.group().split()), values, "-" + unit if m["minus"] else unit))
    return out


def split_facts(text):
    """(usable, forbidden). Forbidden: everything under "Never" and lines marked "public: no"."""
    usable, never, depth = [], [], 0
    target = usable
    for line in re.sub(r"<!--.*?-->", "", text, flags=re.S).split("\n"):
        head = re.match(r"\s*(#+)\s*(.*)", line)
        if head and (len(head[1]) <= depth or not depth):
            title = head[2].lower()
            target = (never if re.match(r"(never|nie|niemals|tabu)\b", title)
                      else [] if re.match(r"(already told|rejected)", title) else usable)
            depth = 0 if target is usable else len(head[1])
        elif re.search(r"\bpublic:\s*no\b", line, re.I):
            never.append(line)
        else:
            target.append(line)
    return "\n".join(usable), "\n".join(never)


def number_issues(text, facts, lang):
    """Numbers that must stay out, that nobody confirmed, or that only look like a confirmed one."""
    usable, never = split_facts(facts)
    never = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", never)        # the date of a secret story is not the secret
    facts_lang = language(usable)
    known, secret = numbers(usable, facts_lang), numbers(never, facts_lang)
    cleared = numbers("\n".join(l for l in usable.split("\n") if not re.search(r"\bpublic:\s*ask\b", l, re.I)), facts_lang)
    unknown, unsettled = [], []
    for shown, values, unit in numbers(text, lang):
        near = [k for k in known if k[1] & values]
        sure = any(k[2] == unit and (k[0] == shown or k[1] == values and len(values) == 1) for k in near)
        if any(k[1] & values for k in secret):
            # A lone digit is on every never list by accident ("our 3 clients"), so it is only a question.
            level = "CHECK" if sure or re.fullmatch(r"\d", shown) else "ERROR"
            yield level, "private number", f"{shown} is on the never list. Cut it, unless it clearly means something else here."
        elif not sure:
            unknown.append(shown + (f" (the file says {near[0][0]})" if near else ""))
        elif not any(k[1] & values for k in cleared):
            unsettled.append(shown)
    if unsettled:
        yield "CHECK", "public: ask", ("From a story that is not cleared yet: " + ", ".join(dict.fromkeys(unsettled))
                                       + ". Ask the person before you use it.")
    if unknown:
        yield "CHECK", "numbers", "Not in the facts file like this: " + ", ".join(dict.fromkeys(unknown)) + ". Source, or cut."


def med(values):
    return round(st.median(values), 1) if values else 0


def pct(n, total):
    return f"{round(100 * n / total)}%" if total else "0%"


def cut(s, n=140):
    return s if len(s) <= n else s[: n - 3].rstrip() + "..."


# ---------------------------------------------------------------- measure

def features(p):
    t = p["text"]
    sents = sentences(t)
    paras = [x for x in re.split(r"\n\s*\n", t) if words(x)]
    cl = content_lines(t) or [t]
    low = [w.lower() for w in words(t)]
    return {
        **p, "words": len(low), "lang": language(t), "sents": [len(words(s)) for s in sents],
        "paras": len(paras), "sent_per_para": [len(sentences(x)) for x in paras],
        "first": cl[0], "last": cl[-1], "lower": is_lower(t), "dash": bool(DASH.search("\n".join(LIST_LINE.sub("", l) for l in t.split("\n")))),
        "excl": t.count("!"), "quest": "?" in t, "ell": "..." in t or "\u2026" in t,
        "brackets": bool(re.search(r"\([^)]{3,}\)", t)), "emoji": len(EMOJI.findall(t)),
        "tags": len(HASHTAG.findall(t)), "link": bool(URL.search(t)),
        "list": sum(bool(LIST_LINE.match(l)) for l in t.split("\n")) >= 2,
        "number": bool(NUMBER.search(URL.sub("", t))),
        "i": any(w in ("i", "i'm", "i've", "my", "ich", "mein", "meine", "je", "yo", "io", "eu", "ik") for w in low),
        "we": any(w in ("we", "our", "us", "wir", "unser", "unsere", "nous", "nosotros", "noi", "nós", "wij") for w in low),
        "stock": stock_hits(t), "runs": short_runs(t),
    }


def weekday(day):
    try:
        return datetime.date.fromisoformat(day).strftime("%A")
    except ValueError:
        return ""


def opening_kind(line):
    first = (words(line) or [""])[0].lower()
    if line.rstrip().endswith("?"):
        return "question"
    if NUMBER.search(line):
        return "has a number"
    if first in ("i", "i'm", "i've", "my", "we", "our", "ich", "wir", "mein", "meine", "unser", "unsere"):
        return "starts with I or we"
    return "statement"


def ending_kind(line):
    if line.rstrip().endswith("?"):
        return "question"
    if URL.search(line):
        return "link"
    return "short line (8 words or fewer)" if len(words(line)) <= 8 else "full sentence"


def catchphrases(posts):
    """Word sequences that come back in at least three posts, and single words that open a sentence in many of them."""
    seen = Counter()
    for p in posts:
        grams = set()
        for s in sentences(p["text"]):
            w = [x.lower() for x in words(s)]
            if len(w[0]) > 3 and w[0] not in ALL_FUNCTION:
                grams.add(w[0] + " ...")
            for n in (2, 3, 4):
                for k in range(len(w) - n + 1):
                    g = w[k:k + n]
                    if sum(x not in ALL_FUNCTION and len(x) > 2 for x in g) >= (1 if n > 2 else 2):
                        grams.add(" ".join(g))
        seen.update(grams)
    need = max(3, round(len(posts) * 0.15))
    items = [(g, c) for g, c in seen.items() if c >= (max(3, len(posts) * 0.4) if g.endswith("...") else need)]
    items = [(g, c) for g, c in items if not any(g != h and g in h and d >= c for h, d in items)]
    return sorted(items, key=lambda x: (-x[1], x[0]))[:12]


def measure(args):
    posts = load_posts(args.files)
    total = len(posts)
    if args.since:
        posts = [p for p in posts if not p["date"] or p["date"] >= args.since]
    seen, unique = set(), []
    for p in posts:
        if p["text"] not in seen:
            seen.add(p["text"])
            unique.append(p)
    data = [features(p) for p in unique]
    min_words = args.min_words if args.min_words is not None else 3 if args.source == "messages" else 12
    data = [d for d in data if d["words"] >= min_words]
    all_langs = Counter(d["lang"] for d in data)
    if args.lang:
        data = [d for d in data if d["lang"] == args.lang]
    if all(d["date"] for d in data):
        data.sort(key=lambda d: d["date"], reverse=True)
    if args.last:
        data = data[: args.last]
    if not data:
        sys.exit(f"Nothing to measure: {total} texts found, none with at least {min_words} words"
                 + (f" in language '{args.lang}'" if args.lang else "") + ". For shorter texts add --min-words 1.")
    n = len(data)
    posts_mode = args.source == "posts"
    sl = [x for d in data for x in d["sents"]]
    share = lambda key: sum(bool(d[key]) for d in data)
    langs = Counter(d["lang"] for d in data)
    wc = sorted(d["words"] for d in data)
    lo, hi = (wc[0], wc[-1]) if n < 5 else (wc[int(0.1 * (n - 1))], wc[-1 - int(0.1 * (n - 1))])

    out = [f"# Measured from {n} texts ({args.source})", ""]
    if total != n:
        out.append(f"Found {total}, left out {total - n}: empty, duplicate, under {min_words} words, or filtered.")
    if any(d["date"] for d in data):
        ds = sorted(d["date"] for d in data if d["date"])
        day, times = Counter(filter(None, map(weekday, ds))).most_common(1)[0] if any(map(weekday, ds)) else ("", 0)
        out.append(f"Dates: {ds[0]} to {ds[-1]}."
                   + (f" Most often on a {day} ({times} of {len(ds)})." if times >= 5 and times * 2 >= len(ds) else ""))
    if n < 5:
        out.append("Fewer than 5 texts: treat every line below as a guess and confirm it.")
    out += ["", "## Numbers", f"- Language: {', '.join(f'{k} {v}' for k, v in langs.most_common())}",
            f"- Length: usually {lo} to {hi} words, middle {med(wc)}",
            f"- Sentences: middle {med(sl)} words. {pct(sum(x <= 4 for x in sl), len(sl))} have 4 words or fewer, "
            f"{pct(sum(x >= 20 for x in sl), len(sl))} have 20 or more"]
    if args.source == "speech":
        out.append("- Sentence figures come from the transcript's punctuation, not from the voice. Ignore them.")
    if posts_mode:
        out += [f"- Paragraphs per post: {med([d['paras'] for d in data])}, sentences per paragraph: "
                f"{med([x for d in data for x in d['sent_per_para']])}",
                f"- First sentence: middle {med([len(words(first_sentence(d['first']))) for d in data])} words. "
                + ", ".join(f"{k} {v}x" for k, v in Counter(opening_kind(first_sentence(d["first"])) for d in data).most_common()),
                "- Last line: " + ", ".join(f"{k} {v}x" for k, v in Counter(ending_kind(d["last"]) for d in data).most_common())]
    out += ["", "## Habits (in how many texts)"]
    for key, label in (("lower", "sentences start in lower case"), ("dash", "dash used as a pause"), ("excl", "exclamation mark"),
                       ("quest", "question"), ("ell", "trailing dots"), ("brackets", "side remark in brackets"), ("emoji", "emoji"),
                       ("tags", "hashtags"), ("list", "list"), ("link", "link"), ("number", "a number"), ("i", "I / my"),
                       ("we", "we / our"), ("runs", "three very short sentences in a row")):
        out.append(f"- {label}: {share(key)} of {n}")
    cp = catchphrases(data)
    if cp:
        out += ["", "## Wording that comes back", "Topic words or real habits? Look before you call it a catchphrase.",
                "- " + ", ".join(f"\"{g}\" ({c})" for g, c in cp)]
    if posts_mode:
        out += ["", "## First and last lines, word for word"]
        for d in data[:20]:
            out.append(f"- {d['date'] + ' ' if d['date'] else ''}FIRST: {cut(d['first'])}\n  LAST: {cut(d['last'])}")

    if n >= 10 and all(d["date"] for d in data):
        k = max(3, n // 3)
        new, old = data[:k], data[-k:]
        out += ["", f"## Change over time (newest {k} against oldest {k})"]
        for label, f in (("words per text", lambda g: med([d["words"] for d in g])),
                         ("words per sentence", lambda g: med([x for d in g for x in d["sents"]])),
                         ("texts with a dash as a pause", lambda g: sum(d["dash"] for d in g)),
                         ("texts with emoji", lambda g: sum(bool(d["emoji"]) for d in g)),
                         ("texts in lower case", lambda g: sum(d["lower"] for d in g)),
                         ("stock phrases", lambda g: sum(len(d["stock"]) for d in g))):
            out.append(f"- {label}: {f(old)} before, {f(new)} now")

    ask = []
    used = Counter(p for d in data for p in d["stock"])
    suspicious = [d for d in data if len(d["stock"]) + d["dash"] + bool(d["runs"]) >= 2]
    if suspicious:
        ask.append(f"{len(suspicious)} of {n} texts carry several patterns that AI tools like. That proves nothing. "
                   "Ask which ones were typed by hand, and measure only those. They start with:\n"
                   + "\n".join(f"  - {cut(d['first'], 80)}" for d in suspicious[:6]))
    if used:
        ask.append("Stock phrases found: " + ", ".join(f"\"{p}\" ({c})" for p, c in used.most_common(10))
                   + ". Keep or ban? For each one to keep, add \"- allow: phrase\".")
    if 0 < share("dash") and posts_mode:
        ask.append(f"A dash as a pause appears in {share('dash')} of {n}. A habit of theirs, or left over from an AI tool?")
    if 0 < share("runs") < n * 0.5 and posts_mode:
        ask.append("Some texts stack very short sentences. On purpose? Example: " + cut(next(d["runs"][0] for d in data if d["runs"]), 100))
    if len([l for l, c in all_langs.items() if l != "?" and c >= 2]) > 1 and not args.lang:
        ask.append("More than one language. Measure each one alone with --lang, and ask which language is for whom.")
    if ask:
        out += ["", "## Ask the person"] + [f"- {a}" for a in ask]

    main = langs.most_common(1)[0][0]
    out += ["", "## Checker settings", "Copy this block into voice.md, then correct it with the person.", ""]
    out.append(f"- language: {main}")
    if posts_mode:
        half = lambda key: share(key) >= n * 0.5
        mt = sorted(d["tags"] for d in data)[int(0.9 * (n - 1))]
        out += [f"- words: {lo}-{hi}", f"- sentence_words: {med(sl)}",
                f"- case: {'lower' if half('lower') else 'normal'}",
                f"- dash: {'ok' if share('dash') >= n * 0.3 else 'never'}",
                f"- exclamation: {'ok' if share('excl') >= max(1, n * 0.1) else 'never'}",
                f"- emoji: {'ok' if share('emoji') >= max(1, n * 0.1) else 'never'}",
                f"- hashtags: {mt}",
                f"- short_runs: {'ok' if half('runs') else 'never'}"]
    else:
        out += ["- dash: never", "- short_runs: never",
                "(Length, case, emoji and hashtags are not set: messages and speech do not show how someone posts. Ask.)"]
    print("\n".join(out))


# ---------------------------------------------------------------- check

def load_voice(path):
    """ban, allow and private hold for every draft. Each "language:" line starts settings for that language."""
    cfg = {"ban": [], "allow": [], "private": [], "all": {}, "by_language": {}}
    if not path:
        return cfg
    block = cfg["all"]
    for line in re.sub(r"<!--.*?-->", "", read_text(path), flags=re.S).split("\n"):
        m = re.match(r"\s*[-*]\s*(language|words|sentence_words|case|dash|exclamation|emoji|hashtags|short_runs|ban|allow|private)"
                     r"\s*:\s*(.+?)\s*$", line, re.I)
        if m:
            key, val = m.group(1).lower(), m.group(2).strip().strip("\"'`\u201c\u201d\u201e")
            if not val:
                continue
            if key in ("ban", "allow", "private"):
                cfg[key].append(val)
            elif key == "language":
                block = cfg["by_language"].setdefault(val.lower(), {})
            else:
                block[key] = val.lower()
    return cfg


def settings_for(cfg, text):
    """The settings for the language of this text. Returns (settings, language or "?")."""
    blocks = cfg["by_language"]
    lang = next(iter(blocks)) if len(blocks) == 1 else language(text, blocks) if blocks else "?"
    return {**cfg, **cfg["all"], **blocks.get(lang, {})}, lang


def find_issues(text, cfg, facts=None, samples=()):
    """Return (level, rule, message). ERROR: fix it. CHECK: needs an answer. NOTE: just read it."""
    out = []
    add = lambda *a: out.append(a)
    cfg, lang = settings_for(cfg, text)
    if len(cfg["by_language"]) > 1 and lang == "?":
        add("CHECK", "language", "Not clear which language settings apply, so only the general ones were used.")
    allowed = [a.lower() for a in cfg["allow"]]
    lines = text.split("\n")
    no_bullets = "\n".join(LIST_LINE.sub("", l) for l in lines)
    prose = URL.sub(" ", no_bullets)

    for m in PLACEHOLDER.finditer(text):
        add("ERROR", "placeholder", f"Left open: {m.group()}. Ask for the fact or write around it.")
    for p in cfg["private"]:
        if has_name(text, p):
            add("ERROR", "private", f"On the never list: {p}")
    for p in cfg["ban"]:
        if has_phrase(text, p):
            add("ERROR", "banned word", f"They do not want this: {p}")
    for p in stock_hits(text):
        if p not in allowed:
            add("ERROR", "stock phrase", f"Reads as machine-written: \"{p}\"")
    if cfg.get("dash") != "ok":
        for m in DASH.finditer(prose):
            add("ERROR", "dash", "Dash as a pause: ..." + prose[max(0, m.start() - 25):m.end() + 25].replace("\n", " ").strip() + "...")
    if cfg.get("short_runs") != "ok":
        for r in short_runs(text):
            add("ERROR", "chopped", f"Very short sentences in a row: {cut(r, 90)} Would they say this in one breath? Then write one sentence.")
    if cfg.get("exclamation") == "never" and "!" in prose:
        add("ERROR", "exclamation", "They do not use exclamation marks.")
    if cfg.get("emoji") == "never" and EMOJI.search(text):
        add("ERROR", "emoji", "They do not use emoji.")
    if cfg.get("hashtags", "").isdigit():
        tags = len(HASHTAG.findall(text))
        if tags > int(cfg["hashtags"]):
            add("ERROR", "hashtags", f"{tags} hashtags, they use {cfg['hashtags']} at most.")
    if re.search(r"\*\*[^*\n]+\*\*|(?m:^#{1,4} )|\[[^\]\n]+\]\(https?:", text):
        add("ERROR", "markdown", "LinkedIn shows **, # and [text](link) as plain characters.")
    if len(text) > 3000:
        add("ERROR", "too long", f"{len(text)} characters. LinkedIn allows 3000.")
    cl = content_lines(text)
    if cl and not any(has_phrase(cl[-1], a) for a in allowed) and STOCK_ENDINGS.match(re.split(r"(?<=[.!?])\s+", cl[-1])[-1]):
        add("ERROR", "stock ending", f"Anyone could end like this: {cut(cl[-1], 80)}")

    if cfg.get("case") in ("lower", "normal") and len(sentences(text)) >= 3 and is_lower(text) != (cfg["case"] == "lower"):
        add("CHECK", "case", f"They write in {cfg['case']} case, this draft does not.")
    for line in lines:
        for s in re.split(r"(?<=[.!?])\s+(?!\S{0,40}$)", line):
            m = REVEAL.search(s)
            if m and len(words(m.group(2))) <= 5:
                add("CHECK", "reveal", f"Dramatic reveal? {cut(s.strip(), 90)}")
    for m in CONTRAST.finditer(prose):
        add("CHECK", "contrast", f"\"Not X but Y\": {cut(m.group().strip(), 90)}. Keep it only if someone really believes X.")
    claims = sorted({m.group().lower() for m in CLAIMS.finditer(prose)})
    if claims:
        add("CHECK", "claims", "True as written, and who says so? " + ", ".join(claims))
    if facts is not None:
        spoken = language(text)
        out += number_issues(text, facts, lang if spoken == "?" else spoken)
    if re.search(r"[\w.+-]+@[\w-]+\.\w{2,}|(?<![\d.,])(?:\+\d|0\d)[\d ()/-]{6,}\d", URL.sub(" ", text)):
        add("CHECK", "contact", "Looks like an email address or phone number. Meant to be public?")

    draft_grams = [w.lower() for w in words(text)]
    grams = {" ".join(draft_grams[i:i + 8]) for i in range(len(draft_grams) - 7)}
    first3 = [w.lower() for w in words(cl[0])[:3]] if cl else []
    for s in samples:
        sw = [w.lower() for w in words(s)]
        if sw and sw == draft_grams:
            add("CHECK", "recycled", "This is an older post of theirs, word for word. Post it again on purpose?")
            continue
        same = next((g for g in (" ".join(sw[i:i + 8]) for i in range(len(sw) - 7)) if g in grams), None)
        if same:
            add("CHECK", "recycled", f"Same wording as an older post: \"{same}\"")
        sl = content_lines(s)
        if len(first3) == 3 and sl and [w.lower() for w in words(sl[0])[:3]] == first3:
            add("NOTE", "same opening", f"An older post starts the same way: {cut(sl[0], 80)}")

    f = FRESH.search(prose)
    if f:
        add("NOTE", "freshness", f"\"{f.group()}\": still true on the day it goes out?")
    opener = len(words(first_sentence(cl[0]))) if cl else 0
    if opener > 25:
        add("NOTE", "first sentence", f"{opener} words. The feed cuts the post off after the first lines.")
    n = len(words(text))
    m = re.match(r"(\d+)\s*-\s*(\d+)", cfg.get("words", ""))
    if m and not int(m.group(1)) * 0.6 <= n <= int(m.group(2)) * 1.4:
        add("NOTE", "length", f"{n} words, they usually write {cfg['words']}.")
    try:
        usual = float(cfg.get("sentence_words", ""))
    except ValueError:
        usual = 0
    now = med([len(words(s)) for s in sentences(text)])
    if usual and n >= 40 and not usual * 0.6 <= now <= usual * 1.6:
        add("NOTE", "rhythm", f"Sentences have {now} words in the middle, theirs have {usual}.")
    return list(dict.fromkeys(out))


def check(args):
    text = clean(sys.stdin.read() if args.draft == "-" else read_text(args.draft))
    if not text:
        sys.exit("The draft is empty.")
    cfg = load_voice(args.voice)
    facts = "\n".join(read_text(f) for f in args.facts) if args.facts else None
    samples = [p["text"] for p in load_posts([args.samples])] if args.samples else []
    issues = find_issues(text, cfg, facts, samples)
    for level in ("ERROR", "CHECK", "NOTE"):
        for lv, rule, msg in issues:
            if lv == level:
                print(f"{lv:5}  {rule}: {msg}")
    errors = sum(i[0] == "ERROR" for i in issues)
    cl = content_lines(text) or [text]
    print(f"\n{len(words(text))} words, {len(text)} characters, {errors} to fix.")
    print(f"Opening alone: {cut(cl[0], 220)}\n  Does a stranger know what this is about and why to care?")
    print(f"Ending alone: {cut(cl[-1], 220)}\n  Would it fit under someone else's post? Then cut it.")
    return 1 if errors else 0


def calibrate(args):
    cfg = load_voice(args.voice)
    dated = load_posts([args.samples])
    posts = [p["text"] for p in dated]
    if not posts:
        sys.exit("No posts found.")
    exposed = [(p, names) for p in dated if (names := [x for x in cfg["private"] if has_name(p["text"], x)])]
    if exposed:
        print(f"{len(exposed)} of {len(posts)} posts hold a name from the never list. Replace the name in samples.md, "
              "and tell the person if the post may still be online:")
        for p, names in exposed:
            print(f"- {p['date'] + ' ' if p['date'] else ''}{cut((content_lines(p['text']) or [p['text']])[0], 80)} ({', '.join(names)})")
        print()
    hits, example = Counter(), {}
    for t in posts:
        found = [(r, m) for lv, r, m in find_issues(t, cfg) if lv == "ERROR" and r != "private"]
        for r, m in found:
            example.setdefault(r, m)
        hits.update({r for r, _ in found})
    if not hits:
        print(f"No rule flags their own {len(posts)} posts. The settings fit.")
        return 0
    print(f"Rules that flag the person's own posts ({len(posts)} read). Their writing is right: "
          "loosen the setting, add an allow line, or ask whether they left this habit behind.\n")
    for rule, c in hits.most_common():
        print(f"- {rule}: {c} of {len(posts)}. {example[rule]}")
    return 0


def main():
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure", help="measure how a person writes")
    m.add_argument("files", nargs="+", help=".txt or .md with --- between texts, Shares.csv, or a folder")
    m.add_argument("--source", choices=("posts", "messages", "speech"), default="posts")
    m.add_argument("--lang", help="only this language: " + ", ".join(FUNCTION_WORDS))
    m.add_argument("--since", help="only texts from this date on, YYYY-MM-DD")
    m.add_argument("--last", type=int, help="only the newest N")
    m.add_argument("--min-words", type=int, help="ignore shorter texts (default 12, messages 3)")
    c = sub.add_parser("check", help="check a draft")
    c.add_argument("draft", help="text file, or - to read from standard input")
    c.add_argument("--voice", help="voice.md with the checker settings")
    c.add_argument("--facts", nargs="*", help="files that hold the confirmed facts, for example material.md")
    c.add_argument("--samples", help="samples.md, to notice recycled wording")
    k = sub.add_parser("calibrate", help="run the rules on the person's own posts")
    k.add_argument("samples")
    k.add_argument("--voice")
    args = ap.parse_args()
    return {"measure": measure, "check": check, "calibrate": calibrate}[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
