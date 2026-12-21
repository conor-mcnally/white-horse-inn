#!/usr/bin/env python3
"""Read the cocktails out of the No.55 drinks list PDF into content/no55_cocktails.json.

GitHub runs this (.github/workflows/cocktails.yml) whenever a menu is uploaded in the
admin. It only does anything when the drinks list PDF is new or has changed since it
was last read, so changes made by hand under "No.55: Cocktails" are kept until the
next new drinks list.

How it reads the PDF: the drinks list is made from a fixed design template, and the PDF
records the font of every word. On a page (or one half of a two-page spread) whose
largest title says "Cocktails":

    bold, the usual size, at the left of a column   ->  a cocktail's name (can run over two lines)
    italic, under it                                ->  its ingredients
    bold, larger                                    ->  a section heading ("Margarita Classics")
    bold, smaller, with a £ in it                   ->  the price line ("All cocktails £10")
    bold, centred rather than lined up in a column  ->  the note at the bottom

Columns are read left to right, each from top to bottom.

If anything on the page doesn't fit that pattern, it changes nothing and exits with an
error. The website keeps the list it has, and the failed run shows as a red cross in
GitHub Actions and in the `sites` dashboard.

    python3 scripts/read_cocktails.py              # update the list if the drinks list changed
    python3 scripts/read_cocktails.py --check      # read the PDF and show the result; write nothing
    python3 scripts/read_cocktails.py --force      # re-read even if the PDF hasn't changed
    python3 scripts/read_cocktails.py --check --pdf other.pdf
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MENUS = ROOT / "content" / "menus.json"
LIST = ROOT / "content" / "no55_cocktails.json"
MENU_KEY = "no55_drinks"      # which entry in menus.json is the drinks list
TITLE_WORD = "COCKTAIL"       # a page (or half-spread) is read when its title contains this
MAX_COCKTAILS = 80
ALIGN = 2.5                   # points: how close to a column's left edge counts as lined up


class Unreadable(Exception):
    """The PDF doesn't follow the template closely enough to trust what was read."""


# ---------- reading the PDF ----------

def style(fontname):
    """'ABCDEF+Raleway-MediumItalic' -> 'italic' / 'bold' / 'other'."""
    name = fontname.split("+")[-1].lower()
    italic = "italic" in name or "oblique" in name
    bold = any(w in name for w in ("bold", "black", "heavy", "semibold", "demi"))
    if italic and not bold:
        return "italic"
    if bold and not italic:
        return "bold"
    return "other"


def runs_of(page):
    """The page's words joined into runs: same line, same font and size, next to each other."""
    words = page.extract_words(extra_attrs=["fontname", "size"])
    words.sort(key=lambda w: w["top"])
    rows = []
    for w in words:
        if rows and w["top"] - rows[-1][0]["top"] <= 2.5:
            rows[-1].append(w)
        else:
            rows.append([w])
    runs = []
    for row in rows:
        last = None
        for w in sorted(row, key=lambda w: w["x0"]):
            key = (style(w["fontname"]), round(w["size"], 1))
            if last and last["key"] == key and 0 <= w["x0"] - last["x1"] < w["size"] * 1.2:
                last["text"] += " " + w["text"]
                last["x1"] = w["x1"]
            else:
                last = dict(text=w["text"], x0=w["x0"], x1=w["x1"], top=w["top"], key=key)
                runs.append(last)
    return runs


def regions(pdf):
    """Each page, or each half of a two-page spread (a page much wider than it is tall)."""
    for number, page in enumerate(pdf.pages, 1):
        if page.width > page.height * 1.2:
            mid = page.width / 2
            yield f"page {number} (left)", page.crop((0, 0, mid, page.height))
            yield f"page {number} (right)", page.crop((mid, 0, page.width, page.height))
        else:
            yield f"page {number}", page


def read_region(where, runs):
    """The cocktails in one cocktail page or half-spread, or None if it isn't one."""
    if not runs:
        return None
    biggest = max(r["key"][1] for r in runs)
    title = " ".join(r["text"] for r in runs if r["key"][1] == biggest)
    if TITLE_WORD not in title.upper():
        return None
    body = [r for r in runs if r["key"][1] != biggest]
    if not any(r["key"][0] == "italic" for r in body):
        return None  # e.g. the cover, "Cocktails • Gins • Wines": no ingredients, so not a cocktail list
    bold = [r for r in body if r["key"][0] == "bold"]
    if not bold:
        raise Unreadable(f"{where} is titled '{title}' but has no cocktail names in bold")
    name_size = collections.Counter(r["key"][1] for r in bold).most_common(1)[0][0]

    # Columns: the left edges that names and ingredients line up on.
    starts = collections.Counter(round(r["x0"]) for r in body
                                 if r["key"] in (("bold", name_size), ("italic", name_size)) or r["key"][0] == "italic")
    edges = []
    for x, n in sorted(starts.items()):
        if n >= 2 and not (edges and x - edges[-1] <= ALIGN * 2):
            edges.append(x)
    if not edges:
        raise Unreadable(f"{where}: couldn't find the columns (the names and ingredients don't line up)")

    def column_at(x):
        return max((e for e in edges if e <= x + ALIGN), default=edges[0])

    def lined_up(r):
        return any(abs(r["x0"] - e) <= ALIGN for e in edges)

    columns = collections.defaultdict(list)
    prices, notes = [], []
    for r in body:
        kind, size = r["key"]
        if kind == "bold" and size > name_size + 0.5:
            columns[column_at((r["x0"] + r["x1"]) / 2)].append(("heading", r))
        elif kind == "bold" and size < name_size - 0.5 and "£" in r["text"]:
            prices.append(r["text"])
        elif kind == "bold" and abs(size - name_size) <= 0.5:
            columns[column_at(r["x0"])].append(("name", r) if lined_up(r) else ("note", r))
        elif kind == "italic" and lined_up(r):
            columns[column_at(r["x0"])].append(("ingredients", r))
        else:
            raise Unreadable(f"{where}: don't know what this is, so stopped rather than guess: '{r['text']}'")

    cocktails = []
    for edge in sorted(columns):
        # Join each run onto the one above when they're the same kind and close together.
        items = []
        for kind, r in sorted(columns[edge], key=lambda item: item[1]["top"]):
            if kind == "note":
                notes.append(r)
                continue
            if items and items[-1][0] == kind and r["top"] - items[-1][2] <= r["key"][1] * 2:
                text = items[-1][1]
                items[-1] = (kind, text[:-1] + r["text"] if text.endswith("-") else text + " " + r["text"], r["top"])
            else:
                items.append((kind, r["text"], r["top"]))
        section = ""
        for kind, text, _ in items:
            if kind == "heading":
                section = text
            elif kind == "name":
                cocktails.append(dict(name=text, ingredients="", section=section))
                section = ""
            elif not cocktails or cocktails[-1]["ingredients"]:
                raise Unreadable(f"{where}: found ingredients with no cocktail name above them: '{text}'")
            else:
                cocktails[-1]["ingredients"] = text
        if section:
            raise Unreadable(f"{where}: the heading '{section}' has no cocktails under it")
    notes.sort(key=lambda r: r["top"])
    return dict(cocktails=cocktails, prices=prices, note=" ".join(r["text"] for r in notes))


def read(pdf_path):
    import pdfplumber  # only needed when there's a new drinks list to read

    found = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for where, region in regions(pdf):
                result = read_region(where, runs_of(region))
                if result:
                    found.append(result)
    except Unreadable:
        raise
    except Exception as e:  # a damaged or unusual PDF
        raise Unreadable(f"couldn't open the PDF: {e}") from e
    if not found:
        raise Unreadable(f"no page titled '{TITLE_WORD.title()}s' was found")

    cocktails = [c for f in found for c in f["cocktails"]]
    prices = list(dict.fromkeys(p for f in found for p in f["prices"]))
    notes = list(dict.fromkeys(f["note"] for f in found if f["note"]))
    if len(prices) > 1:
        raise Unreadable(f"found different price lines: {prices}")
    if not cocktails:
        raise Unreadable("the cocktail page has no cocktails on it")
    if len(cocktails) > MAX_COCKTAILS:
        raise Unreadable(f"found {len(cocktails)} cocktails, more than the {MAX_COCKTAILS} that seems sensible")
    seen = set()
    for c in cocktails:
        if not c["ingredients"]:
            raise Unreadable(f"'{c['name']}' has no ingredients under it")
        if len(c["name"]) > 60 or len(c["ingredients"]) > 300:
            raise Unreadable(f"'{c['name'][:60]}' is much longer than a cocktail name or ingredient list")
        if c["name"].casefold() in seen:
            raise Unreadable(f"'{c['name']}' appears twice")
        seen.add(c["name"].casefold())
    return dict(
        price=sentence(prices[0]) if prices else "",
        cocktails=[dict(name=titled(c["name"]), ingredients=c["ingredients"],
                        section=titled(c["section"])) for c in cocktails],
        footnote=sentence(" ".join(notes), end="."),
    )


# ---------- tidying text set in capitals ----------

SMALL = {"and", "of", "the", "with", "a", "de", "du", "la", "le", "on", "in", "or"}


def titled(text):
    """'NO.55 SIGNATURE' -> 'No.55 Signature'. Text not all in capitals is left as it is."""
    if text != text.upper():
        return text
    words = []
    for i, w in enumerate(text.split()):
        if i and w.lower() in SMALL:
            words.append(w.lower())
        else:
            words.append(re.sub(r"[^\W_][^\s\-&/]*", lambda m: m.group(0)[0] + m.group(0)[1:].lower(), w))
    return " ".join(words)


def sentence(text, end=""):
    """'ALL COCKTAILS £10' -> 'All cocktails £10'. Text not all in capitals is left as it is."""
    text = text.strip()
    if not text:
        return ""
    if text == text.upper():
        text = text.lower()
        text = re.sub(r"(^|[.!?]\s+)(\w)", lambda m: m.group(1) + m.group(2).upper(), text)
        text = re.sub(r"\b(\w)(?=\S*\d)", lambda m: m.group(1).upper(), text)  # no.55 -> No.55
    if end and text[-1] not in ".!?":
        text += end
    return text


# ---------- updating the list ----------

def report(message, ok):
    print(message, file=sys.stdout if ok else sys.stderr)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(message + "\n")
    if not ok and os.environ.get("GITHUB_ACTIONS"):
        print("::error title=Cocktail list not updated::" + message.replace("\n", " "))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="read and show the result; change nothing")
    parser.add_argument("--force", action="store_true", help="re-read even if the drinks list hasn't changed")
    parser.add_argument("--pdf", help="read this PDF instead of the one set in content/menus.json")
    args = parser.parse_args()

    link = (json.loads(MENUS.read_text(encoding="utf-8")).get(MENU_KEY) or "").strip()
    if args.pdf:
        pdf, link = Path(args.pdf), args.pdf
    elif link:
        pdf = ROOT / link.lstrip("/")
    else:
        report("No No.55 drinks list is set under Menus, so the cocktail list was left as it is.", True)
        return 0
    if not pdf.is_file():
        report(f"The drinks list is set to {link}, but that file isn't in the menus folder.", False)
        return 1

    source = "{} sha256:{}".format(link, hashlib.sha256(pdf.read_bytes()).hexdigest())
    current = json.loads(LIST.read_text(encoding="utf-8")) if LIST.exists() else {}
    if current.get("source") == source and not (args.force or args.check):
        print("The drinks list hasn't changed since it was last read; the cocktail list was left as it is.")
        return 0

    try:
        menu = read(pdf)
    except Unreadable as e:
        report(f"Couldn't read the cocktails from {pdf.name}: {e}.\n\n"
               "Nothing was changed: the website still shows the previous cocktails. They can be "
               "updated by hand in the admin under **No.55: Cocktails**.", False)
        return 1

    # Keep cocktails the owner switched off switched off, if they're still on the new menu.
    hidden = {c.get("name", "").casefold() for c in current.get("cocktails") or [] if c.get("show") is False}
    updated = dict(
        price=menu["price"],
        cocktails=[dict(name=c["name"], ingredients=c["ingredients"], price="", section=c["section"],
                        show=c["name"].casefold() not in hidden) for c in menu["cocktails"]],
        footnote=menu["footnote"],
        source=source,
    )
    names = [c["name"] + (f"  [section: {c['section']}]" if c["section"] else "") + ("" if c["show"] else "  (hidden)")
             for c in updated["cocktails"]]
    listing = f"Price line: {updated['price'] or '(none)'}\n" + "\n".join("- " + n for n in names) + \
              f"\nNote: {updated['footnote'] or '(none)'}"
    if args.check:
        print(f"Read {len(names)} cocktails from {pdf.name} (nothing written):\n{listing}")
        return 0
    if {k: v for k, v in current.items() if k != "source"} == {k: v for k, v in updated.items() if k != "source"}:
        message = f"Read {pdf.name}: the cocktails are the same as on the website already."
    else:
        message = f"Updated the cocktail list from {pdf.name} ({len(names)} cocktails):\n\n{listing}"
    LIST.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report(message, True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
