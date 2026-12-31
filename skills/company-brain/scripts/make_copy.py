#!/usr/bin/env python3
"""Turn a company brain folder into one copy to read on a phone or print.

  python3 make_copy.py FOLDER [-o OUTPUT.html]

Puts all pages for people into one HTML file, each on its own sheet. The rules for the AI
(AGENTS.md, CLAUDE.md) and the folder with notes stay out. File names in the text become
the titles of the pages, and dates such as 2030-04-08 are written the way people read them.
If Chrome, Chromium or Edge is installed, a PDF is made next to it. Otherwise open the HTML
file in a browser and print it.

Reads the folder, writes only the copy. Sends nothing. Needs no extra packages.
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ORDER = ["COMPANY.md", "FIRMA.md", "recipes", "rezepte", "FACTS.md", "ZAHLEN.md",
         "STATUS.md", "STAND.md", "DECISIONS.md", "ENTSCHEIDUNGEN.md"]
MONTHS = ("January February March April May June July August September October November December").split()
CSS = """
@page { size: A4; margin: 12mm 15mm }
body { font: 11pt/1.38 -apple-system, "Segoe UI", Roboto, Arial, sans-serif; color: #111; max-width: 42em; margin: 0 auto; padding: 1em }
section + section { border-top: 1px solid #999; margin-top: 2em; padding-top: 1em }
h1 { font-size: 1.5em; margin: 0 0 .4em } h2 { font-size: 1.12em; margin: 1em 0 .25em } h3 { font-size: 1em; margin: .8em 0 .2em }
p, ul, ol, blockquote, table { margin: .3em 0 } ul, ol { padding-left: 1.3em } li { margin: .12em 0 }
blockquote { border-left: 3px solid #999; padding-left: .8em; margin-left: 0 }
table { border-collapse: collapse; width: 100%; font-size: .94em } th, td { border: 1px solid #bbb; padding: .25em .45em; text-align: left; vertical-align: top; overflow-wrap: anywhere }
h1, h2, h3 { break-after: avoid } tr, li, blockquote { break-inside: avoid }
.note { font-size: .82em; color: #555 }
@media print { body { max-width: none; padding: 0; font-size: 10pt; line-height: 1.3 } h2 { margin-top: .7em } section + section { border: 0; margin: 0; padding: 0; break-before: page } }
"""


def human_date(match, german):
    try:
        day = date(*map(int, match.groups()))
    except ValueError:
        return match.group()
    return f"{day:%d.%m.%Y}" if german else f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def inline(text):
    """Escape the text, then turn the few marks these pages use into HTML."""
    parts = []
    for i, piece in enumerate(re.split(r"`([^`]*)`", text)):
        piece = html.escape(piece, quote=False)
        if i % 2 == 0:
            piece = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|mailto:[^)\s]+)\)",
                           lambda m: '<a href="{}">{}</a>'.format(m[2].replace('"', '&quot;'), m[1]), piece)
            piece = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", piece)
            piece = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", piece)
            piece = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", piece)
        parts.append(piece)
    return "".join(parts)


def cells(line):
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [inline(c.strip().replace("\\|", "|")) for c in re.split(r"(?<!\\)\|", line)]


def to_html(text):
    out, lines, i = [], text.splitlines(), 0
    item = re.compile(r"(\s*)([-*+]|\d+[.)])\s+(.*)")
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif re.match(r"#{1,6} ", line):
            level = min(len(line) - len(line.lstrip("#")), 3)
            out.append(f"<h{level}>{inline(line.lstrip('#').strip())}</h{level}>")
            i += 1
        elif line.startswith(">"):
            block = []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            # In a sample message every line break counts.
            paragraphs = re.split(r"\n\s*\n", "\n".join(block).strip())
            out.append("<blockquote>" + "".join(
                p if p.startswith("<ul>") else f"<p>{p}</p>" for p in
                (to_html(q) if re.match(r"\s*[-*] ", q) else inline(q).replace("\n", "<br>") for q in paragraphs)) + "</blockquote>")
        elif line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if not re.fullmatch(r"[\s|:-]+", lines[i]):
                    rows.append(cells(lines[i]))
                i += 1
            for n, row in enumerate(rows):
                tag = "th" if n == 0 else "td"
                rows[n] = "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in row) + "</tr>"
            out.append("<table>" + "".join(rows) + "</table>")
        elif item.match(line):
            items, kind = [], "ol" if item.match(line)[2][0].isdigit() else "ul"
            while i < len(lines):
                match = item.match(lines[i])
                if match and not match[1] and (match[2][0].isdigit()) != (kind == "ol"):
                    break
                if match:
                    items.append(["&ndash; " if match[1] else "", match[3]])
                elif lines[i].strip() and lines[i][0] in " \t":
                    items[-1][1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            out.append(f"<{kind}>" + "".join(f"<li>{mark}{inline(t)}</li>" for mark, t in items) + f"</{kind}>")
        else:
            block = []
            while i < len(lines) and lines[i].strip() and not re.match(r"#{1,6} |>|\s*\||[-*+] |\d+[.)] ", lines[i]):
                block.append(inline(lines[i].strip()))
                i += 1
            if not block:  # a line that only looks like a mark
                block, i = [inline(line.strip())], i + 1
            out.append("<p>" + "<br>".join(block) + "</p>")
    return "\n".join(out)


def pages_of(root):
    for name in ORDER:
        path = root / name
        if path.is_dir():
            yield from sorted(path.glob("*.md"))
        elif path.is_file():
            yield path


def find_browser():
    names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"]
    places = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for base in filter(None, (os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"))):
        places += [os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                   os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")]
    return next((p for p in places if os.path.exists(p)), None) or next(filter(None, map(shutil.which, names)), None)


def make_pdf(source, target):
    """Print with a browser that is already there, in a throwaway profile. Return the number of printed sides or None."""
    browser = find_browser()
    if not browser:
        return None
    profile = tempfile.mkdtemp()
    fresh = Path(profile) / "copy.pdf"
    try:
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
                        f"--user-data-dir={profile}", f"--print-to-pdf={fresh}", source.as_uri()],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        pass  # some versions print and then do not close
    data = fresh.read_bytes() if fresh.exists() else b""
    shutil.rmtree(profile, ignore_errors=True)  # the browser may still hold a file
    if not data.rstrip().endswith(b"%%EOF"):
        return None
    target.write_bytes(data)
    return len(re.findall(rb"/Type\s*/Page\b", data))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("-o", "--output", help="the HTML file to write (default: inside the folder)")
    parser.add_argument("--no-pdf", action="store_true", help="only write the HTML file")
    args = parser.parse_args()
    root = Path(args.folder).expanduser().resolve()
    pages = list(pages_of(root)) if root.is_dir() else []
    if not pages or pages[0].name not in ("COMPANY.md", "FIRMA.md"):
        parser.error(f"no COMPANY.md or FIRMA.md in {root}")
    german = pages[0].name == "FIRMA.md"
    texts = [re.sub(r"<!--.*?-->\s*", "", p.read_text(encoding="utf-8-sig"), flags=re.S) for p in pages]
    titles = {}
    for path, text in zip(pages, texts):
        heading = re.search(r"^# +(.+)$", text, re.M)
        titles[path.name] = heading[1].strip() if heading else path.stem
    name = titles[pages[0].name].split(":")[0]
    note = (f"Kopie vom {date.today():%d.%m.%Y}. Änderungen kommen auf die Seiten im Ordner, danach gibt es eine neue Kopie."
            if german else
            f"Copy of {date.today().day} {MONTHS[date.today().month - 1]} {date.today().year}. Changes go into the pages in the folder, then a new copy is made.")
    quote = "„{}“" if german else "“{}”"
    sections, missing = [], set()
    for path, text in zip(pages, texts):
        text = re.sub(r"\[[^\]]*\]\((?!https?:|mailto:)([^)\s]+)\)", r"\1", text)

        def title(match):
            if match[1] in titles:
                return quote.format(titles[match[1]])
            missing.add(f"{path.name} points to {match[1]}, which is not in the copy.")
            return match[0]

        text = re.sub(r"`?(?<![\w/.-])(?:(?:recipes|rezepte)/)?([\w-]+\.md)\b`?", title, text)
        # A date inside a web address stays as it is, otherwise the link breaks.
        text = re.sub(r"(?:https?://|mailto:)[^\s|)>\]]+|(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)",
                      lambda m: human_date(m, german) if m[1] else m[0], text)
        sections.append(f"<section>\n{to_html(text)}\n</section>")
    sections[0] = sections[0].replace("</h1>", f'</h1>\n<p class="note">{note}</p>', 1)
    output = Path(args.output).expanduser().resolve() if args.output else root / (
        re.sub(r"[^\w -]", "", name).strip() + (" zum Lesen.html" if german else " to read.html"))
    output.write_text(
        f'<!doctype html>\n<html lang="{"de" if german else "en"}">\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{html.escape(name)}</title>\n'
        f"<style>{CSS}</style>\n" + "\n".join(sections) + "\n</html>\n", encoding="utf-8")
    print(f"Wrote {output}")
    for line in sorted(missing):
        print(f"LOOK {line}")
    if not args.no_pdf:
        pdf = output.with_suffix(".pdf")
        sheets = make_pdf(output, pdf)
        if sheets:
            print(f"Wrote {pdf}, {sheets} printed side{'s' * (sheets != 1)}.")
        else:
            print("No PDF: no browser found that can print it. Open the HTML file and print it from there.")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
