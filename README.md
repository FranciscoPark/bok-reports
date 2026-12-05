# bok-reports

한국은행 조사연구 자료를 검색하고 PDF를 한 번에 하나씩 받는 Claude Code 스킬 (비공식).

An unofficial Claude Code skill that searches the Bank of Korea's 조사연구 publications
(www.bok.or.kr) live and downloads **one PDF at a time**.

> **비공식 프로젝트입니다.** 한국은행과 무관하며, 한국은행의 승인·지원을 받지 않았습니다.
> 공개 웹사이트를 읽는 방식이라 사이트 구조가 바뀌면 동작하지 않을 수 있습니다.
>
> **Unofficial.** Not affiliated with, endorsed by, or supported by the Bank of Korea.

## 설치 / Install

**Claude Code 플러그인 마켓플레이스 / plugin marketplace**

```
/plugin marketplace add FranciscoPark/bok-reports
/plugin install bok-reports@bok-reports
```

(Claude Code 2.1.275+ 에서는 한 줄로도 가능 / one step on newer versions:
`/plugin install bok-reports --marketplace FranciscoPark/bok-reports`)

**skills CLI**

```sh
npx skills add FranciscoPark/bok-reports
```

**직접 복사 / manual copy**

```sh
git clone https://github.com/FranciscoPark/bok-reports
cp -r bok-reports/skills/bok-reports ~/.claude/skills/
```

스크립트는 Python 3 표준 라이브러리만 사용합니다 (추가 설치 없음).
The script needs only Python 3 (stdlib).

## 사용법 / Usage

Claude에게 자연어로 요청하면 스킬이 사용됩니다. 예: "한국은행 최신 경제전망보고서 PDF 받아줘",
"2025년 금리 관련 BOK 이슈노트 찾아줘".
Just ask Claude, e.g. "Get the latest BOK 경제전망보고서 PDF".

직접 실행 / Run directly:

```sh
S=skills/bok-reports/scripts/bok.py

python3 $S search --keyword 금리 --page-size 5            # 키워드 / keyword
python3 $S search --from 2025-01-01 --to 2025-01-31       # 기간 / date range
python3 $S search --category 경제전망보고서 --page-size 3   # 분류 (이름 또는 menuNo) / category
python3 $S categories                                     # 분류 목록 (--live: 사이트에서 새로 조회)
python3 $S files P0002359:11067100:200066                 # 첨부파일 목록 / attachments
python3 $S get   P0002359:11067100:200066                 # 첫 PDF를 ./bok_downloads 에 저장
```

`get`을 제외한 명령은 `--json`을 지원합니다. 게시물 id는 `BOARD:nttId:menuNo` 형식이며
`search` 결과에 나옵니다. `view.do` 전체 URL도 받습니다.

```
$ python3 $S search --category 경제전망보고서 --page-size 1
total 60 · page 1/60 (1 per page)
2026.11.26  [경제전망보고서]  경제전망보고서(2026년 11월)
            id: P0002359:11067100:200066

$ python3 $S get P0002359:11067100:200066
saved /path/to/bok_downloads/11067100_2026년 11월 경제전망보고서_FF.pdf
size  16,482,534 bytes (15.7 MB)
```

## 서버 부담 줄이기 / Be polite

- 한 번 실행에 게시물 하나, PDF 하나만 받습니다. 일괄 다운로드 기능은 일부러 없습니다.
  One post and one PDF per call; there is deliberately no bulk mode.
- 요청 사이에 최소 1초 쉬고, 식별 가능한 User-Agent를 보냅니다. 여러 개를 동시에 돌리거나
  `get`을 반복문으로 감싸지 마세요.
  ≥1 s between requests, descriptive User-Agent. Don't parallelize or loop `get`.
- `robots.txt`는 `/portal/`을 허용하지만 `/fileSrc/`(첨부파일)는 명시하지 않으므로 보수적으로 사용하세요.

## 범위 / Scope

검색과 PDF 저장까지만 합니다. 본문 추출, HWP 변환, 로컬 색인, MCP 서버는 없습니다.
Search and download only — no text extraction, HWP conversion, local index, or MCP server.

## 라이선스 / License

코드는 [MIT](LICENSE) 라이선스입니다. **한국은행 웹사이트의 콘텐츠와 이 도구로 받은 PDF 등 자료는
MIT 라이선스 대상이 아니며**, 한국은행의 저작권 정책을 따릅니다.

The code is MIT-licensed. Bank of Korea content, including PDFs downloaded with this tool,
is **not** covered by that license and remains subject to the Bank of Korea's copyright policy.

## Tests

```sh
python3 -m unittest discover tests   # offline parsing tests, stdlib only
```
