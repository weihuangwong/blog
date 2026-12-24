import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

// Editors save cleared fields as null or '', so treat those as missing.
const blank = (v: unknown) => (v === null || v === '' ? undefined : v);
const optionalText = z.preprocess(blank, z.string().optional());
const webUrl = z.string().regex(/^https?:\/\//, 'must start with http:// or https://');
const optionalUrl = z.preprocess(blank, webUrl.optional());
const tag = z
  .string()
  .regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, 'tags are lowercase words joined by hyphens');

const shared = {
  date: z.coerce.date(),
  draft: z.preprocess((v) => v ?? false, z.boolean()),
  tags: z.preprocess((v) => v ?? [], z.array(tag)),
  readerId: optionalText,
};

const load = (name: string) => glob({ base: `./src/content/${name}`, pattern: '**/*.md' });

export const collections = {
  posts: defineCollection({
    loader: load('posts'),
    schema: z.object({ ...shared, title: z.string().min(1), summary: optionalText }),
  }),
  notes: defineCollection({
    loader: load('notes'),
    schema: z.object({ ...shared, title: optionalText }),
  }),
  blogmarks: defineCollection({
    loader: load('blogmarks'),
    schema: z.object({
      ...shared,
      title: z.string().min(1),
      url: webUrl,
      author: optionalText,
      via: optionalUrl,
    }),
  }),
  quotes: defineCollection({
    loader: load('quotes'),
    // A quote needs its source. The URL is optional so books work too.
    schema: z.object({
      ...shared,
      quote: z.string().min(1),
      source: z.string().min(1),
      url: optionalUrl,
      author: optionalText,
    }),
  }),
};
