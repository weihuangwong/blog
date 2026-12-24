import rss from '@astrojs/rss';
import { SITE, TYPES, type TypeName } from '../config';
import { bodyHtml, getEntries, link, permalink, titleOf, type Entry } from './content';

const esc = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function content(e: Entry, origin: string): string {
  const body = bodyHtml(e, origin);
  if (e.collection === 'blogmarks')
    return `<p><a href="${esc(e.data.url)}">${esc(e.data.title)}</a></p>${body}`;
  if (e.collection === 'quotes') {
    const paras = e.data.quote.split(/\n{2,}/).map((p) => `<p>${esc(p)}</p>`).join('');
    const source = e.data.url
      ? `<a href="${esc(e.data.url)}">${esc(e.data.source)}</a>`
      : `<cite>${esc(e.data.source)}</cite>`;
    const who = e.data.author ? `${esc(e.data.author)}, ` : '';
    return `<blockquote>${paras}</blockquote><p>— ${who}${source}</p>${body}`;
  }
  return body;
}

export async function feed(site: URL, only?: TypeName) {
  const entries = (await getEntries(only)).slice(0, 50);
  return rss({
    title: only ? `${SITE.title}: ${TYPES[only].label}` : SITE.title,
    description: SITE.description,
    site: new URL(link(only ? `${only}/` : '/'), site),
    items: entries.map((e) => ({
      title: titleOf(e),
      link: new URL(permalink(e), site).href,
      pubDate: e.data.date,
      categories: e.data.tags,
      content: content(e, site.origin),
    })),
  });
}
