"""Turn Reader items tagged `blog` into Markdown files.

  tagged document + document note    -> src/content/blogmarks/
  tagged highlight (note optional)   -> src/content/quotes/

Run with --dry-run to see what would happen without writing anything.

data/reader-registry.json maps each Reader ID to its file, first-published date
and the hash of what this script last wrote. The hash decides ownership:
  file hash matches  -> the script may update the file from Reader
  file hash differs  -> you edited it, so the script never touches it again
  file is missing    -> you deleted it, so the script doesn't bring it back
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

import common
from common import ZONE, free_path, public_url, render, slugify

API = os.environ.get("READER_API", "https://readwise.io/api/v3").rstrip("/")


class Reader:
    def __init__(self, token):
        self.token = token

    def get(self, path, **params):
        url = f"{API}/{path}/?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers={"Authorization": f"Token {self.token}"})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code == 401:
                    sys.exit("Reader rejected the token. Check the READWISE_TOKEN secret.")
                if attempt == 4 or (error.code != 429 and error.code < 500):
                    raise
                wait = error.headers.get("Retry-After", "")
                time.sleep(int(wait) + 1 if wait.isdigit() else 5 * 2**attempt)
            except (urllib.error.URLError, TimeoutError):
                if attempt == 4:
                    raise
                time.sleep(5 * 2**attempt)

    def pages(self, path, **params):
        while True:
            data = self.get(path, **params)
            yield from data.get("results", [])
            if not data.get("nextPageCursor"):
                return
            params["pageCursor"] = data["nextPageCursor"]


def tag_names(item):
    """Tags as slugs. Accepts the object, list-of-objects and list-of-strings shapes."""
    tags = item.get("tags") or {}
    if isinstance(tags, dict):
        names = [(v.get("name") if isinstance(v, dict) else None) or k for k, v in tags.items()]
    else:
        names = [t.get("name", "") if isinstance(t, dict) else str(t) for t in tags]
    return {slugify(n) for n in names} - {""}


def tagged_items(reader, tag, days):
    """Ask Reader for tagged items, then also scan recent highlights and check them here.

    The API docs don't say whether the tag filter covers highlights, so this does both.
    """
    found = {}
    for entry in reader.pages("tags"):
        if slugify(entry.get("name", "")) == tag:
            for item in reader.pages("list", tag=entry["key"]):
                found[item["id"]] = item
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    for item in reader.pages("list", category="highlight", updatedAfter=since):
        if tag in tag_names(item):
            found[item["id"]] = item
    return list(found.values())


def plain_quote(text):
    """Highlights can carry Markdown from the page. Keep the words and paragraphs."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    text = re.sub(r"^[ \t]*>[ \t]?", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip().strip("“”").strip()


def convert(item, parent, tag, date):
    """Return (folder, stem, text), or (None, reason, None) when it can't be published."""
    note = (item.get("notes") or "").strip()
    # Only tags that start with `blog-` go public: blog-statistics becomes statistics.
    tags = sorted(t[len(tag) + 1:] for t in tag_names(item) if t.startswith(f"{tag}-"))
    day = date.strftime("%Y-%m-%d")
    ending = {"date": date, "draft": False, "tags": tags, "readerId": item["id"]}

    if item.get("category") == "highlight":
        quote = plain_quote(item.get("content") or item.get("text") or "")
        source = ((parent or {}).get("title") or "").strip()
        if not quote:
            return None, "highlight has no text", None
        if not source:
            return None, "highlight's source has no title", None
        author = (parent.get("author") or "").strip()
        fields = {"quote": quote, "source": source, "url": public_url(parent.get("source_url")), "author": author}
        return "quotes", f"{day}-{slugify(author or source) or 'quote'}", render(fields | ending, note)

    if item.get("parent_id"):
        return None, "not a document or highlight", None
    if not note:
        return None, "waiting for a document note", None
    title, url = (item.get("title") or "").strip(), public_url(item.get("source_url"))
    if not title:
        return None, "document has no title", None
    if not url:
        return None, "no public link", None
    fields = {"title": title, "url": url, "author": (item.get("author") or "").strip()}
    return "blogmarks", f"{day}-{slugify(title) or 'link'}", render(fields | ending, note)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sync(reader, tag="blog", days=14, dry_run=False, now=None):
    registry_path = common.ROOT / "data" / "reader-registry.json"
    registry = json.loads(registry_path.read_text()) if registry_path.exists() else {}
    now = now or datetime.now(ZONE)
    parents, counts = {}, Counter()

    for item in sorted(tagged_items(reader, tag, days), key=lambda i: i.get("created_at") or ""):
        known = registry.get(item["id"])
        path = common.ROOT / known["path"] if known else None
        if known and not path.exists():
            counts["left alone: you deleted it"] += 1
            continue
        if known and digest(path.read_text()) != known["hash"]:
            counts["left alone: you edited it"] += 1
            continue

        parent_id = item.get("parent_id")
        if parent_id and parent_id not in parents:
            parents[parent_id] = next(iter(reader.get("list", id=parent_id).get("results", [])), None)
        date = datetime.fromisoformat(known["date"]) if known else now
        folder, stem, text = convert(item, parents.get(parent_id), tag, date)
        if folder is None:
            counts[f"skipped: {stem}"] += 1
            continue
        if known and digest(text) == known["hash"]:
            counts["unchanged"] += 1
            continue

        counts["updated" if known else "new"] += 1
        if dry_run:
            print(f"--- {'update' if known else 'create'} in {folder}\n{text}")
            continue
        path = path or free_path(folder, stem)
        path.write_text(text)
        registry[item["id"]] = {
            "path": path.relative_to(common.ROOT).as_posix(),
            "date": date.isoformat(timespec="seconds"),
            "hash": digest(text),
        }

    if not dry_run:
        registry_path.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="print files instead of writing them")
    parser.add_argument("--days", type=int, default=14, help="how far back to scan highlights (default 14)")
    parser.add_argument("--tag", default="blog")
    args = parser.parse_args()
    token = os.environ.get("READWISE_TOKEN")
    if not token:
        sys.exit("Set READWISE_TOKEN first. Get one at https://readwise.io/access_token")
    # Counts only: Actions logs on a public repository are public.
    for label, count in (sync(Reader(token), args.tag, args.days, args.dry_run) or {"nothing tagged": 0}).items():
        print(f"{label}: {count}")
