---
name: bok-reports
description: Search Bank of Korea (한국은행, bok.or.kr) 조사연구 publications live and download one PDF at a time. Use when the user wants BOK reports or research papers — 경제전망보고서, 통화신용정책보고서, 금융안정보고서, BOK 이슈노트, 지역경제동향, 국외사무소 자료, etc. — by topic, date range, or publication type, or needs a BOK report as a local PDF for a later step.
---

# bok-reports

Unofficial helper for the 조사연구 section of www.bok.or.kr (about 32,000 posts, 1986-10 → now).
Not affiliated with the Bank of Korea. It searches the live site and saves **one PDF per call**;
it does not extract text, convert HWP, or keep an index.

Script: `scripts/bok.py` (Python 3, stdlib only). Run it as `python3 <this skill dir>/scripts/bok.py …`.

## Workflow

1. **Search** for candidate posts:
   ```sh
   python3 scripts/bok.py search --keyword 금리 --from 2025-01-01 --to 2025-12-31 --page-size 20
   python3 scripts/bok.py search --category 경제전망보고서 --page-size 3
   ```
   Output: total count, page, then one line per post (date, category, title) with an `id`
   like `P0002359:11067100:200066` (board : nttId : menuNo). Add `--json` for machine-readable rows
   (`id, title, date, category, department, board, url`).
2. **Pick** the post the user wants. If unsure, show the user the top hits and ask.
3. **Files** — list its attachments (some posts have only .hwp/.xlsx; HTML-style reports such as
   recent 통화신용정책보고서 expose their PDF only via the site's PDF viewer, which `files` also lists):
   ```sh
   python3 scripts/bok.py files P0002359:11067100:200066
   ```
4. **Get** exactly one PDF:
   ```sh
   python3 scripts/bok.py get P0002359:11067100:200066 [--file-index N] [--out DIR]
   ```
   Prints `saved <absolute path>` and the size. Default output dir is `./bok_downloads`;
   default file is the first PDF attachment. Hand that path to whatever comes next
   (e.g. a PDF-reading skill).

## Flags

| command | flags |
|---|---|
| `search` | `--keyword/-k K`, `--category/-c NAME\|MENUNO`, `--from YYYY-MM-DD`, `--to YYYY-MM-DD`, `--page N`, `--page-size N` (1–100, default 10), `--json` |
| `categories` | `--live` (re-fetch from site instead of built-in table), `--json` |
| `files <id>` | `--json` |
| `get <id>` | `--file-index N` (number from `files`), `--out DIR` |

`<id>` may also be a full `https://www.bok.or.kr/portal/bbs/…/view.do?nttId=…&menuNo=…` URL.

Categories: run `categories` to see names and menuNos. Common ones: 경제전망보고서 200066,
통화신용정책보고서 200067, 금융안정보고서 200068, 지역경제보고서 200069, 연차보고서 200071,
지급결제보고서 200072, 경제상황 평가 200439, BOK 이슈노트 200433, BOK 경제연구 200431,
해외경제 포커스 200437, 지역경제동향 200557. Parent groups work too (간행물 200699,
주요조사연구 201156, 지역연구자료 201042, 국외사무소자료 200080). Partial names are accepted
when unambiguous (`-c 이슈노트`).

## Limits — follow these

- **One PDF per `get` call; one id per call.** No bulk mode. Do not loop `get` over many
  search results; if the user wants several reports, confirm the short list with them first
  and fetch them one by one.
- The script waits ≥1 s between its own requests and sends a descriptive User-Agent.
  Don't run several copies in parallel.
- Errors (HTTP failure, no PDF, layout change) exit non-zero with a message on stderr;
  report them instead of retrying in a loop. If a post has no PDF, say which types it has.
- Search reflects the site's own full-text search (`searchKwd`), so a keyword may match body
  text, not only titles.
