import { getCollection, type CollectionEntry } from 'astro:content';
import { SITE, TYPE_NAMES, type TypeName } from '../config';

export type Entry = CollectionEntry<TypeName>;

const base = import.meta.env.BASE_URL.replace(/\/$/, '');

/** Site path that works both at a domain root and under /repo-name/. */
export const link = (path: string) => `${base}/${path.replace(/^\//, '')}`;
export const permalink = (e: Entry) => link(`${e.collection}/${e.id}/`);

/** Published entries, newest first. Drafts show only under `npm run dev`. */
export async function getEntries(only?: TypeName): Promise<Entry[]> {
  const names = only ? [only] : TYPE_NAMES;
  const lists = await Promise.all(names.map((n) => getCollection(n)));
  return (lists.flat() as Entry[])
    .filter((e) => import.meta.env.DEV || !e.data.draft)
    .sort((a, b) => b.data.date.valueOf() - a.data.date.valueOf() || a.id.localeCompare(b.id));
}

/** Rendered Markdown body, with root-relative links and images adjusted for the base path. */
export const bodyHtml = (e: Entry, origin = '') =>
  (e.rendered?.html ?? '').replace(/(\s(?:src|href)=")\/(?!\/)/g, `$1${origin}${base}/`);

const plain = (e: Entry) =>
  (e.rendered?.html ?? '')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n))
    .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim();

const clip = (s: string, n: number) => (s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, '') + '…');

/** A name for any entry, including the untitled ones. */
export function titleOf(e: Entry): string {
  if (e.collection === 'quotes') return `Quoting ${e.data.author || e.data.source}`;
  return e.data.title || clip(plain(e), 60) || 'Note';
}

export function summaryOf(e: Entry): string {
  if (e.collection === 'posts' && e.data.summary) return e.data.summary;
  if (e.collection === 'quotes') return clip(e.data.quote, 200);
  return clip(plain(e), 200);
}

export const wordCount = (e: Entry) => plain(e).split(' ').filter(Boolean).length;
export const host = (url: string) => new URL(url).hostname.replace(/^www\./, '');

const fmt = (o: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('en-US', { timeZone: SITE.timeZone, ...o });
const day = fmt({ day: 'numeric', month: 'long', year: 'numeric' });
const month = fmt({ month: 'long', year: 'numeric' });
export const dayOf = (d: Date) => day.format(d);
export const monthOf = (d: Date) => month.format(d);

export function groupBy<T>(items: T[], key: (t: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const item of items) groups.set(key(item), [...(groups.get(key(item)) ?? []), item]);
  return [...groups];
}
