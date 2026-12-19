#!/usr/bin/env python3
"""Builds /blog from the files in posts/. HeyCatch articles get redirect pages to the Know Your Lines blog.

Run: HEYCATCH_API_KEY=... python3 tools/build_blog.py
Everything under blog/ and sitemap.xml is generated. Do not edit them by hand.
"""
import hashlib, html, json, os, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://kimurascientific.com"
API = "https://api.heycatch.ai/v1/articles"
FEED_TOPIC = "Interview prep"          # topic for every HeyCatch article
FEED_HOME = "https://knowyourlines.vercel.app/blog/"   # the original copy; search engines are pointed there
FEED_NOTE = ('This article comes from <a href="https://knowyourlines.vercel.app">Know Your Lines</a>, '
             'our interview practice tool.')
esc = html.escape
# Changes whenever the stylesheet does, so browsers never pair a new page with an old stylesheet.
CSS_V = hashlib.md5((ROOT / "assets/site.css").read_bytes()).hexdigest()[:8]


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def get(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "site-blog-build"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(min(int(e.headers.get("Retry-After", "5") or 5), 60))
                continue
            sys.exit(f"HeyCatch feed returned {e.code}. Blog left as it was.")
        except OSError as e:
            sys.exit(f"HeyCatch feed did not answer ({e.__class__.__name__}). Blog left as it was.")


def feed_posts():
    fixture = os.environ.get("BLOG_FIXTURE")
    if fixture:
        return [dict(a, topic=FEED_TOPIC, note=FEED_NOTE) for a in json.load(open(fixture))]
    key = os.environ.get("HEYCATCH_API_KEY")
    if not key:
        sys.exit("HEYCATCH_API_KEY is not set. Blog left as it was.")
    q = "key=" + urllib.parse.quote(key)
    items, offset = [], 0
    while True:
        d = get(f"{API}?{q}&limit=50&offset={offset}")
        items += d.get("articles", [])
        offset += 50
        if offset >= d.get("total", 0) or not d.get("articles"):
            break
    out = []
    for it in items:
        a = get(f"{API}/{urllib.parse.quote(it['slug'], safe='')}?{q}").get("article", {})
        out.append(dict(it, **a, topic=FEED_TOPIC, note=FEED_NOTE, canonical=FEED_HOME + it["slug"]))
    return out


def local_posts():
    """posts/*.html. First line is a comment holding JSON: title, topic, date (YYYY-MM-DD), description."""
    out = []
    for f in sorted((ROOT / "posts").glob("*.html")):
        text = f.read_text()
        m = re.match(r"\s*<!--(.*?)-->", text, re.S)
        if not m:
            sys.exit(f"{f.name} needs a first-line comment with its title, topic, date and description.")
        meta = json.loads(m.group(1))
        out.append({"slug": f.stem, "title": meta["title"], "topic": meta["topic"],
                    "published_at": meta["date"], "meta_description": meta.get("description", ""),
                    "content_html": text[m.end():],
                    # A post that responds to someone else's work names it here.
                    "source": {k[7:]: meta[k] for k in meta if k.startswith("source_")} or None})
    return out


def when(p):
    raw = str(p.get("published_at") or p.get("published") or "")
    try:
        d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def clean(body):
    body = re.sub(r"(?is)<(script|style|iframe)\b.*?</\1>", "", body or "")
    body = re.sub(r"(?i)\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", body)
    return re.sub(r"(?is)<h1\b.*?</h1>", "", body, count=1)


def page(title, desc, path, body, head="", canonical=None):
    canonical = canonical or SITE + path
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#22363d">
<meta name="color-scheme" content="dark">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}{path}">
<link rel="icon" href="/favicon.png" type="image/png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Shippori+Mincho+B1:wght@400;500;600;700;800&family=EB+Garamond:ital,wght@0,400..600;1,400..600&display=swap">
<link rel="stylesheet" href="/assets/site.css?v={CSS_V}">
{head}</head>
<body>
<header><div class="wrap">
<a class="brand" href="/"><img src="/assets/kimura-mark.png" alt="" width="19" height="40">Kimura Scientific</a>
<nav aria-label="Main"><a href="/#services">Services</a><a href="/#team">Team</a><a class="keep" href="/blog/">Blog</a><a class="keep" href="/#contact">Contact</a></nav>
</div></header>
<main class="page"><div class="wrap">
{body}
</div></main>
<footer><div class="wrap"><span>&copy; {datetime.now().year} Kimura Consulting LLC</span><span>Washington, DC area</span></div></footer>
</body>
</html>
"""


def nice(d):
    try:
        d = datetime.fromisoformat(d)
        return f"{d:%B} {d.day}, {d.year}"
    except (TypeError, ValueError):
        return ""


def source_line(p, link=True):
    src = p.get("source")
    if not src:
        return ""
    title = f'<a href="{esc(src["url"])}">{esc(src["title"])}</a>' if link else esc(src["title"])
    return f'On {title}, {esc(src["org"])}, {nice(src.get("date"))}'


def meta_line(p):
    bits = []
    if p["date"]:
        bits.append(f'<time datetime="{p["date"]:%Y-%m-%d}">{p["date"]:%B} {p["date"].day}, {p["date"].year}</time>')
    bits.append(f'<a href="/blog/topic/{slugify(p["topic"])}/">{esc(p["topic"])}</a>')
    if p.get("read_time"):
        bits.append(f'{int(p["read_time"])} min read')
    return " &middot; ".join(bits)


def listing(posts, topics, current, path):
    chips = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if name == current else ""}>{esc(name)}</a>'
        for name, href in [("All", "/blog/")] + [(t, f"/blog/topic/{slugify(t)}/") for t in topics])
    rows = "".join(
        f'<li><h2><a href="/blog/{p["slug"]}/">{esc(p["title"])}</a></h2>'
        f'<p>{esc(p.get("meta_description") or "")}</p>'
        + (f'<p class="src">{source_line(p, link=False)}</p>' if p.get("source") else "")
        + f'<p class="meta">{meta_line(p)}</p></li>' for p in posts)
    body = ('<h1>Blog</h1><p class="lede">Notes on scientific computing, data science, and the other things we work on.</p>'
            + (f'<div class="chips">{chips}</div><ul class="posts">{rows}</ul>' if posts
               else '<p class="lede">No posts yet. Check back soon.</p>'))
    title = "Blog | Kimura Scientific" if current == "All" else f"{current} | Kimura Scientific blog"
    return page(title, "Articles from Kimura Scientific.", path, body)


def main():
    # HeyCatch articles live on the Know Your Lines blog. Here each one is only a redirect to it.
    feed = feed_posts()
    posts = local_posts()
    seen = set()
    for p in posts:
        p["slug"] = slugify(p["slug"])
        if not p["slug"] or p["slug"] == "topic" or p["slug"] in seen:
            sys.exit(f"Two posts share the address '{p['slug']}', or it is not usable.")
        seen.add(p["slug"])
        p["date"] = when(p)
    # Newest first. Posts published the same day fall in order of the work they respond to.
    posts.sort(key=lambda p: ((p["date"] or datetime.min.replace(tzinfo=timezone.utc)).date().isoformat(),
                              (p.get("source") or {}).get("date", "")), reverse=True)
    topics = sorted({p["topic"] for p in posts})

    out = ROOT / "blog"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    (out / "index.html").write_text(listing(posts, topics, "All", "/blog/"))
    for t in topics:
        d = out / "topic" / slugify(t)
        d.mkdir(parents=True)
        (d / "index.html").write_text(listing([p for p in posts if p["topic"] == t], topics, t, f"/blog/topic/{slugify(t)}/"))
    for p in posts:
        path = f"/blog/{p['slug']}/"
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"],
              "description": p.get("meta_description") or "", "mainEntityOfPage": p.get("canonical") or SITE + path,
              "publisher": {"@type": "Organization", "name": "Kimura Scientific", "url": SITE}}
        if p["date"]:
            ld["datePublished"] = p["date"].isoformat()
        src = p.get("source")
        if src:
            # Tells search engines which outside work this post discusses.
            ref = {"@type": "Article", "headline": src["title"], "url": src["url"],
                   "publisher": {"@type": "Organization", "name": src["org"]}}
            if src.get("date"):
                ref["datePublished"] = src["date"]
            ld["isBasedOn"] = ref
            ld["citation"] = ref
            ld["mentions"] = {"@type": "Organization", "name": src["org"]}
        ld["articleSection"] = p["topic"]
        more = [q for q in posts if q is not p and q["topic"] == p["topic"]][:3]
        related = ('<nav class="more" aria-label="Related posts"><h2>More on ' + esc(p["topic"].lower()) + '</h2><ul>'
                   + "".join(f'<li><a href="/blog/{q["slug"]}/">{esc(q["title"])}</a></li>' for q in more)
                   + '</ul></nav>') if more else ""
        srcp = f'<p class="src">{source_line(p)}</p>' if src else ""
        head = '<meta property="og:type" content="article">\n<script type="application/ld+json">' \
               + json.dumps(ld).replace("</", "<\\/") + "</script>\n"
        note = f'<p class="note">{p["note"]}</p>' if p.get("note") else ""
        body = (f'<article class="post"><p class="crumbs"><a href="/blog/">Blog</a></p><h1>{esc(p["title"])}</h1>'
                f'{srcp}<p class="meta">{meta_line(p)}</p><div class="body">{clean(p.get("content_html"))}</div>{note}{related}</article>')
        (out / p["slug"]).mkdir()
        (out / p["slug"] / "index.html").write_text(
            page(f'{p["title"]} | Kimura Scientific', p.get("meta_description") or p["title"], path, body, head, p.get("canonical")))

    for p in feed:
        slug = slugify(p["slug"])
        if not slug or slug in seen:
            continue
        dest = esc(FEED_HOME + slug, quote=True)
        (out / slug).mkdir()
        (out / slug / "index.html").write_text(
            f'<!doctype html><html><head><meta charset="utf-8"><title>Moved</title>'
            f'<link rel="canonical" href="{dest}"><meta http-equiv="refresh" content="0; url={dest}">'
            f'</head><body><p><a href="{dest}">This article moved to the Know Your Lines blog.</a></p></body></html>')

    urls = ["/", "/blog/"] + [f"/blog/topic/{slugify(t)}/" for t in topics] + [f"/blog/{p['slug']}/" for p in posts if not p.get("canonical")]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    home = ROOT / "index.html"
    home.write_text(re.sub(r'/assets/site\.css(\?v=\w+)?"', f'/assets/site.css?v={CSS_V}"', home.read_text()))
    print(f"Built {len(posts)} posts in {len(topics)} topics.")


if __name__ == "__main__":
    main()
