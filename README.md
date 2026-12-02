# SEO Lite Checker

A low-token SEO and AI-search (GEO/AEO) audit. `scan.py` does the diagnosis and
gives a score out of 100; the Claude Code skill in `SKILL.md` turns the result
into 16 prioritised fixes per site.

## Install

```bash
git clone https://github.com/vbghiregrowth/seo-lite-checker.git ~/.claude/skills/seo-lite-checker
```

## Run the scanner on its own

Needs Python 3 and `curl`. No API keys.

```bash
python3 scan.py example.com
```
