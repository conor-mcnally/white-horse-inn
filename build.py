#!/usr/bin/env python3
"""Build the White Horse Inn website.

Reads the page templates in src/ and the editable content in content/*.json
(the files the owner changes through Pages CMS), and writes the finished site
to _site/. Uses only the Python standard library.

    python3 build.py            build into _site/
    python3 build.py --serve    build, then preview at http://localhost:8000
    python3 build.py --preview  concept-preview build: a "not the official website"
                                strip on every page and hidden from search engines.
                                Used by the GitHub Pages copy until the owner approves it.
"""

import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
CONTENT = ROOT / "content"
OUT = ROOT / "_site"
STATIC_DIRS = ["css", "js", "images", "menus"]
CMS_URL = "https://app.pagescms.org"
OFFICIAL_SITE = "https://www.whitehorsesaintfield.com"
PREVIEW = "--preview" in sys.argv

# Where the owner's uploads live, and the only file types the site will link to.
UPLOAD_DIRS = ["images", "menus"]
SAFE_UPLOAD_TYPES = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif"}

# The regular menus, each with its own upload box in the admin: (content key, title, description).
REGULAR_MENUS = [
    ("all_day", "All Day Menu", "Served every day"),
    ("gluten_free", "Gluten Intolerance Menu", "Gluten-free dishes"),
    ("cocktails", "Cocktails", "Classics & house creations"),
    ("wine_list", "Wine List", "By the glass & bottle"),
    ("flaming_crust", "The Flaming Crust", "Wood-fired pizza menu"),
    ("no55_food", "No.55 Food", "Small plates to share"),
    ("no55_drinks", "No.55 Drinks", "Cocktails, wine & beer"),
]

PAGES = {
    "index": ("The White Horse Inn | Saintfield, Co Down",
              "Historic inn in the heart of Saintfield, home to a gastro pub and restaurant, the Flaming Crust wood-fired pizzeria and No.55 cocktail bar.", ""),
    "about": ("About Us | The White Horse Inn, Saintfield",
              "Award-winning real ale pub and sixty-seat restaurant in Saintfield, Co Down. Our story and frequently asked questions.", ""),
    "menus": ("Menus | The White Horse Inn, Saintfield",
              "All day menu, Christmas menu, gluten-free menu, cocktails and wine list at the White Horse Inn, Saintfield.", ""),
    "flaming-crust": ("The Flaming Crust | Wood-fired Pizza, Saintfield",
                      "Wood-fired pizza in the basement of the White Horse Inn, Saintfield. Midweek pizza offers, eat in or take away.", "theme-crust"),
    "no55": ("No.55 | Cocktails & Small Plates, Saintfield",
             "No.55 at the White Horse Inn, Saintfield: a relaxed cocktail bar with house signatures, margarita classics, gin serves and small sharing plates. Walk-ins only.", "theme-no55"),
    "gallery": ("Gallery | The White Horse Inn, Saintfield",
                "Photos of the White Horse Inn, our food, the Flaming Crust and No.55.", ""),
    "contact": ("Contact Us | The White Horse Inn, Saintfield",
                "Find the White Horse Inn at 49-53 Main Street, Saintfield, BT24 7AB. Call (028) 9751 1143.", ""),
}

HOURS_LABELS = {
    "bar": "The Bar",
    "restaurant": "Restaurant",
    "flaming_crust": "The Flaming Crust",
    "no55": "No.55",
}

warnings = []


def esc(value):
    return html.escape(str(value or "").strip(), quote=True)


def url(path):
    """Turn a CMS path like /menus/x.pdf into a link that works from any page.

    Every page sits at the site root, so a relative link works both on the
    live site and when a page is opened straight from disk.
    """
    path = str(path or "").strip()
    if not path:
        return ""
    if re.match(r"^(https?:)?//", path) or path.startswith(("mailto:", "tel:")):
        return path
    local = path.lstrip("/")
    page = local.split("#")[0]
    if page.endswith(".html") and page[:-5] in PAGES:
        return local
    # Uploaded files: only from the upload folders, and only safe types.
    # (An SVG or HTML file could carry a script, so those are never linked.)
    target = (ROOT / local).resolve()
    in_uploads = any(target.is_relative_to(ROOT / d) for d in UPLOAD_DIRS)
    if not in_uploads or target.suffix.lower() not in SAFE_UPLOAD_TYPES:
        warnings.append("not an allowed upload, link left out: " + path)
        return ""
    if not target.is_file():
        # Leave the link out rather than publish one that goes nowhere.
        warnings.append("file not found, link left out: " + path)
        return ""
    return local


def load(name):
    with open(CONTENT / (name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def rows(entries):
    """Opening-hours rows that have both days and times filled in."""
    return [r for r in (entries or []) if str(r.get("days", "")).strip() and str(r.get("times", "")).strip()]


# ---------- Renderers: one per kind of editable content ----------

def render_hours_dl(entries):
    items = "".join("<dt>{}</dt><dd>{}</dd>".format(esc(r["days"]), esc(r["times"])) for r in rows(entries))
    return "<dl>{}</dl>".format(items)


def render_hours_text(entries):
    return " · ".join("{} {}".format(esc(r["days"]), esc(r["times"])) for r in rows(entries))


def render_hours_cards(hours):
    cards = []
    for key, label in HOURS_LABELS.items():
        extra = '\n        <p class="note" style="margin-top:12px">Walk-ins only, no booking needed.</p>' if key == "no55" else ""
        cards.append(
            '      <div class="hours-card reveal">\n'
            "        <h3>{}</h3>\n        {}{}\n      </div>".format(label, render_hours_dl(hours.get(key)), extra)
        )
    return "\n".join(cards)


def render_footer_hours(hours):
    out = []
    for key in ("bar", "restaurant", "no55"):
        lines = "<br>".join("{} {}".format(esc(r["days"]), esc(r["times"])) for r in rows(hours.get(key)))
        if lines:
            out.append("          <dt>{}</dt><dd>{}</dd>".format(HOURS_LABELS[key].replace("The ", ""), lines))
    return "\n".join(out)


def render_contact_hours(hours):
    out = []
    for key, label in (("bar", "Bar"), ("restaurant", "Food"), ("no55", "No.55")):
        text = render_hours_text(hours.get(key))
        if text:
            out.append('        <li><span class="k">{}</span><span>{}</span></li>'.format(label, text))
    return "\n".join(out)


def menu_card(title, note, pdf, highlight=False):
    href = url(pdf)
    if not href or not str(title or "").strip():
        return ""
    badge = "PDF" if href.lower().endswith(".pdf") else "View"
    return (
        '      <a class="menu-card{} reveal" href="{}" target="_blank" rel="noopener">\n'
        '        <div><h3>{}</h3><small>{}</small></div><span class="pdf">{}</span>\n'
        "      </a>".format(" feature" if highlight else "", esc(href), esc(title), esc(note), badge)
    )


def render_menu_cards(menus):
    # Seasonal and extra menus (Christmas etc.) first, then the regular menus.
    cards = [menu_card(m.get("title"), m.get("note"), m.get("pdf"), bool(m.get("highlight")))
             for m in menus.get("seasonal") or []]
    cards += [menu_card(title, note, menus.get(key)) for key, title, note in REGULAR_MENUS]
    return "\n".join(c for c in cards if c)


NO55_OFFERS = """<section class="section bg-green">
  <div class="wrap">
    <div class="center narrow reveal" style="margin-bottom:44px">
      <span class="eyebrow">At No.55</span>
      <h2>Offers</h2>
    </div>
    <div class="offers">
{offers}
    </div>
  </div>
</section>
"""


# The No.55 cocktail section. It's built from content/no55_cocktails.json and sized to however many
# cocktails there are, so 2 look as deliberate as 30. With none, the section is left out entirely.
COCKTAILS_SECTION = """<section class="section bg-green cocktail-menu" id="cocktails">
  <div class="wrap center {width}">
    <span class="eyebrow">No.55 drinks</span>
    <h2>Cocktails</h2>
{body}
    <a class="btn btn-ghost" href="{pdf}" target="_blank" rel="noopener">Gins, wines &amp; full drinks list (PDF)</a>
  </div>
</section>
"""


def cocktail_columns(count):
    """One centred column for a short list, two for a normal one, three for a long one."""
    return 1 if count <= 3 else 2 if count <= 14 else 3


def render_cocktails(menu, pdf):
    """A cocktail with a "section" heading starts a new group; hidden or nameless ones are skipped."""
    groups = [["", []]]
    for d in menu.get("cocktails") or []:
        # A heading starts its section even if the cocktail carrying it is hidden,
        # so hiding that one doesn't move the rest of the section into the one above.
        heading = str(d.get("section") or "").strip()
        if heading:
            groups.append([heading, []])
        if d.get("show") is False or not str(d.get("name") or "").strip():
            continue
        price = str(d.get("price") or "").strip()
        ingredients = str(d.get("ingredients") or "").strip()
        groups[-1][1].append('        <li class="drink"><h3>{}{}</h3>{}</li>'.format(
            esc(d.get("name")),
            '<span class="drink-price">{}</span>'.format(esc(price)) if price else "",
            "<p>{}</p>".format(esc(ingredients)) if ingredients else ""))
    groups = [(title, drinks) for title, drinks in groups if drinks]
    count = sum(len(drinks) for _, drinks in groups)
    if not count:
        return ""
    cols = cocktail_columns(count)
    lists = "\n".join(
        '{}    <ul class="drinks">\n{}\n    </ul>'.format(
            '    <h3 class="drink-group-title">{}</h3>\n'.format(esc(title)) if title else "", "\n".join(drinks))
        for title, drinks in groups)
    price = str(menu.get("price") or "").strip()
    note = str(menu.get("footnote") or "").strip()
    body = "\n".join(filter(None, [
        '    <p class="cocktail-price">{}</p>'.format(esc(price)) if price else "",
        '    <div class="drink-list cols-{}">\n{}\n    </div>'.format(cols, lists),
        '    <p class="cocktail-note">{}</p>'.format(esc(note)) if note else "",
    ]))
    return COCKTAILS_SECTION.format(width="wide" if cols == 3 else "narrow", body=body, pdf=esc(pdf))


def render_offers(offers):
    out = []
    for o in offers or []:
        if not str(o.get("headline", "")).strip():
            continue
        out.append(
            '      <div class="offer reveal">\n'
            '        <span class="day">{}</span>\n'
            '        <div class="big">{}</div>\n'
            "        <p>{}</p>\n"
            "      </div>".format(esc(o.get("when")), esc(o.get("headline")), esc(o.get("details")))
        )
    return "\n".join(out)


def render_gallery(gallery):
    out = []
    for p in gallery.get("photos") or []:
        src = url(p.get("image"))
        if not src:
            continue
        cap = esc(p.get("caption"))
        out.append(
            '      <figure data-cat="{}"><img src="{}" alt="{}" loading="lazy"><figcaption>{}</figcaption></figure>'.format(
                esc(p.get("category") or "inn"), esc(src), cap, cap)
        )
    return "\n".join(out)


def render_announcement(a):
    text = str(a.get("text") or "").strip()
    if not a.get("show") or not text:
        return ""
    link = url(a.get("link"))
    more = ' <a href="{}">Find out more</a>'.format(esc(link)) if link else ""
    return '<div class="announcement" role="status"><div class="wrap">{}{}</div></div>'.format(esc(text), more)


# ---------- Build ----------

def build():
    hours, menus, offers = load("hours"), load("menus"), load("offers")
    gallery, announcement = load("gallery"), load("announcement")
    cocktails = load("no55_cocktails")

    banner = render_announcement(announcement)
    preview_strip = (
        '<div class="preview-strip">Concept redesign: not the official website. '
        '<a href="{}">Visit the real site</a></div>\n'.format(OFFICIAL_SITE) if PREVIEW else ""
    )
    tokens = {
        "announcement": preview_strip + banner,
        "robots": '<meta name="robots" content="noindex, nofollow">\n' if PREVIEW else "",
        "hours_cards": render_hours_cards(hours),
        "footer_hours": render_footer_hours(hours),
        "contact_hours": render_contact_hours(hours),
        "menu_cards": render_menu_cards(menus),
        "gallery": render_gallery(gallery),
    }
    for key in HOURS_LABELS:
        tokens["hours:" + key] = render_hours_dl(hours.get(key))
        tokens["hours_text:" + key] = render_hours_text(hours.get(key))
    for key in ("flaming_crust", "no55_food", "no55_drinks", "whats_on"):
        tokens["menu:" + key] = esc(url(menus.get(key)) or "menus.html")
    for key in ("white_horse", "flaming_crust", "no55"):
        tokens["offers:" + key] = render_offers(offers.get(key))
    # The cocktail section, and where the "Cocktail menu" buttons go: to it, or to the drinks PDF if there are no cocktails.
    tokens["no55_cocktails"] = render_cocktails(cocktails, tokens["menu:no55_drinks"])
    # The cocktails sit right under the "Creative mixology" text, so it only needs a button when they don't.
    tokens["drinks_list_button"] = ("" if tokens["no55_cocktails"] else
                                    '      <a class="btn btn-outline" href="{}" target="_blank" rel="noopener">Drinks list</a>\n'
                                    .format(tokens["menu:no55_drinks"]))
    tokens["cocktails_link"] = ('href="#cocktails"' if tokens["no55_cocktails"] else
                                'href="{}" target="_blank" rel="noopener"'.format(tokens["menu:no55_drinks"]))
    # No.55 has no offers yet, so its whole section only appears once one is added in the admin.
    tokens["offers_section:no55"] = (NO55_OFFERS.format(offers=tokens["offers:no55"])
                                     if tokens["offers:no55"] else "")

    head = (SRC / "layout" / "head.html").read_text(encoding="utf-8")
    foot = (SRC / "layout" / "foot.html").read_text(encoding="utf-8")

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    for slug, (title, desc, body_class) in PAGES.items():
        classes = " ".join(c for c in (body_class, "has-announcement" if banner else "",
                                       "has-preview" if PREVIEW else "") if c)
        page = head + (SRC / "pages" / (slug + ".html")).read_text(encoding="utf-8") + foot
        page = (page.replace("{{TITLE}}", esc(title)).replace("{{DESC}}", esc(desc))
                    .replace("{{BODYCLASS}}", classes))
        page = page.replace('<a href="{}.html">'.format(slug), '<a href="{}.html" aria-current="page">'.format(slug), 1)

        def fill(match):
            name = match.group(1)
            if name not in tokens:
                raise SystemExit("Unknown placeholder {{%s}} in src/pages/%s.html" % (name, slug))
            return tokens[name]

        page = re.sub(r"\{\{([a-z0-9_:]+)\}\}", fill, page)
        (OUT / (slug + ".html")).write_text(page, encoding="utf-8")

    def unsafe_uploads(folder, names):
        # Never publish anything from the upload folders except safe file types.
        skipped = [n for n in names if (Path(folder) / n).is_file() and Path(n).suffix.lower() not in SAFE_UPLOAD_TYPES]
        warnings.extend("not published (unsafe file type): " + str(Path(folder, n).relative_to(ROOT)) for n in skipped)
        return skipped

    for d in STATIC_DIRS:
        if (ROOT / d).exists():
            shutil.copytree(ROOT / d, OUT / d, ignore=unsafe_uploads if d in UPLOAD_DIRS else None)

    # /admin sends the owner to Pages CMS, where they sign in and edit content.
    (OUT / "admin").mkdir()
    (OUT / "admin" / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Website admin</title>'
        '<meta http-equiv="refresh" content="0; url={0}">'
        '<p>Taking you to the website editor… <a href="{0}">Continue</a></p>'.format(CMS_URL),
        encoding="utf-8",
    )

    print("Built {} pages into {}{}".format(len(PAGES), OUT.relative_to(ROOT), " (preview mode)" if PREVIEW else ""))
    for w in sorted(set(warnings)):
        print("  warning: " + w)


def serve(port=8000):
    import functools
    import http.server

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(OUT))
    print("Preview at http://localhost:{}  (Ctrl+C to stop)".format(port))
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        serve()
