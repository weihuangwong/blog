# Blog

A static Astro site with four kinds of entry. Each entry is one Markdown file.

| Type | Folder | Usual way in |
|---|---|---|
| Post | `src/content/posts` | Pages CMS or any editor |
| Note | `src/content/notes` | iPhone Shortcut |
| Blogmark | `src/content/blogmarks` | Document tagged `blog` in Reader |
| Quote | `src/content/quotes` | Highlight tagged `blog` in Reader |

## 1. Put it online

You need Node 22.23.4 or later, and the GitHub command line tool (`gh`).

```sh
npm ci
npm run dev            # preview at http://localhost:4321, drafts included
git init -b main && git add -A && git commit -m "Start the blog"
gh repo create blog --public --source . --push
```

On GitHub, open **Settings > Pages** and set **Source** to **GitHub Actions**. Then open
**Actions > Deploy** and choose **Run workflow**. The first automatic deploy fails if it ran
before you changed that setting.

The site appears at `https://USERNAME.github.io/blog/`. An existing `USERNAME.github.io`
site in another repository isn't affected.

Before telling anyone about it:

- Edit the title and description in `src/config.ts` and the text in `src/pages/about.astro`.
- Delete the four `sample-*.md` files in `src/content`.
- Set the custom domain in **Settings > Pages**, then run **Deploy** again. Links and feeds pick
  up the new address by themselves.

**Drafts:** `draft: true` keeps an entry off the site. In a public repository, people can still read
the file on GitHub.

## 2. Connect Reader

1. Copy your token from <https://readwise.io/access_token>.
2. See what would be published. This writes nothing:

   ```sh
   READWISE_TOKEN=... python3 scripts/sync_reader.py --dry-run
   ```

3. Save the token on GitHub. The command asks for it:

   ```sh
   gh secret set READWISE_TOKEN
   ```

The sync runs hourly. To publish sooner, run **Actions > Sync Reader**.

- **Blogmark:** tag the document `blog` and write a document note. Without a note, it waits.
- **Quote:** tag the highlight `blog`. A note on the highlight becomes your comment.
- **Public tags:** tag `blog-statistics` as well as `blog` to publish the tag `statistics`. Other
  Reader tags stay private.
- **Who owns the file:** changes in Reader update the post until you edit the file yourself. After
  that, the sync leaves it alone. It also won't bring back a file you deleted.
- **Unpublishing:** delete the file or set `draft: true`. Removing the tag in Reader does nothing.
- **Skipped:** forwarded emails and uploads can't be blogmarks because they have no public link.

The sync looks back 14 days for tagged highlights. To reach further once, run it on your computer
with `--days 365`, then commit the result.

GitHub turns off scheduled workflows in public repositories after 60 days without activity. If
that happens, turn it back on from the **Actions** tab.

## 3. Post notes from an iPhone

Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new) with access
to this repository only and one permission: **Actions, Read and write**. The token can start the
workflow that writes a note, but can't edit your files directly. It is stored inside the Shortcut,
so don't share the Shortcut.

In the Shortcuts app, create "Post a note":

1. **Ask for Input:** Text, prompt "Note". Dictation works here.
2. **Ask for Input:** Text, prompt "Tags".
3. **Get Contents of URL:**
   - URL: `https://api.github.com/repos/USERNAME/blog/actions/workflows/post-note.yml/dispatches`
   - Method: POST
   - Headers: `Authorization` = `Bearer YOUR_TOKEN`, `Accept` = `application/vnd.github+json`
   - Request Body: JSON
     - `ref` (Text) = `main`
     - `inputs` (Dictionary) = `text`: the first input, `tags`: the second
4. **Show Notification:** "Sent". Include the **Contents of URL** result so you can see an error.

For links outside Reader, duplicate it, turn on **Show in Share Sheet** for Safari web pages, and
add `url` and `title` to `inputs`. A note with a URL becomes a blogmark.

For a "Publish from Reader now" button, use the same request with `sync-reader.yml` in the URL and
only `ref` in the body.

## 4. Write longer posts

Sign in at <https://app.pagescms.org> with GitHub and open this repository. `.pages.yml` already
describes the four types. New entries start as drafts; switch **Draft** off to publish.

## Checks

`npm test` runs the sync and note scripts against a mock Reader API. `npm run build` checks every
entry's fields, so a quote without a source stops the deploy and the live site stays as it was.
