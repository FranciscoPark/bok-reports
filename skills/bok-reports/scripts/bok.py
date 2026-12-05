#!/usr/bin/env python3
"""Search Bank of Korea (bok.or.kr) 조사연구 publications and download one PDF.

Unofficial; not affiliated with the Bank of Korea. Stdlib only.

  bok.py search [--keyword K] [--category NAME|MENUNO] [--from D] [--to D] [--page N] [--page-size N] [--json]
  bok.py categories [--live] [--json]
  bok.py files <id> [--json]
  bok.py get <id> [--file-index N] [--out DIR]

<id> is BOARD:nttId:menuNo (e.g. P0002359:11067100:200066), as printed by
`search`, or a full https://www.bok.or.kr/portal/bbs/.../view.do?... URL.
"""

import argparse
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://www.bok.or.kr"
ROOT_MENU = "201761"  # 조사연구
USER_AGENT = ("Mozilla/5.0 (compatible; bok-reports-skill/0.1; "
              "unofficial single-file research helper)")
MIN_INTERVAL = 1.0  # seconds between requests
TIMEOUT = 60

# menuNo -> (name, parent menuNo). Verified against depthInitLoad.json /
# depthLoad.json on 2026-12-05; `categories --live` re-fetches it.
CATEGORIES = [
    ("200699", "간행물", ROOT_MENU),
    ("200071", "연차보고서", "200699"),
    ("200067", "통화신용정책보고서", "200699"),
    ("200068", "금융안정보고서", "200699"),
    ("200066", "경제전망보고서", "200699"),
    ("200069", "지역경제보고서", "200699"),
    ("200072", "지급결제보고서", "200699"),
    ("201758", "해외경제 포커스(신규 메뉴; 사이트 필터 0건)", "200699"),
    ("200439", "경제상황 평가", "200699"),
    ("201103", "국민계정리뷰", "200699"),
    ("200454", "국민계정", "200699"),
    ("200455", "기업경영분석", "200699"),
    ("200457", "산업연관표", "200699"),
    ("200079", "단행본", "200699"),
    ("200774", "기타간행물", "200699"),
    ("200700", "발간중지 간행물", "200699"),
    ("200437", "해외경제 포커스", "200700"),  # posts live here
    ("200438", "조사통계월보", "200700"),
    ("201106", "블로그", ROOT_MENU),
    ("201156", "주요조사연구", ROOT_MENU),
    ("200433", "BOK 이슈노트", "201156"),
    ("200440", "경제분석", "201156"),
    ("200431", "BOK 경제연구", "201156"),
    ("201754", "BOK 경제연구 INSIGHT", "201156"),
    ("201140", "이슈분석ㆍ심층연구(경제상황 평가ㆍ전망)", "201156"),
    ("201757", "국제경제이슈", "201156"),
    ("200327", "금융안정 조사연구", "201156"),
    ("200706", "지급결제 조사연구", "201156"),
    ("200707", "통계연구", "201156"),
    ("200092", "북한경제자료", "201156"),
    ("201042", "지역연구자료", ROOT_MENU),
    ("201127", "주력산업 모니터링 보고서", "201042"),
    ("200560", "조사연구자료", "201042"),
    ("200558", "지역경제일지", "201042"),
    ("200559", "지역경제통계", "201042"),
    ("200557", "지역경제동향", "201042"),
    ("201090", "공동연구자료", "201042"),
    ("200080", "국외사무소자료", ROOT_MENU),
    ("200081", "뉴욕사무소", "200080"),
    ("200082", "워싱턴주재원", "200080"),
    ("200083", "프랑크푸르트사무소", "200080"),
    ("200084", "동경사무소", "200080"),
    ("200085", "런던사무소", "200080"),
    ("200086", "북경사무소", "200080"),
    ("200087", "홍콩주재원", "200080"),
    ("200088", "상해주재원", "200080"),
]


class BokError(Exception):
    pass


_last_request = [0.0]


def _open(url, accept="text/html"):
    wait = MIN_INTERVAL - (time.monotonic() - _last_request[0])
    if wait > 0:
        time.sleep(wait)
    _last_request[0] = time.monotonic()
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": accept,
        "Accept-Language": "ko,en;q=0.8",
    })
    try:
        return urllib.request.urlopen(req, timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        raise BokError(f"HTTP {e.code} for {url}") from None
    except urllib.error.URLError as e:
        raise BokError(f"network error for {url}: {e.reason}") from None


def fetch_text(url):
    with _open(url) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_json(url):
    text = fetch_text(url)
    try:
        data = json.loads(text)
    except ValueError:
        raise BokError(f"expected JSON from {url}, got: {text[:200]!r}") from None
    if "exception" in data:
        raise BokError(f"site returned an error for {url}: {data['exception']}")
    return data


def clean(fragment):
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment)).strip()


# ---------------------------------------------------------------- ids

def make_id(board, ntt_id, menu_no):
    return f"{board}:{ntt_id}:{menu_no}"


def parse_id(token):
    token = token.strip()
    if token.startswith("http") or token.startswith("/portal/"):
        u = urllib.parse.urlparse(token)
        m = re.search(r"/portal/bbs/([^/]+)/view\.do", u.path)
        q = urllib.parse.parse_qs(u.query)
        if not m or "nttId" not in q or "menuNo" not in q:
            raise BokError(f"not a bok.or.kr view.do URL with nttId and menuNo: {token}")
        return m.group(1), q["nttId"][0], q["menuNo"][0]
    parts = token.split(":")
    if len(parts) != 3 or not all(parts):
        raise BokError(f"bad id {token!r}; expected BOARD:nttId:menuNo, "
                       "e.g. P0002359:11067100:200066 (copy it from `search`)")
    return tuple(parts)


def view_url(board, ntt_id, menu_no):
    # view.do answers 404 without menuNo, so the id carries it.
    return f"{BASE}/portal/bbs/{board}/view.do?nttId={ntt_id}&menuNo={menu_no}"


# ---------------------------------------------------------------- categories

def resolve_category(value):
    if value.isdigit():
        return value
    want = value.replace(" ", "").lower()
    rows = CATEGORIES
    for attempt in range(2):
        exact = [m for m, n, _ in rows if n.replace(" ", "").lower() == want]
        if exact:
            return exact[0]
        partial = [(m, n) for m, n, _ in rows if want in n.replace(" ", "").lower()]
        if len(partial) == 1:
            return partial[0][0]
        if len(partial) > 1:
            names = ", ".join(f"{n} ({m})" for m, n in partial)
            raise BokError(f"category {value!r} is ambiguous: {names}")
        if attempt == 0:
            rows = live_categories()
    raise BokError(f"unknown category {value!r}; run `bok.py categories` "
                   "or pass a numeric menuNo")


def live_categories():
    data = fetch_json(f"{BASE}/portal/singl/newsData/depthInitLoad.json?menuNo={ROOT_MENU}")
    out = []
    queue = [str(x["menuNo"]) for x in data["data"]["sideMenuJson"]]
    for x in data["data"]["sideMenuJson"]:
        out.append((str(x["menuNo"]), x["menuNm"], ROOT_MENU))
    seen = set()
    while queue:
        parent = queue.pop(0)
        if parent in seen:
            continue
        seen.add(parent)
        sub = fetch_json(f"{BASE}/portal/singl/newsData/depthLoad.json?"
                         + urllib.parse.urlencode({"depth[]": parent}))
        for x in sub.get("data", {}).get("sideMenuJson", []):
            out.append((str(x["menuNo"]), x["menuNm"], str(x["upperMenuNo"])))
            if parent == "200700" or x["menuNm"].startswith("발간중지"):
                queue.append(str(x["menuNo"]))
    if not out:
        raise BokError("category endpoints returned nothing; site layout may have changed")
    return out


def cmd_categories(args):
    rows = live_categories() if args.live else CATEGORIES
    if args.json:
        print(json.dumps([{"menuNo": m, "name": n, "parent": p} for m, n, p in rows],
                         ensure_ascii=False, indent=2))
        return
    parents = {m: p for m, _, p in rows}

    def depth(m):
        d = 0
        while parents.get(m, ROOT_MENU) != ROOT_MENU and d < 5:
            m, d = parents[m], d + 1
        return d

    for m, n, _ in rows:
        print(f"{m}  {'  ' * depth(m)}{n}")
    if not args.live:
        print("\n(built-in table verified 2026-12-05; use --live to re-fetch)")


# ---------------------------------------------------------------- search

ROW_RE = re.compile(r'<li class="bbsRowCls">(.*?)</li>', re.S)


def search(keyword=None, category=None, date_from=None, date_to=None,
           page=1, page_size=10):
    params = {
        "menuNo": ROOT_MENU, "syncMenuChekKey": "1", "searchCnd": "1",
        "sort": "1", "pageIndex": str(page), "pageUnit": str(page_size),
    }
    if keyword:
        params["searchKwd"] = keyword
    if category:
        params.update({"depth2": ROOT_MENU, "depth3": resolve_category(category),
                       "targetDepth": "3"})
    if date_from or date_to:
        params.update({"date": "5", "sdate": date_from or "1986-01-01",
                       "edate": date_to or datetime.date.today().isoformat()})
    url = f"{BASE}/portal/singl/newsData/listCont.do?" + urllib.parse.urlencode(params)
    text = fetch_text(url)

    m = re.search(r"총\s*<strong>([\d,]+)</strong>", text)
    if not m:
        raise BokError("could not find the result count (총 N 건) in the list "
                       "response; site layout may have changed")
    total = int(m.group(1).replace(",", ""))

    rows = []
    for block in ROW_RE.findall(text):
        a = re.search(r'<a href="(/portal/bbs/([^/]+)/view\.do\?[^"]*)"[^>]*class="title"[^>]*>(.*?)</a>',
                      block, re.S)
        if not a:
            raise BokError("a result row has no title link; site layout may have changed")
        href = html.unescape(a.group(1))
        q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
        board, ntt_id, menu_no = a.group(2), q["nttId"][0], q["menuNo"][0]
        cat = re.search(r'<span class="t1">(.*?)</span>', block, re.S)
        date = re.search(r'<span class="date">.*?(\d{4}\.\d{2}\.\d{2})', block, re.S)
        dept = re.search(r'<span class="depart">(.*?)</span>\s*<span class="hits">', block, re.S)
        rows.append({
            "id": make_id(board, ntt_id, menu_no),
            "title": re.sub(r"^공지사항\s*-->\s*", "", clean(a.group(3))),
            "date": date.group(1) if date else "",
            "category": clean(cat.group(1)) if cat else "",
            "department": clean(dept.group(1)).replace("담당부서", "", 1).strip() if dept else "",
            "board": board,
            "url": view_url(board, ntt_id, menu_no),
        })
    if total and not rows and page <= -(-total // page_size):
        raise BokError(f"site reports {total} results but no rows were parsed; "
                       "site layout may have changed")
    return {"total": total, "page": page, "page_size": page_size,
            "pages": -(-total // page_size), "rows": rows}


def cmd_search(args):
    if not 1 <= args.page_size <= 100:
        raise BokError("--page-size must be between 1 and 100")
    if args.page < 1:
        raise BokError("--page must be >= 1")
    for d in (args.date_from, args.date_to):
        if d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            raise BokError(f"bad date {d!r}; use YYYY-MM-DD")
    res = search(args.keyword, args.category, args.date_from, args.date_to,
                 args.page, args.page_size)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    print(f"total {res['total']:,} · page {res['page']}/{res['pages']} "
          f"({res['page_size']} per page)")
    for r in res["rows"]:
        print(f"{r['date']}  [{r['category']}]  {r['title']}")
        print(f"            id: {r['id']}")


# ---------------------------------------------------------------- files

FILE_BOX_RE = re.compile(r'<div class="snb-item depth-1 file-box[^"]*"[^>]*>\s*<a [^>]*href="([^"]+)"[^>]*>'
                         r'\s*<div class="snb-text">(.*?)</div>', re.S)
VIEWER_RE = re.compile(r'/pdfjs/viewer\.html\?file=([^"#&]+)')


def viewer_files(text):
    """Attachments of HTML-style report posts (e.g. 통화신용정책보고서, board B0000156).

    These posts have no <dl class="down"> block; the report PDF is only linked through the
    site's pdf.js viewer (`viewer.html?file=/fileSrc/...pdf`, sometimes %-encoded) and other
    files through fileDown.do links in the side menu's "file-box" items.
    """
    files, seen = [], set()
    for href, label in FILE_BOX_RE.findall(text):
        href, name = html.unescape(href), clean(label)
        v = VIEWER_RE.search(href)
        if v:
            path = urllib.parse.unquote(v.group(1))
            if not path.startswith("/fileSrc/"):
                continue
            url, ftype = BASE + urllib.parse.quote(path, safe="/()"), "pdf"
            name += ".pdf"
        elif "fileDown.do" in href:
            url = href if href.startswith("http") else BASE + href
            ftype = os.path.splitext(name)[1].lstrip(".").lower() or "file"
        else:
            continue
        if url not in seen:
            seen.add(url)
            files.append({"index": len(files) + 1, "name": name, "type": ftype, "url": url})
    return files


def parse_post(text, url):
    t = re.search(r'<meta property="og:title" content="([^"]*)"', text)
    if not t:
        raise BokError(f"no title on {url}; not a post page or layout changed")
    title = html.unescape(t.group(1)).strip()
    date = re.search(r'<dd class="date">\s*(\d{4}\.\d{2}\.\d{2})', text)
    files = []
    down = re.search(r'<dl class="down">(.*?)</dl>', text, re.S)
    if down:
        for href, name in re.findall(r'<a href="(/fileSrc/[^"]+)" title="([^"]*)"', down.group(1)):
            name = html.unescape(name).strip()
            ext = os.path.splitext(name)[1] or os.path.splitext(href)[1]
            files.append({"index": len(files) + 1, "name": name,
                          "type": ext.lstrip(".").lower(), "url": BASE + html.unescape(href)})
    if not any(f["type"] == "pdf" for f in files):
        for f in viewer_files(text):
            files.append({**f, "index": len(files) + 1})
    if not files and "/fileSrc/" in text:
        raise BokError(f"{url} mentions /fileSrc/ but no attachment block or viewer link was "
                       "found; site layout may have changed")
    return {"title": title, "date": date.group(1) if date else "", "files": files}


def list_files(token):
    board, ntt_id, menu_no = parse_id(token)
    url = view_url(board, ntt_id, menu_no)
    post = parse_post(fetch_text(url), url)
    return {"id": make_id(board, ntt_id, menu_no), "title": post["title"],
            "date": post["date"], "url": url, "files": post["files"]}


def cmd_files(args):
    info = list_files(args.id)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return
    print(f"{info['date']}  {info['title']}\n{info['url']}")
    if not info["files"]:
        print("(no attachments)")
    for f in info["files"]:
        print(f"  [{f['index']}] {f['type']:<5} {f['name']}")


# ---------------------------------------------------------------- get

def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .")
    return name or "bok.pdf"


def cmd_get(args):
    info = list_files(args.id)
    pdfs = [f for f in info["files"] if f["type"] == "pdf"]
    if not pdfs:
        types = sorted({f["type"] for f in info["files"]})
        raise BokError(f"no PDF attached to {info['id']} ({info['title']}); "
                       f"attachment types: {', '.join(types) if types else 'none'}")
    if args.file_index is None:
        f = pdfs[0]
    else:
        match = [x for x in info["files"] if x["index"] == args.file_index]
        if not match:
            raise BokError(f"no attachment #{args.file_index}; run `bok.py files {info['id']}`")
        f = match[0]
        if f["type"] != "pdf":
            raise BokError(f"attachment #{f['index']} is {f['type']}, not pdf ({f['name']})")

    os.makedirs(args.out, exist_ok=True)
    ntt_id = info["id"].split(":")[1]
    path = os.path.join(args.out, f"{ntt_id}_{safe_name(f['name'])}")
    tmp = path + ".part"
    size = 0
    with _open(f["url"], accept="application/pdf,*/*") as resp, open(tmp, "wb") as out:
        ctype = resp.headers.get("Content-Type", "")
        first = resp.read(8192)
        if not first.startswith(b"%PDF"):
            out.close()
            os.remove(tmp)
            raise BokError(f"download is not a PDF (Content-Type {ctype!r}) from {f['url']}")
        out.write(first)
        size = len(first)
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
            size += len(chunk)
    os.replace(tmp, path)
    print(f"saved {os.path.abspath(path)}")
    print(f"size  {size:,} bytes ({size / 1048576:.1f} MB)")
    print(f"from  {info['title']} ({info['date']}) — {f['name']}")


# ---------------------------------------------------------------- main

def main(argv=None):
    p = argparse.ArgumentParser(prog="bok.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="search 조사연구 posts")
    s.add_argument("--keyword", "-k")
    s.add_argument("--category", "-c", help="category name or menuNo (see `categories`)")
    s.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD")
    s.add_argument("--to", dest="date_to", metavar="YYYY-MM-DD")
    s.add_argument("--page", type=int, default=1)
    s.add_argument("--page-size", type=int, default=10, help="1..100 (default 10)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_search)

    c = sub.add_parser("categories", help="list category names and menuNos")
    c.add_argument("--live", action="store_true", help="fetch from the site instead of the built-in table")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_categories)

    f = sub.add_parser("files", help="list attachments of one post")
    f.add_argument("id")
    f.add_argument("--json", action="store_true")
    f.set_defaults(func=cmd_files)

    g = sub.add_parser("get", help="download ONE PDF from one post")
    g.add_argument("id")
    g.add_argument("--file-index", type=int, help="attachment number from `files` (default: first PDF)")
    g.add_argument("--out", default="bok_downloads", help="output directory (default ./bok_downloads)")
    g.set_defaults(func=cmd_get)

    args = p.parse_args(argv)
    try:
        args.func(args)
    except BokError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
