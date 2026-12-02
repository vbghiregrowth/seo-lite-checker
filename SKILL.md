---
name: seo-lite-checker
description: Low-token SEO + AI-search (GEO/AEO) audit. Produces exactly 16 prioritised fixes as a markdown file per client. Built for batch runs - 20+ audits in one session. Use when the user says "SEO lite checker", "seo-16", "16 fixes", "quick SEO audit", "AISEO audit", "audit this client", or gives a list of client domains to audit.
allowed-tools: Bash, Write
---

# SEO Lite Checker — 16 fixes, minimum tokens

The scanner does the diagnosis. You only write. Never load `seo-audit`, `ai-seo`,
`seo-technical` or any other SEO skill from here — that defeats the purpose.

## Run

```bash
python3 ~/.claude/skills/seo-lite-checker/scan.py <url> [url2 url3 ...]
```

~6s and ~600 tokens per site. Batch 3–5 URLs per call; do not fetch pages yourself.

## Then

Read the fact block. Write **exactly 16 fixes** to
`~/output/seo-lite-<domain>-<YYYY-MM-DD>.md`. Reply in chat with only:
`✅ <domain> — <score>/100 → <path>` (one line per site). **Never paste the report
or the scan output into chat** — that is what makes 20 audits per session possible.

## Choosing the 16

1. Start with `FAILED_CHECKS`, highest points lost first. Each is an evidenced fix.
2. Read the fact lines for issues the score can't catch: `H1S`/`H2S` wording vs the
   `TITLE`, `OPENING` that doesn't state what the business does, `WWW=BOTH-RESOLVE`,
   `ORDER=skips-levels`, `TEXT_RATIO` under 5%, `AVG_PARA` over 60w, thin or
   duplicate `PAGE` rows, `TTFB` over 1s on sub-pages, `HREFLANG=0` on a
   multi-country site, `EXT_DOMAINS` pointing only at own social profiles.
3. Still short of 16? Add from this ladder, in order, marked **Opportunity**:
   FAQ block + FAQPage markup on money pages · llms.txt · comparison/alternatives
   page · author bios and credentials · original data or figures worth citing ·
   internal links from top pages to money pages · service/location page depth ·
   review and rating markup · "last updated" dates · a glossary or definitions page.
4. **At least 5 of the 16 must be AI-search fixes** (getting cited by ChatGPT,
   Perplexity, Google AI Overviews). Never invent a defect the scan didn't show.

## Format

````markdown
# SEO + AI Search Audit — <Brand>
**Site:** <final url> · **Date:** <date> · **Health score:** <n>/100

**Bottom line:** <2 sentences: the single biggest thing costing them traffic, and
the single biggest thing keeping them out of AI answers.>

## The 16 Fixes

### 1. <Imperative fix title>
`Critical` · `Search` · `15 min`
- **Problem:** <what the scan found, with the number>
- **Why it costs you:** <business outcome — traffic, leads, trust>
- **Fix:** <exact action; include the tag, file, or text to add>

<…through 16>

## Do these first
| # | Fix | Priority | Effort | Payoff |
|---|-----|----------|--------|--------|
````

Tags: priority `Critical` / `High` / `Medium`; type `Search` / `AI Search` / `Both`;
effort a real estimate (`15 min`, `2 hrs`, `1 day`). Order 1→16 by impact ÷ effort,
critical first. Keep every bullet one sentence.

## House rules

- Plain business language. A non-technical client is the reader.
- Never name frameworks or rendering approaches (React, Next.js, SSR, client-side
  rendering, hydration). Say "text search engines can read on load" instead.
- Never mention Claude, AI assistance, or how the report was produced.
- Every claim traces to a scan value. No invented traffic or ranking numbers.
- `FATAL=` in the block means the site didn't load — report that, audit nothing.
