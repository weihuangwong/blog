// The settings you'll want to edit first.
export const SITE = {
  title: "Weihuang’s blog",
  description: 'Links, quotes, short notes and the occasional long post.',
  author: 'Weihuang Wong',
  timeZone: 'America/Los_Angeles',
  homepageItems: 40,
};

// Adding a type means adding it here, in content.config.ts, and in .pages.yml.
export const TYPES = {
  posts: { label: 'Posts', one: 'Post' },
  notes: { label: 'Notes', one: 'Note' },
  blogmarks: { label: 'Blogmarks', one: 'Blogmark' },
  quotes: { label: 'Quotes', one: 'Quote' },
} as const;

export type TypeName = keyof typeof TYPES;
export const TYPE_NAMES = Object.keys(TYPES) as TypeName[];
