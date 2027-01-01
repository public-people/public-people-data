# 1. Date-window pagination for person news timelines

- Status: Implemented
- Date: 2027-01-01
- Related behaviour: `features/person_news_timeline.feature`
- Related: zanews `docs/adr/0001-date-window-pagination-for-article-search.md`, Sentry issue 7923022275 (PUBLIC-PEOPLE-Y)

## Context

`PersonView` blocked on `NewsSearch.search(name, offset)` with `PAGE_SIZE = 500`, no
request timeout and no caching. zanews answered `basic_web_search="<name>"&limit=500`
with a 502 (its `COUNT(*)` + wide-row recheck over all phrase matches exceeded the
gunicorn 30s timeout), so pages like `/person/13838-cyril-ramaphosa` timed out/500'd.
Offset pagination also makes shared links unstable as new articles are scraped.

## Decision

Person pages paginate news by **publication-date windows** via zanews:

- URL params `before` (exclusive UTC date; absent = newest page) and `days`
  (distinct dates with matches, default 100, max 100); zanews caps each page at 500
  articles, filling whole days only.
- The pager shows only Newest/Older links (`next` = `?before=<oldest date shown>`);
  **no "Page X of Y"** (no count is fetched). If zanews truncated the page at the
  500-article cap (partial day dropped), the Older link still points at the oldest
  *included* date, so the next page starts with the truncated day — no day is ever
  skipped or split between pages.
- `NewsSearch.search` takes `before`/`days` instead of `offset`, sets a request
  `timeout`, caches results briefly, and on news-API failure the page still renders
  (empty/degraded news section) instead of erroring.

## Consequences

- First page renders fast even for high-frequency names; shared `?before=` links show
  the same window to anyone, any time.
- Day boundaries never split a day's articles across pages; page size in articles
  varies (≤500).
- `timeline.py` first/last-page handling keys off `before is None` / `next is None`.
  A stateless date cursor has no compact previous-page pointer, so Newest returns to
  the first window rather than attempting to reconstruct the immediately newer page.
