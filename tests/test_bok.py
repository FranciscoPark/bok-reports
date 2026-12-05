"""Offline tests for post-page parsing (stdlib only): python3 -m unittest discover tests"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "skills", "bok-reports", "scripts"))
import bok  # noqa: E402

URL = "https://www.bok.or.kr/portal/bbs/B0000156/view.do?nttId=1&menuNo=200067"
HEAD = '<meta property="og:title" content="통화신용정책보고서(2026년 3월)" /><dd class="date"> 2026.03.12</dd>'


def file_box(href, label):
    return (f'<div class="snb-item depth-1 file-box pdf-item" data-depth="1" data-type="file"> '
            f'<a class="snb-link depth-1" href="{href}" rel="noopener" target="_blank"> '
            f'<div class="snb-text"> {label} </div></a></div>')


VIEWER = "https://www.bok.or.kr/static/jslibrary/pdfjs/viewer.html?file="
EXCEL = file_box("https://www.bok.or.kr/portal/cmmn/file/fileDown.do?atchFileId=abc&amp;fileSn=2",
                 "그림 원본 데이터 <br> (2026년 3월 통신보고서)")
# a section link deeper in the menu points at the same PDF; it must not be listed
SECTION = ('<div class="snb-item depth-2"><a class="snb-link depth-2" href="' + VIEWER +
           '/fileSrc/portal/abc/1/x.pdf#page=105">부록</a></div>')


class ViewerPdfTest(unittest.TestCase):
    def test_raw_path_with_encoded_korean_name(self):
        # 2026년 3월 style: file=/fileSrc/... (bok.py used to fail with "attachment block was not found")
        text = HEAD + SECTION + file_box(
            VIEWER + "/fileSrc/portal/abc/1/%ED%86%B5%ED%99%94(2026%EB%85%84%203%EC%9B%94).pdf#page=1",
            "통화신용정책보고서 <br> PDF (2026년 3월)") + EXCEL
        post = bok.parse_post(text, URL)
        self.assertEqual(post["date"], "2026.03.12")
        pdf, xls = post["files"]
        self.assertEqual(pdf["type"], "pdf")
        self.assertEqual(pdf["name"], "통화신용정책보고서 PDF (2026년 3월).pdf")
        self.assertEqual(pdf["url"], "https://www.bok.or.kr/fileSrc/portal/abc/1/"
                                     "%ED%86%B5%ED%99%94(2026%EB%85%84%203%EC%9B%94).pdf")
        self.assertEqual((xls["index"], xls["type"]), (2, "file"))
        self.assertTrue(xls["url"].endswith("fileDown.do?atchFileId=abc&fileSn=2"))

    def test_percent_encoded_path(self):
        # 2026년 9월 style: file=%2FfileSrc%2F...
        text = HEAD + file_box(VIEWER + "%2FfileSrc%2Fportal%2Fdef%2F1%2F9006.pdf#page=1",
                               "통화신용정책보고서 <br> PDF (2026년 9월)")
        (pdf,) = bok.parse_post(text, URL)["files"]
        self.assertEqual(pdf["url"], "https://www.bok.or.kr/fileSrc/portal/def/1/9006.pdf")

    def test_classic_attachment_block_unchanged(self):
        text = HEAD + ('<dl class="down"><dd><a href="/fileSrc/portal/x/1/y.pdf" title="보고서.pdf">보고서.pdf</a>'
                       '<a href="/fileSrc/portal/x/1/z.hwp" title="보고서.hwp">보고서.hwp</a></dd></dl>')
        files = bok.parse_post(text, URL)["files"]
        self.assertEqual([(f["index"], f["type"], f["name"]) for f in files],
                         [(1, "pdf", "보고서.pdf"), (2, "hwp", "보고서.hwp")])

    def test_unknown_layout_still_fails_loudly(self):
        with self.assertRaises(bok.BokError):
            bok.parse_post(HEAD + '<a href="/fileSrc/portal/q/1/r.pdf">?</a>', URL)

    def test_no_attachments(self):
        self.assertEqual(bok.parse_post(HEAD, URL)["files"], [])


if __name__ == "__main__":
    unittest.main()
