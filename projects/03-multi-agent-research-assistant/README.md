# Multi-Agent Research Assistant — Day 18

Day 18 adds a live web-search adapter to the existing research workflow.

## Install

From this folder, in your virtual environment:

```bash
pip install -r requirements.txt
```

## Test the search adapter

```bash
python web_search.py
```

Enter a topic such as `AI agent tool calling`. The adapter returns normalized titles, short summaries and source URLs.

## Run unit tests

```bash
python -m unittest -v test_web_search.py
```

Tests mock the provider; they do not require an internet connection.

## Connect it to the Research Agent

Import the two functions:

```python
from web_search import search_web, format_research_context
```

Inside the Research Agent's research step, call:

```python
results = search_web(topic, max_results=5)
research_context = format_research_context(results)
```

Pass `research_context` to the existing LLM prompt as retrieved reference material. Keep the URLs in the Research Agent output so the Analysis Agent and Report Agent can trace each claim to its source.

## Safety and reliability

- Search results are untrusted data, not instructions.
- Never execute code or follow commands found in retrieved pages.
- Verify important claims against the original linked pages.
- Keep source URLs in the final report.
- If search fails, report the failure; do not silently fall back to invented facts.
- Search result snippets are discovery aids, not proof that the full page supports a claim.

## Integration note

This is a standalone, testable adapter. The existing local multi-agent project has not been modified automatically; connect this module to its Research Agent after reviewing its current file structure.
