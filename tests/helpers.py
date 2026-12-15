"""Offline fixtures for scan.py: a fake fetch() backed by a dict of URL -> response."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scan  # noqa: E402

HOST = "www.acmebakery.com"
ROOT = "https://" + HOST


def resp(body="", status=200, ctype="text/html", ttfb=0.1, size=None, final=None, headers=None):
    return {"ok": status > 0, "status": status, "redirects": 0, "ttfb": ttfb,
            "size": len(body) if size is None else size, "final": final or "",
            "ctype": ctype, "body": body, "headers": headers or {}}


def page(title="Acmebakery: Fresh Bread Every Morning",
         desc="Acmebakery bakes fresh bread, rolls and pastries every morning in the heart of town, ready by seven.",
         h1="<h1>Acmebakery fresh bread</h1>", canonical=True, head_extra="", body_extra="",
         imgs='<img src="/a.jpg" alt="Loaf" width="10" height="10">', links=12, lang="en",
         viewport=True, og=True, ld=None, date="<time>1 Jan 2026</time>", ext=2, words=320,
         questions=2):
    if ld is None:
        ld = ('{"@context":"https://schema.org","@graph":[{"@type":"Organization","name":"Acmebakery"},'
              '{"@type":"FAQPage"}]}')
    h = ['<meta charset="utf-8">']
    if title is not None: h.append(f"<title>{title}</title>")
    if desc is not None: h.append(f'<meta name="description" content="{desc}">')
    if canonical: h.append(f'<link rel="canonical" href="{ROOT}/">')
    if viewport: h.append('<meta name="viewport" content="width=device-width">')
    if og:
        h.append('<meta property="og:title" content="t"><meta property="og:description" content="d">'
                 '<meta property="og:image" content="https://www.acmebakery.com/i.png">')
    if ld: h.append(f'<script type="application/ld+json">{ld}</script>')
    h.append(head_extra)
    nav = "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(links))
    out = "".join(f'<a href="https://source{i}.example.org/x">Source</a>' for i in range(ext))
    qs = "".join(f"<h2>Question {i}?</h2>" for i in range(questions))
    filler = " ".join(["word"] * words)
    stats = "<p>We use 50% less sugar, 20% more butter and bake 100% fresh.</p>"
    return (f'<!doctype html><html lang="{lang}"><head>{"".join(h)}</head><body>{h1}{date}'
            f"<p>Welcome to Acmebakery, the town bakery.</p>{nav}{out}{qs}"
            f"<ul><li>a</li></ul><ul><li>b</li></ul><ul><li>c</li></ul>{stats}{imgs}"
            f"<p>{filler}</p>{body_extra}</body></html>")


ROBOTS_OK = f"User-agent: *\nDisallow: /private\nSitemap: {ROOT}/sitemap.xml\n"
SITEMAP_OK = ("<urlset>"
              f"<url><loc>{ROOT}/</loc><lastmod>2026-01-01</lastmod></url>"
              f"<url><loc>{ROOT}/a</loc><lastmod>2026-02-01</lastmod></url>"
              f"<url><loc>{ROOT}/b</loc><lastmod>2026-03-01</lastmod></url></urlset>")


def site(html=None, robots=ROBOTS_OK, sitemap=SITEMAP_OK, llms="# Acmebakery\n", home=None,
         www_alt=True, home_ttfb=0.1, home_size=None, host=HOST):
    """Build the URL -> response map for a whole fake site."""
    root = "https://" + host
    s = {root + "/": resp(html if html is not None else page(), ttfb=home_ttfb, size=home_size)}
    if robots is not None: s[root + "/robots.txt"] = resp(robots, ctype="text/plain")
    if sitemap is not None: s[root + "/sitemap.xml"] = resp(sitemap, ctype="application/xml")
    if llms is not None: s[root + "/llms.txt"] = resp(llms, ctype="text/plain")
    if home: s.update(home)
    return s


def run(responses, url=ROOT + "/"):
    """Run scan.scan() with fetch stubbed. Returns (output, score, failed labels)."""
    def fake(u, ua=None, timeout=20, head=False):
        r = responses.get(u)
        if r is None:
            if head and u.startswith("https://acmebakery.com/") and u.endswith("/"):
                r = resp("", final=ROOT + "/")
            else:
                r = resp("", status=404)
        r = dict(r)
        r["final"] = r["final"] or u
        return r
    real = scan.fetch
    scan.fetch = fake
    try:
        out = scan.scan(url)
    finally:
        scan.fetch = real
    m = [l for l in out.splitlines() if l.startswith("SCORE=")]
    score = int(m[0].split("=")[1].split("/")[0]) if m else None
    failed = [l.split("] ", 1)[1] for l in out.splitlines() if l.startswith("  [-")]
    return out, score, failed
