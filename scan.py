#!/usr/bin/env python3
"""SEO Lite Checker scanner: deterministic SEO + AI-search signal extraction.
Emits a compact fact block (~1KB/site). No HTML reaches the model."""
import sys, os, re, json, subprocess, tempfile, datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

UA_CHROME = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
UA_BOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "PerplexityBot",
           "Google-Extended", "CCBot", "Applebot-Extended", "meta-externalagent"]


def fetch(url, ua=UA_CHROME, timeout=20, head=False):
    hf = tempfile.NamedTemporaryFile(delete=False, suffix=".hdr"); hf.close()
    cmd = ["curl", "-sS", "-L", "--compressed", "-m", str(timeout), "-A", ua,
           "-H", "Accept-Language: en-US,en;q=0.9", "-D", hf.name, "-o", "-", "-w",
           "\n__CURLMETA__%{http_code}|%{num_redirects}|%{time_starttransfer}|"
           "%{size_download}|%{url_effective}|%{content_type}"]
    if head:
        cmd.append("-I")
    cmd.append(url)
    r = {"ok": False, "status": 0, "redirects": 0, "ttfb": 0.0, "size": 0,
         "final": url, "ctype": "", "body": "", "headers": {}}
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout + 10)
        out = p.stdout
        if "__CURLMETA__" in out:
            body, meta = out.rsplit("__CURLMETA__", 1)
            parts = meta.strip().split("|")
            r.update(body=body, status=int(parts[0] or 0), redirects=int(parts[1] or 0),
                     ttfb=float(parts[2] or 0), size=int(parts[3] or 0),
                     final=parts[4] if len(parts) > 4 else url,
                     ctype=parts[5] if len(parts) > 5 else "")
            r["ok"] = r["status"] > 0
        try:
            raw = open(hf.name, "r", errors="replace").read()
            block = [b for b in raw.split("\r\n\r\n") if b.strip()]
            if block:
                for line in block[-1].splitlines()[1:]:
                    if ":" in line:
                        k, v = line.split(":", 1)
                        r["headers"][k.strip().lower()] = v.strip()
        except Exception:
            pass
    except Exception as e:
        r["err"] = str(e)[:60]
    finally:
        try: os.unlink(hf.name)
        except Exception: pass
    return r


class P(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg", "iframe"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0; self.title = ""; self.in_title = False
        self.metas = []; self.links = []; self.imgs = []; self.anchors = []
        self.headings = []; self.h_tag = None; self.h_buf = []
        self.ld = []; self.in_ld = 0; self.ld_buf = []
        self.lang = ""; self.text = []; self.paras = []
        self.in_p = 0; self.p_buf = []
        self.n = {"ul": 0, "ol": 0, "li": 0, "table": 0, "form": 0, "video": 0, "time": 0}
        self.h1_seen = False; self.after_h1 = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html": self.lang = a.get("lang", "")
        elif tag == "title": self.in_title = True
        elif tag == "meta": self.metas.append(a)
        elif tag == "link": self.links.append(a)
        elif tag == "img": self.imgs.append(a)
        elif tag == "a": self.anchors.append(a)
        elif tag in self.n: self.n[tag] += 1
        elif tag == "p": self.in_p += 1; self.p_buf = []
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.h_tag = tag; self.h_buf = []
        if tag == "script" and "ld+json" in a.get("type", "").lower():
            self.in_ld += 1; self.ld_buf = []
        elif tag in self.SKIP:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
        elif tag == "p" and self.in_p:
            self.in_p -= 1
            t = " ".join("".join(self.p_buf).split())
            if t: self.paras.append(t)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self.h_tag == tag:
            t = " ".join("".join(self.h_buf).split())
            self.headings.append((tag, t))
            if tag == "h1": self.h1_seen = True
            self.h_tag = None
        if tag == "script" and self.in_ld:
            self.in_ld -= 1
            self.ld.append("".join(self.ld_buf))
        elif tag in self.SKIP and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if self.in_ld: self.ld_buf.append(d); return
        if self.in_title: self.title += d
        if self.skip: return
        if self.h_tag: self.h_buf.append(d)
        if self.in_p: self.p_buf.append(d)
        self.text.append(d)
        if self.h1_seen and len("".join(self.after_h1)) < 400:
            self.after_h1.append(d)


def meta_get(metas, key, attr="name"):
    for m in metas:
        if m.get(attr, "").lower() == key.lower():
            return m.get("content", "").strip()
    return ""


def parse_robots(txt):
    groups, cur, in_ua = {}, [], False
    for line in txt.splitlines():
        line = line.split("#")[0].strip()
        if not line or ":" not in line: continue
        k, v = [x.strip() for x in line.split(":", 1)]
        kl = k.lower()
        if kl == "user-agent":
            # consecutive User-agent lines share one rule set
            if not in_ua: cur = []
            in_ua = True
            cur.append(v.lower()); groups.setdefault(v.lower(), {"dis": [], "allow": []})
        elif kl in ("disallow", "allow") and cur:
            in_ua = False
            for c in cur:
                groups.setdefault(c, {"dis": [], "allow": []})
                groups[c]["dis" if kl == "disallow" else "allow"].append(v)
    return groups


def bot_status(groups, bot):
    g = groups.get(bot.lower()) or groups.get("*")
    if not g: return "allow"
    if "/" in [d.strip() for d in g["dis"]]:
        return "allow" if "/" in [a.strip() for a in g["allow"]] else "BLOCKED"
    return "allow"


def brand_label(netloc):
    """Registrable-domain label: shop.example.co.uk -> example, www.example.com:80 -> example."""
    labels = netloc.lower().split(":")[0].split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in (
            "co", "com", "org", "net", "gov", "edu", "ac", "or", "ne", "go"):
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else labels[0]


def scan(raw_url):
    u = raw_url.strip()
    if not u.startswith("http"): u = "https://" + u
    host = urlparse(u).netloc
    root = f"{urlparse(u).scheme}://{host}"
    L = []
    add = L.append

    r = fetch(u)
    if r["status"] in (403, 429, 0):
        r2 = fetch(u, ua=UA_BOT)
        if r2["status"] == 200:
            r = r2; add("NOTE=page blocks normal visitors, responded to search-engine agent only")
    if not r["ok"] or r["status"] >= 400 or not r["body"]:
        return f"SITE={host}\nFATAL=could not load page (status {r['status']} {r.get('err','')})\n"

    body, fin = r["body"], r["final"]
    fhost = urlparse(fin).netloc
    p = P()
    try: p.feed(body)
    except Exception: pass

    txt = " ".join("".join(p.text).split())
    words = len(txt.split())
    h = r["headers"]

    title = " ".join(p.title.split())
    desc = meta_get(p.metas, "description")
    robots_m = meta_get(p.metas, "robots") or "none"
    canon = ""
    for l in p.links:
        if "canonical" in l.get("rel", "").lower(): canon = l.get("href", "")
    icons = [l for l in p.links if "icon" in l.get("rel", "").lower()]
    hrefl = [l for l in p.links if "alternate" in l.get("rel", "").lower() and l.get("hreflang")]

    h1s = [t for tg, t in p.headings if tg == "h1"]
    h2s = [t for tg, t in p.headings if tg == "h2"]
    h3s = [t for tg, t in p.headings if tg == "h3"]
    qa = sum(1 for tg, t in p.headings if t.strip().endswith("?"))
    order_ok = "ok"
    lv = [int(tg[1]) for tg, _ in p.headings]
    for a, b in zip(lv, lv[1:]):
        if b - a > 1: order_ok = "skips-levels"; break

    alt_missing = sum(1 for i in p.imgs if not i.get("alt", "").strip())
    lazy = sum(1 for i in p.imgs if i.get("loading", "") == "lazy")
    dims = sum(1 for i in p.imgs if i.get("width") and i.get("height"))

    ints = exts = nof = 0
    ext_hosts = set()
    for a in p.anchors:
        href = a.get("href", "")
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")): continue
        hh = urlparse(urljoin(fin, href)).netloc
        if hh == fhost or not hh: ints += 1
        else:
            exts += 1; ext_hosts.add(hh)
            if "nofollow" in a.get("rel", "").lower(): nof += 1

    types = set()
    for blob in p.ld:
        try:
            d = json.loads(blob)
        except Exception:
            types |= set(re.findall(r'"@type"\s*:\s*"([^"]+)"', blob)); continue
        stack = [d]
        while stack:
            it = stack.pop()
            if isinstance(it, dict):
                t = it.get("@type")
                if isinstance(t, str): types.add(t)
                elif isinstance(t, list): types |= set(map(str, t))
                stack += list(it.values())
            elif isinstance(it, list):
                stack += it
    micro = len(re.findall(r'item(type|scope)', body, re.I))
    sameas = len(re.findall(r'"sameAs"', body))

    rb = fetch(root + "/robots.txt", timeout=12)
    rb_ok = rb["status"] == 200 and "user-agent" in rb["body"].lower()
    groups = parse_robots(rb["body"]) if rb_ok else {}
    sm_ref = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', rb["body"]) if rb_ok else []
    bots = " ".join(f"{b}={bot_status(groups, b)}" for b in AI_BOTS) if rb_ok else "no robots.txt (all allowed by default)"

    llms = fetch(root + "/llms.txt", timeout=10)
    llms_ok = llms["status"] == 200 and "html" not in llms["ctype"].lower()

    sm_url = sm_ref[0] if sm_ref else root + "/sitemap.xml"
    sm = fetch(sm_url, timeout=15)
    sm_ok = sm["status"] == 200 and "<" in sm["body"][:2000]
    n_urls, lastmod_note, sample = 0, "none", []
    if sm_ok:
        if "<sitemapindex" in sm["body"]:
            kids = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", sm["body"])
            lastmod_note = f"index of {len(kids)} sitemaps"
            if kids:
                sm2 = fetch(kids[0].strip(), timeout=15)
                if sm2["status"] == 200: sm["body"] = sm2["body"]
        locs = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", sm["body"])
        lms = re.findall(r"<lastmod>\s*([^<]+?)\s*</lastmod>", sm["body"])
        n_urls = len(locs)
        if not lms: lastmod_note = "no lastmod dates"
        elif len({x[:10] for x in lms}) == 1: lastmod_note = "all lastmod identical (" + lms[0][:10] + ")"
        else: lastmod_note = f"{len({x[:10] for x in lms})} distinct dates, newest {max(x[:10] for x in lms)}"
        sample = [x for x in locs if x.rstrip("/") != fin.rstrip("/")][:3]

    alt_host = fhost[4:] if fhost.startswith("www.") else "www." + fhost
    ah = fetch(f"https://{alt_host}/", head=True, timeout=10)
    dup = "ok-redirects" if urlparse(ah["final"]).netloc == fhost else (
        "BOTH-RESOLVE" if ah["status"] == 200 else f"n/a({ah['status']})")

    stats = len(re.findall(r"\b\d[\d,\.]*\s?(?:%|percent)|\$\s?\d", txt))
    first = " ".join("".join(p.after_h1).split())[:300]
    brand = re.split(r"-", brand_label(fhost))[0]
    ent = (f"in_title={'y' if brand in title.lower() else 'n'} "
           f"in_h1={'y' if h1s and brand in h1s[0].lower() else 'n'} "
           f"in_first100={'y' if brand in txt[:600].lower() else 'n'}")
    fresh = "yes" if (p.n["time"] or re.search(r"(?i)(last )?updated[:\s]|published[:\s]", txt[:4000])) else "no"
    tldr = "yes" if re.search(r"(?i)\b(tl;dr|key takeaways|in short|summary)\b", txt[:6000]) else "no"
    avg_p = round(sum(len(x.split()) for x in p.paras) / len(p.paras)) if p.paras else 0
    sents = [s for s in re.split(r"(?<=[.!?])\s+", txt) if s.strip()]
    avg_s = round(sum(len(s.split()) for s in sents) / len(sents)) if len(sents) >= 3 else 0
    trat = round(100 * len(txt) / max(len(body), 1))

    # ---- deterministic score ----
    ck = []
    def chk(pts, ok, label):
        ck.append((pts, bool(ok), label))
    chk(6, title and 15 <= len(title) <= 65, f"title tag length ({len(title)} chars)" if title else "title tag missing")
    chk(6, desc and 70 <= len(desc) <= 165, f"meta description length ({len(desc)} chars)" if desc else "meta description missing")
    chk(4, len(h1s) == 1, f"H1 count = {len(h1s)}")
    chk(4, canon, "canonical tag missing")
    mixed = bool(re.search(r"(?is)<[a-z][^>]*?\ssrc\s*=\s*[\"']?http://", body)) or any(
        l.get("href", "").lower().startswith("http://") and
        re.search(r"stylesheet|preload", l.get("rel", "").lower()) for l in p.links)
    chk(4, fin.startswith("https") and not mixed, "HTTPS / mixed-content")
    chk(5, rb_ok and sm_ref, "robots.txt missing or has no sitemap line")
    chk(6, sm_ok and n_urls > 1 and "identical" not in lastmod_note and "no lastmod" not in lastmod_note, f"sitemap: {lastmod_note}")
    chk(5, words >= 300, f"page word count = {words}")
    chk(5, p.imgs and alt_missing <= max(1, len(p.imgs) * 0.1), f"{alt_missing}/{len(p.imgs)} images missing alt text")
    chk(4, meta_get(p.metas, "og:title", "property") and meta_get(p.metas, "og:description", "property") and meta_get(p.metas, "og:image", "property"), "social preview tags incomplete")
    chk(3, types & {"Organization", "WebSite", "LocalBusiness", "Person"}, "no business/site structured data")
    chk(3, types & {"FAQPage", "BreadcrumbList", "Product", "Article", "Service", "HowTo"}, "no rich-result structured data (FAQ/Breadcrumb/Article)")
    chk(3, meta_get(p.metas, "viewport") and p.lang, "viewport or page-language tag missing")
    chk(4, ints >= 10, f"only {ints} internal links")
    chk(5, r["ttfb"] < 0.8, f"server response {r['ttfb']:.2f}s")
    chk(3, r["size"] < 2_000_000, f"page weight {round(r['size']/1024)}KB")
    chk(8, "BLOCKED" not in bots, "AI assistants blocked in robots.txt")
    chk(4, llms_ok, "no llms.txt")
    chk(5, (qa >= 2 or p.n["ul"] + p.n["ol"] >= 3 or p.n["table"] >= 1), f"low scannable structure (Q&A headings={qa}, lists={p.n['ul']+p.n['ol']}, tables={p.n['table']})")
    chk(5, stats >= 3 and exts >= 2, f"few citable facts ({stats} figures) / outbound sources ({exts})")
    chk(3, fresh == "yes", "no visible published/updated date")
    chk(5, "=n" not in ent, "brand name not consistently in title/H1/opening")
    score = sum(p_ for p_, ok, _ in ck if ok)
    lost = [f"[-{p_}] {lb}" for p_, ok, lb in ck if not ok]

    add(f"SITE={host} FINAL={fin} STATUS={r['status']} REDIRECTS={r['redirects']} TTFB={r['ttfb']:.2f}s SIZE={round(r['size']/1024)}KB")
    add(f"SCORE={score}/100  WWW={dup}  COMPRESS={h.get('content-encoding','none')} CACHE={h.get('cache-control','none')[:40]} HSTS={'yes' if 'strict-transport-security' in h else 'no'}")
    add(f"TITLE[{len(title)}]={title[:110]!r}")
    add(f"DESC[{len(desc)}]={desc[:170]!r}" if desc else "DESC=MISSING")
    add(f"CANONICAL={canon or 'MISSING'} self={'y' if canon.rstrip('/')==fin.rstrip('/') else 'n'}  ROBOTSMETA={robots_m} LANG={p.lang or 'MISSING'} VIEWPORT={'y' if meta_get(p.metas,'viewport') else 'n'} FAVICON={'y' if icons else 'n'} HREFLANG={len(hrefl)}")
    add(f"H1[{len(h1s)}]={(h1s[0][:80] if h1s else 'MISSING')!r} H2={len(h2s)} H3={len(h3s)} ORDER={order_ok} QA_HEADINGS={qa}")
    add("H2S=" + " | ".join(x[:42] for x in h2s[:8]))
    add(f"WORDS={words} TEXT_RATIO={trat}% AVG_PARA={avg_p}w AVG_SENT={avg_s}w LISTS={p.n['ul']+p.n['ol']} TABLES={p.n['table']} FORMS={p.n['form']}")
    add(f"IMAGES={len(p.imgs)} ALT_MISSING={alt_missing} LAZY={lazy} WITH_DIMS={dims}")
    add(f"LINKS internal={ints} external={exts} nofollow={nof} EXT_DOMAINS={','.join(list(ext_hosts)[:5]) or 'none'}")
    add(f"SOCIAL og:title={'y' if meta_get(p.metas,'og:title','property') else 'n'} og:desc={'y' if meta_get(p.metas,'og:description','property') else 'n'} og:image={'y' if meta_get(p.metas,'og:image','property') else 'n'} twitter={'y' if meta_get(p.metas,'twitter:card') else 'n'}")
    add(f"SCHEMA={','.join(sorted(types)) or 'NONE'} microdata_attrs={micro} sameAs={sameas}")
    add(f"ROBOTSTXT={'200' if rb_ok else rb['status']} sitemap_line={'yes' if sm_ref else 'NO'}")
    add(f"AI_CRAWLERS {bots}")
    add(f"LLMSTXT={'present' if llms_ok else 'MISSING'}  SITEMAP={'200' if sm_ok else sm['status']} urls={n_urls} lastmod={lastmod_note}")
    add(f"CITABILITY figures={stats} outbound_sources={exts} freshness_date={fresh} tldr_or_takeaways={tldr}")
    add(f"ENTITY {ent}")
    add(f"OPENING={first[:200]!r}")
    for s in sample:
        sr = fetch(s, timeout=15)
        if not sr["ok"]: continue
        sp = P()
        try: sp.feed(sr["body"])
        except Exception: pass
        st = " ".join(sp.title.split()); sd = meta_get(sp.metas, "description")
        sw = len(" ".join("".join(sp.text).split()).split())
        sh1 = len([1 for tg, _ in sp.headings if tg == "h1"])
        add(f"PAGE {urlparse(s).path[:44] or '/'} status={sr['status']} title[{len(st)}] desc[{len(sd)}] h1={sh1} words={sw} ttfb={sr['ttfb']:.2f}s")
    add("FAILED_CHECKS (ranked by points lost):")
    for x in sorted(lost, key=lambda z: -int(re.findall(r"-(\d+)", z)[0])):
        add("  " + x)
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print("usage: scan.py <url> [url2 ...]"); sys.exit(1)
    for i, a in enumerate(args):
        if i: print("\n" + "=" * 8 + " NEXT SITE " + "=" * 8)
        try:
            print(scan(a))
        except Exception as e:
            print(f"SITE={a}\nFATAL={type(e).__name__}: {e}")
        sys.stdout.flush()
