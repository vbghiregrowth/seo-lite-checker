# SEO Lite Checker: free SEO and AI search (AEO/GEO) audit tool

Check whether a website is ready to **rank on Google** and be **cited by ChatGPT, Perplexity and Google AI Overviews**.

SEO Lite Checker is a small Python scanner plus a [Claude Code](https://claude.com/claude-code) skill. The scanner gives each site a score out of 100 from fixed checks. The skill turns the results into a plain-English report with **16 prioritised fixes**.

- **No API keys.** The scanner needs only Python 3 and `curl`.
- **Low token use.** Claude reads a short fact block, never the page HTML.
- **Repeatable score.** Every point comes from a named check, not an AI opinion.
- **Batch friendly.** Pass several sites in one command.

## Quick start

Run the scanner on its own:

```bash
git clone https://github.com/vbghiregrowth/seo-lite-checker.git
cd seo-lite-checker
python3 scan.py example.com
```

Or install it as a Claude Code skill:

```bash
git clone https://github.com/vbghiregrowth/seo-lite-checker.git ~/.claude/skills/seo-lite-checker
```

Then ask Claude: *"Run the SEO lite checker on example.com"*. Reports are saved to `~/output/`.

## What it checks

| Area | Check | Points |
|---|---|---|
| AI search | AI crawlers (GPTBot, ClaudeBot, PerplexityBot and others) not blocked in `robots.txt`, including groups that list several `User-agent` lines | 8 |
| AI search | Question headings, lists or tables that are easy to quote | 5 |
| AI search | Citable figures and outbound sources | 5 |
| AI search | Brand name (taken from the main domain, so `shop.example.co.uk` looks for "example") in title, H1 and opening text | 5 |
| AI search | `llms.txt` present | 4 |
| AI search | Visible published or updated date | 3 |
| On-page SEO | Title tag length | 6 |
| On-page SEO | Meta description length | 6 |
| On-page SEO | Enough page text (300+ words) | 5 |
| On-page SEO | Image alt text | 5 |
| On-page SEO | Exactly one H1 | 4 |
| On-page SEO | Social preview (Open Graph) tags | 4 |
| On-page SEO | Internal links (10+) | 4 |
| Technical SEO | XML sitemap with real `lastmod` dates (different days, not just different times) | 6 |
| Technical SEO | `robots.txt` with a sitemap line | 5 |
| Technical SEO | Server response under 0.8s | 5 |
| Technical SEO | Canonical tag | 4 |
| Technical SEO | HTTPS with no mixed content (`http://` scripts, images or stylesheets; plain links are fine) | 4 |
| Technical SEO | Page HTML under 2MB | 3 |
| Technical SEO | Mobile viewport and page language | 3 |
| Structured data | Business or site schema markup | 3 |
| Structured data | FAQ, breadcrumb, article, product or service markup | 3 |
| **Total** | | **100** |

The scanner also reports facts that are not scored, such as heading order, `www` duplicates, hreflang and a few other pages from the sitemap.

## Run the tests

The tests use only the Python standard library and need no internet:

```bash
python3 -m unittest discover -s tests -t .
```

## Sample report

An excerpt for **Willow and Pine Bakery, a made-up business** used only to show the format.

> **Bottom line:** The home page does not say what the bakery is or where it is in its title, and it blocks one of ChatGPT's crawlers.
>
> ### 1. Let AI crawlers read your site
> `Critical` · `AI Search` · `15 min`
> - **Problem:** `robots.txt` blocks `GPTBot`.
> - **Why it costs you:** OpenAI's crawler is told not to read your pages.
> - **Fix:** Remove the `Disallow: /` rule under `User-agent: GPTBot`.
>
> ### 2. Write a descriptive title tag
> `Critical` · `Search` · `15 min`
> - **Problem:** The title is "Home" (4 characters).
> - **Why it costs you:** Searchers cannot tell what you sell from the result.
> - **Fix:** Use a 15 to 65 character title, such as "Willow and Pine Bakery: Fresh Bread Every Morning".

A full report has 16 fixes and a "do these first" table.

## FAQ

**What is AEO and GEO?**
Answer engine optimisation and generative engine optimisation: making your pages easy for AI assistants to read, trust and cite.

**Does it check whether ChatGPT already recommends my business?**
No. This checks how ready your site is. For live answers from ChatGPT, Gemini and Claude, use [ai-visibility-check](https://github.com/vbghiregrowth/ai-visibility-check).

**Do I need Claude Code?**
Only for the written report. The scanner and score run without it.

## Limits

- It reads the HTML the server sends. Content added later by scripts is not seen.
- It checks one page in depth, plus a few sitemap pages briefly.
- A high score does not guarantee rankings or AI citations.
- It does not measure keywords, backlinks or traffic.

## Related tools by AgentDee

- [AI Visibility Check](https://github.com/vbghiregrowth/ai-visibility-check): Does ChatGPT, Gemini or Claude recommend a business? Branded PDF report
- [AgentDee Social Listening](https://github.com/vbghiregrowth/agentdee-social-listening): Self-hosted social listening for AI agents
- [LLM Analytics Dashboard](https://github.com/vbghiregrowth/llm-analytics-dashboard): Traffic from ChatGPT, Claude, Perplexity and more, from GA4 and Search Console

Built by [AgentDee](https://agentdee.ai).

## Licence

[MIT](LICENSE). Built by [AgentDee](https://agentdee.ai).
