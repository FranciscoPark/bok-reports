# bok-reports

한국은행 조사연구 자료 검색·PDF 받기 스킬 (비공식).

A minimal Claude Code skill that searches the Bank of Korea's 조사연구 publications
(www.bok.or.kr) live and downloads **one PDF at a time**.

> **Unofficial.** This project is not affiliated with, endorsed by, or supported by the
> Bank of Korea (한국은행). It reads the public website, which can change without notice.
> Publications remain subject to the Bank of Korea's terms of use.

## Install

Copy `skills/bok-reports/` into your skills directory (e.g. `~/.claude/skills/bok-reports/`
or `<project>/.claude/skills/bok-reports/`). The script is self-contained: Python 3, stdlib only.

## Usage

```sh
S=skills/bok-reports/scripts/bok.py

python3 $S search --keyword 금리 --page-size 5            # keyword
python3 $S search --from 2025-01-01 --to 2025-01-31       # date range
python3 $S search --category 경제전망보고서 --page-size 3   # category (name or menuNo)
python3 $S categories                                     # list categories (--live to re-fetch)
python3 $S files P0002359:11067100:200066                 # attachments of one post
python3 $S get   P0002359:11067100:200066                 # save first PDF to ./bok_downloads
```

Every command takes `--json` (except `get`). Post ids are `BOARD:nttId:menuNo`, printed by
`search`; a full `view.do` URL is accepted too.

Example:

```
$ python3 $S search --category 경제전망보고서 --page-size 1
total 60 · page 1/60 (1 per page)
2026.11.26  [경제전망보고서]  경제전망보고서(2026년 11월)
            id: P0002359:11067100:200066

$ python3 $S get P0002359:11067100:200066
saved /…/bok_downloads/11067100_2026년 11월 경제전망보고서_FF.pdf
size  16,482,534 bytes (15.7 MB)
```

## Be polite

- One PDF per invocation, one post id per invocation. There is deliberately no bulk mode.
- The script waits at least 1 second between requests and identifies itself with a
  descriptive User-Agent. Don't run many copies in parallel or wrap `get` in a loop.
- `robots.txt` allows `/portal/` and does not explicitly cover `/fileSrc/`; treat file
  downloads conservatively.

## Scope

Search + download only. No text extraction, HWP conversion, local index, or MCP server.
