"""Write a note, or a blogmark when a URL is given. Used by the "Post a note" workflow."""
import os
import re
import sys
from datetime import datetime

from common import ROOT, ZONE, free_path, public_url, render, slugify


def create(text, tags="", url="", title="", draft=False, now=None):
    now = now or datetime.now(ZONE)
    text, url, title = text.strip(), url.strip(), title.strip()
    if not text:
        raise ValueError("The note is empty.")
    names = [s for t in re.split(r"[,\n]", tags) if (s := slugify(t))]
    fields = {"date": now, "draft": draft, "tags": list(dict.fromkeys(names))}
    if url:
        link = public_url(url)
        if not link:
            raise ValueError("The link must be a public http or https address.")
        title = title or link
        path = free_path("blogmarks", f"{now:%Y-%m-%d}-{slugify(title) or 'link'}")
        fields = {"title": title, "url": link} | fields
    else:
        path = free_path("notes", f"{now:%Y-%m-%d-%H%M%S}")
        fields = {"title": title} | fields
    path.write_text(render(fields, text))
    return path


if __name__ == "__main__":
    env = os.environ.get
    try:
        made = create(env("NOTE_TEXT", ""), env("NOTE_TAGS", ""), env("NOTE_URL", ""),
                      env("NOTE_TITLE", ""), env("NOTE_DRAFT", "") == "true")
    except ValueError as error:
        sys.exit(str(error))
    print(f"Wrote {made.relative_to(ROOT)}")
