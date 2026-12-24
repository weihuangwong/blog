"""Helpers shared by the Reader sync and the note publisher. Standard library only."""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ZONE = ZoneInfo("America/Los_Angeles")  # keep in step with src/config.ts
TRACKING = re.compile(r"^(utm_.*|fbclid|gclid|mc_cid|mc_eid|_hsenc|_hsmi)$", re.I)


def slugify(text, limit=60):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"['’]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > limit:
        text = text[:limit].rsplit("-", 1)[0]
    return text


def public_url(url):
    """Return an http(s) URL without tracking parameters, or None if it isn't public."""
    parts = urlsplit((url or "").strip())
    host = parts.hostname or ""
    if parts.scheme not in ("http", "https") or "." not in host:
        return None
    if host == "readwise.io" and parts.path.startswith(("/reader", "/read/")) or host == "read.readwise.io":
        return None  # links into your own Reader account
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in pairs if not TRACKING.match(k)]
    # Leave the query untouched unless something was removed.
    query = urlencode(kept) if len(kept) != len(pairs) else parts.query
    return urlunsplit(parts._replace(query=query))


def yaml_value(value):
    """JSON strings and lists are valid YAML, so outside text can't break the front matter."""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    text = json.dumps(value, ensure_ascii=False)
    return re.sub("[\u0000-\u001f\u007f-\u009f\u2028\u2029\ufeff]", " ", text)


def render(fields, body):
    lines = [f"{k}: {yaml_value(v)}" for k, v in fields.items() if v not in (None, "")]
    return "---\n" + "\n".join(lines) + "\n---\n\n" + body.strip() + "\n"


def free_path(folder, stem):
    """A path in src/content/<folder> that isn't taken."""
    base = ROOT / "src" / "content" / folder
    base.mkdir(parents=True, exist_ok=True)
    path, n = base / f"{stem}.md", 2
    while path.exists():
        path, n = base / f"{stem}-{n}.md", n + 1
    return path
