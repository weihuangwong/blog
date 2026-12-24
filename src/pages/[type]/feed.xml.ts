import type { APIRoute } from 'astro';
import { TYPE_NAMES, type TypeName } from '../../config';
import { feed } from '../../lib/feed';
export const getStaticPaths = () => TYPE_NAMES.map((type) => ({ params: { type } }));
export const GET: APIRoute = ({ site, params }) => feed(site!, params.type as TypeName);
