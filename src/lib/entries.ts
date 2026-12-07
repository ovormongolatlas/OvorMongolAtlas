import { getCollection } from 'astro:content';

/** Every entry that is published on the site, i.e. not marked `draft: true`. */
export function getPublicEntries() {
	return getCollection('entries', ({ data }) => !data.draft);
}

/**
 * Turns links to entries that are not public into plain text, in an entry's
 * rendered HTML. Links to public entries, and every other link, are left as they are.
 */
export function unlinkHidden(html: string, publicIds: Set<string>) {
	return html.replace(/<a href="\/entry\/([a-z0-9-]+)\/?(?:#[^"]*)?">([\s\S]*?)<\/a>/g, (link, id: string, text: string) =>
		publicIds.has(id) ? link : text,
	);
}
