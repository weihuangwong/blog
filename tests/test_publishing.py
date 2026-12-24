"""Runs the scripts against a mock Reader API served on this computer."""
import json
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import common
import new_note
import sync_reader

NOW = datetime(2026, 12, 20, 9, 5, 7, tzinfo=common.ZONE)
BLOG = {"blog": {"name": "blog"}}


def doc(id, **extra):
    return {"id": id, "category": "article", "title": "A title", "author": "Ann Author", "notes": "Worth it.",
            "source_url": "https://example.com/a", "parent_id": None, "tags": BLOG, "created_at": id} | extra


class Mock(BaseHTTPRequestHandler):
    items, throttle, server_filters_highlights = [], 0, False

    def log_message(self, *_):
        pass

    def do_GET(self):
        parts, cls = urlsplit(self.path), type(self)
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        if self.headers["Authorization"] != "Token secret":
            return self.reply(401, {})
        if cls.throttle:
            cls.throttle -= 1
            return self.reply(429, {}, {"Retry-After": "0"})
        if parts.path.startswith("/tags/"):
            return self.reply(200, {"results": [{"key": "k1", "name": "Blog"}, {"key": "k2", "name": "private"}]})
        rows = cls.items
        if "id" in query:
            rows = [i for i in rows if i["id"] == query["id"]]
        elif "tag" in query:
            assert query["tag"] == "k1"
            rows = [i for i in rows if "blog" in i["tags"]
                    and (cls.server_filters_highlights or i["category"] != "highlight")]
        elif "category" in query:
            rows = [i for i in rows if i["category"] == query["category"]]
        start = int(query.get("pageCursor", 0))  # one result per page, to exercise paging
        more = str(start + 1) if start + 1 < len(rows) else None
        self.reply(200, {"results": rows[start:start + 1], "nextPageCursor": more})

    def reply(self, code, body, headers={}):
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root, old = Path(self.tmp.name), common.ROOT
        (self.root / "data").mkdir()
        common.ROOT = self.root
        self.addCleanup(setattr, common, "ROOT", old)

    def files(self, folder):
        return sorted((self.root / "src/content" / folder).glob("*.md"))


class SyncTest(Base):
    def setUp(self):
        super().setUp()
        server = HTTPServer(("127.0.0.1", 0), Mock)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        sync_reader.API = f"http://127.0.0.1:{server.server_port}"
        Mock.items, Mock.throttle, Mock.server_filters_highlights = [], 0, False

    def run_sync(self, **kw):
        return sync_reader.sync(sync_reader.Reader("secret"), now=NOW, **kw)

    def test_document_becomes_blogmark_once(self):
        Mock.items = [doc("1", source_url="https://example.com/a?utm_source=x&id=7"), doc("2", tags={})]
        self.assertEqual(self.run_sync(), {"new": 1})
        [path] = self.files("blogmarks")
        self.assertEqual(path.name, "2026-12-20-a-title.md")
        self.assertIn('url: "https://example.com/a?id=7"', path.read_text())
        self.assertEqual(self.run_sync(), {"unchanged": 1})
        self.assertEqual(len(self.files("blogmarks")), 1)

    def test_highlight_becomes_quote_with_parent_source(self):
        parent = doc("p", tags={}, title="The Source")
        mark = doc("h", category="highlight", parent_id="p", title=None, author=None, notes="", source_url=None,
                   content="First [bit](https://x.com).\n\nSecond **bit**.")
        for supported in (False, True):
            with self.subTest(server_filters_highlights=supported):
                Mock.items, Mock.server_filters_highlights = [parent, mark], supported
                self.run_sync()
                [path] = self.files("quotes")
                self.assertIn(r'quote: "First bit.\n\nSecond bit."', path.read_text())
                self.assertIn('source: "The Source"', path.read_text())

    def test_unfinished_or_private_items_wait(self):
        Mock.items = [doc("1", notes=" "), doc("2", source_url="mailto:reader-forwarded-email/x"),
                      doc("3", category="highlight", parent_id="1", content="")]
        self.assertEqual(self.run_sync(), {"skipped: waiting for a document note": 1,
                                           "skipped: no public link": 1, "skipped: highlight has no text": 1})
        self.assertEqual(self.files("blogmarks"), [])

    def test_reader_changes_update_the_same_file(self):
        Mock.items = [doc("1")]
        self.run_sync()
        Mock.items = [doc("1", notes="Second thoughts.", title="New title")]
        self.assertEqual(self.run_sync(), {"updated": 1})
        [path] = self.files("blogmarks")
        self.assertEqual(path.name, "2026-12-20-a-title.md")
        self.assertIn("Second thoughts.", path.read_text())

    def test_your_edits_and_deletions_win(self):
        Mock.items = [doc("1"), doc("2")]
        self.run_sync()
        edited, deleted = self.files("blogmarks")
        edited.write_text(edited.read_text() + "Mine.\n")
        deleted.unlink()
        Mock.items = [doc("1", notes="x"), doc("2", notes="y")]
        self.assertEqual(self.run_sync(), {"left alone: you edited it": 1, "left alone: you deleted it": 1})
        self.assertIn("Mine.", edited.read_text())
        self.assertFalse(deleted.exists())

    def test_only_prefixed_tags_are_published(self):
        Mock.items = [doc("1", tags=BLOG | {"blog-stats": {"name": "blog-stats"}, "job hunt": {"name": "job hunt"}})]
        self.run_sync()
        self.assertIn('tags: ["stats"]', self.files("blogmarks")[0].read_text())

    def test_rate_limit_and_dry_run(self):
        Mock.items, Mock.throttle = [doc("1")], 1
        self.assertEqual(self.run_sync(dry_run=True), {"new": 1})
        self.assertEqual(self.files("blogmarks"), [])

    def test_bad_token_stops(self):
        with self.assertRaises(SystemExit):
            sync_reader.sync(sync_reader.Reader("wrong"))


class NoteTest(Base):
    def test_note(self):
        path = new_note.create("Hello 👋\n\n---\ntitle: nope", "R, Survey Methods, r", now=NOW)
        self.assertEqual(path.name, "2026-12-20-090507.md")
        self.assertIn('tags: ["r", "survey-methods"]', path.read_text())
        self.assertIn("date: 2026-12-20T09:05:07-08:00", path.read_text())

    def test_url_makes_a_blogmark(self):
        path = new_note.create("Good.", url="https://example.com/x", title='He said: "no"', now=NOW)
        self.assertEqual(path.parent.name, "blogmarks")
        self.assertIn(r'title: "He said: \"no\""', path.read_text())

    def test_bad_input(self):
        for args in (("  ",), ("x", "", "javascript:alert(1)")):
            with self.assertRaises(ValueError):
                new_note.create(*args)


if __name__ == "__main__":
    unittest.main()
