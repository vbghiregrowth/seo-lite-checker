import unittest

from tests.helpers import HOST, ROOT, ROBOTS_OK, SITEMAP_OK, page, resp, run, scan, site

BOTS = scan.AI_BOTS


def failed_for(**kw):
    return run(site(**kw))[2]


def has(failed, text):
    return any(text in f for f in failed)


class Baseline(unittest.TestCase):
    def test_perfect_site_scores_100(self):
        out, score, failed = run(site())
        self.assertEqual(score, 100, failed)
        self.assertEqual(failed, [])

    def test_check_weights_total_100(self):
        # Failing everything must list losses that add up to 100 - score.
        out, score, _ = run(site(html=page(title=None, desc=None, h1="", canonical=False, ld="",
                                           imgs="", links=0, lang="", viewport=False, og=False,
                                           date="", ext=0, words=0, questions=0),
                                 robots=None, sitemap=None, llms=None, home_ttfb=5,
                                 home_size=3_000_000))
        lost = sum(int(l.split("]")[0].strip().lstrip("[-")) for l in out.splitlines()
                   if l.startswith("  [-"))
        self.assertEqual(lost + score, 100)
        # Only HTTPS (4), AI crawlers (8) and brand (5) can still pass with no robots.txt.
        self.assertEqual(score, 17)


class OnPage(unittest.TestCase):
    def test_title(self):
        self.assertFalse(has(failed_for(), "title"))
        self.assertTrue(has(failed_for(html=page(title="Hi")), "title tag length"))
        self.assertTrue(has(failed_for(html=page(title=None)), "title tag missing"))

    def test_description(self):
        self.assertTrue(has(failed_for(html=page(desc="short")), "meta description length"))
        self.assertTrue(has(failed_for(html=page(desc=None)), "meta description missing"))

    def test_h1(self):
        self.assertTrue(has(failed_for(html=page(h1="")), "H1 count = 0"))
        self.assertTrue(has(failed_for(html=page(h1="<h1>Acmebakery</h1><h1>Two</h1>")), "H1 count = 2"))

    def test_canonical(self):
        self.assertTrue(has(failed_for(html=page(canonical=False)), "canonical"))

    def test_words(self):
        self.assertTrue(has(failed_for(html=page(words=10)), "word count"))

    def test_images_alt(self):
        self.assertTrue(has(failed_for(html=page(imgs='<img src="/a.jpg"><img src="/b.jpg">')), "missing alt"))
        self.assertTrue(has(failed_for(html=page(imgs="")), "images missing alt"))

    def test_open_graph(self):
        self.assertTrue(has(failed_for(html=page(og=False)), "social preview"))

    def test_internal_links(self):
        self.assertTrue(has(failed_for(html=page(links=3)), "internal links"))

    def test_viewport_and_lang(self):
        self.assertTrue(has(failed_for(html=page(viewport=False)), "viewport"))
        self.assertTrue(has(failed_for(html=page(lang="")), "viewport"))

    def test_schema(self):
        self.assertTrue(has(failed_for(html=page(ld="")), "business/site structured data"))
        only_org = '{"@type":"Organization"}'
        self.assertTrue(has(failed_for(html=page(ld=only_org)), "rich-result"))
        self.assertFalse(has(failed_for(html=page(ld=only_org)), "business/site"))


class Technical(unittest.TestCase):
    def test_robots_and_sitemap_line(self):
        self.assertTrue(has(failed_for(robots=None), "robots.txt missing"))
        self.assertTrue(has(failed_for(robots="User-agent: *\nDisallow:\n"), "robots.txt missing"))

    def test_sitemap(self):
        self.assertTrue(has(failed_for(sitemap=None), "sitemap"))
        same = SITEMAP_OK.replace("2026-02-01", "2026-01-01").replace("2026-03-01", "2026-01-01")
        self.assertTrue(has(failed_for(sitemap=same), "identical"))
        nolm = "<urlset><url><loc>%s/a</loc></url><url><loc>%s/b</loc></url></urlset>" % (ROOT, ROOT)
        self.assertTrue(has(failed_for(sitemap=nolm), "no lastmod"))

    def test_ttfb_and_size(self):
        self.assertTrue(has(failed_for(home_ttfb=1.5), "server response"))
        self.assertTrue(has(failed_for(home_size=3_000_000), "page weight"))

    def test_https(self):
        self.assertFalse(has(failed_for(), "HTTPS"))
        bad = site(html=page(body_extra='<img src="http://cdn.example.org/x.png" alt="x">'))
        self.assertTrue(has(run(bad)[2], "HTTPS"))
        http_root = "http://" + HOST
        s = {http_root + "/": resp(page()), http_root + "/robots.txt": resp(ROBOTS_OK),
             http_root + "/sitemap.xml": resp(SITEMAP_OK)}
        self.assertTrue(has(run(s, url=http_root + "/")[2], "HTTPS"))



    def test_https_ignores_plain_outbound_links(self):
        # A normal <a href="http://..."> is not mixed content.
        s = site(html=page(body_extra='<p><a href="http://old.example.org/">partner</a></p>'))
        self.assertFalse(has(run(s)[2], "HTTPS"))

    def test_https_sees_mixed_content_late_in_page(self):
        s = site(html=page(body_extra=" " * 30000 + '<script src="http://cdn.example.org/x.js"></script>'))
        self.assertTrue(has(run(s)[2], "HTTPS"))


class AISearch(unittest.TestCase):
    def test_robots_blocking(self):
        self.assertFalse(has(failed_for(), "AI assistants"))
        r = ROBOTS_OK + "User-agent: GPTBot\nDisallow: /\n"
        self.assertTrue(has(failed_for(robots=r), "AI assistants"))

    def test_robots_star_block(self):
        r = "User-agent: *\nDisallow: /\nSitemap: %s/sitemap.xml\n" % ROOT
        self.assertTrue(has(failed_for(robots=r), "AI assistants"))

    def test_robots_specific_group_allows_over_star(self):
        r = "User-agent: *\nDisallow: /\n\nUser-agent: GPTBot\nAllow: /\nSitemap: %s/sitemap.xml\n" % ROOT
        out = run(site(robots=r))[0]
        self.assertIn("GPTBot=allow", out)
        self.assertIn("ClaudeBot=BLOCKED", out)

    def test_robots_grouped_user_agents(self):
        # Several User-agent lines share one rule set (RFC 9309).
        r = ("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n"
             "Sitemap: %s/sitemap.xml\n" % ROOT)
        out, _, failed = run(site(robots=r))
        self.assertIn("GPTBot=BLOCKED", out)
        self.assertIn("ClaudeBot=BLOCKED", out)
        self.assertTrue(has(failed, "AI assistants"))

    def test_robots_grouped_agents_allow_rest(self):
        r = ("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n\n"
             "User-agent: CCBot\nDisallow: /private\n")
        out = run(site(robots=r))[0]
        self.assertIn("CCBot=allow", out)
        self.assertIn("PerplexityBot=allow", out)

    def test_llms(self):
        self.assertTrue(has(failed_for(llms=None), "llms.txt"))
        s = site()
        s[ROOT + "/llms.txt"] = resp("<html>not found</html>", ctype="text/html")
        self.assertTrue(has(run(s)[2], "llms.txt"))

    def test_scannable_structure(self):
        self.assertTrue(has(failed_for(html=page(questions=0).replace("<ul>", "<p>").replace("</ul>", "</p>")),
                            "scannable"))

    def test_citable_facts(self):
        self.assertTrue(has(failed_for(html=page(ext=0)), "citable"))
        self.assertTrue(has(failed_for(html=page().replace("%", " pct")), "citable"))

    def test_freshness(self):
        self.assertTrue(has(failed_for(html=page(date="")), "date"))
        self.assertFalse(has(failed_for(html=page(date="<p>Last updated: 3 March</p>")), "date"))


class Brand(unittest.TestCase):
    def test_pass(self):
        self.assertFalse(has(failed_for(), "brand"))

    def test_regression_brand_check_can_fail(self):
        # Once the check looked for "n=" and so could never fail.
        html = page(title="Fresh bread every morning in town", h1="<h1>Fresh bread</h1>",
                    body_extra="").replace("Acmebakery", "Our shop")
        out, score, failed = run(site(html=html))
        self.assertIn("in_title=n", out)
        self.assertTrue(has(failed, "brand name"))
        self.assertEqual(score, 95)

    def test_one_missing_signal_fails(self):
        html = page(h1="<h1>Fresh bread</h1>")
        self.assertTrue(has(failed_for(html=html), "brand name"))



    def test_subdomain_and_country_suffix(self):
        host = "shop.acmebakery.co.uk"
        html = page().replace("www.acmebakery.com", host)
        out = run(site(html=html, host=host), url="https://%s/" % host)[0]
        self.assertIn("in_title=y in_h1=y in_first100=y", out)

    def test_brand_not_fooled_by_subdomain_word(self):
        # "shop" in the content must not count as the brand for shop.acmebakery.co.uk.
        host = "shop.acmebakery.co.uk"
        html = page(title="Shop bread online today", h1="<h1>Shop</h1>").replace("Acmebakery", "Our")
        out, _, failed = run(site(html=html, host=host), url="https://%s/" % host)
        self.assertIn("in_title=n", out)
        self.assertTrue(has(failed, "brand name"))

    def test_port_is_not_part_of_brand(self):
        host = "acmebakery.com:8080"
        out = run(site(host=host), url="https://%s/" % host)[0]
        self.assertIn("in_title=y", out)


class Sitemap(unittest.TestCase):
    def test_same_day_different_times_is_identical(self):
        sm = ("<urlset>"
              "<url><loc>%s/</loc><lastmod>2026-01-01T00:00:00+00:00</lastmod></url>"
              "<url><loc>%s/a</loc><lastmod>2026-01-01T09:30:00+00:00</lastmod></url>"
              "<url><loc>%s/b</loc><lastmod>2026-01-01T17:00:00+00:00</lastmod></url></urlset>"
              % (ROOT, ROOT, ROOT))
        out, _, failed = run(site(sitemap=sm))
        self.assertIn("identical", out)
        self.assertTrue(has(failed, "sitemap"))

    def test_distinct_dates_pass(self):
        self.assertFalse(has(failed_for(), "sitemap"))

    def test_single_url_fails(self):
        sm = "<urlset><url><loc>%s/</loc><lastmod>2026-01-01</lastmod></url></urlset>" % ROOT
        self.assertTrue(has(failed_for(sitemap=sm), "sitemap"))

    def test_sitemap_index(self):
        idx = "<sitemapindex><sitemap><loc>%s/s1.xml</loc></sitemap></sitemapindex>" % ROOT
        out, _, failed = run(site(sitemap=idx, home={ROOT + "/s1.xml": resp(SITEMAP_OK, ctype="application/xml")}))
        self.assertFalse(has(failed, "sitemap"))
        self.assertIn("urls=3", out)


class Misc(unittest.TestCase):
    def test_fatal_when_unreachable(self):
        out, score, _ = run({})
        self.assertIsNone(score)
        self.assertIn("FATAL=", out)


if __name__ == "__main__":
    unittest.main()
