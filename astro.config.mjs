// @ts-check
import { readFileSync } from 'node:fs';
import { defineConfig } from 'astro/config';

// Old entry addresses and where they now live.
const entryRedirects = {
	'/entry/united-committee-of-mengchiang': '/entry/united-committee-of-mengjiang',
	'/entry/west-sunit-ruling-house': '/entry/west-sunid-ruling-house',
};

// A redirect to a draft entry would lead to a missing page, so it is left out
// until that entry is public again.
const isDraft = (target) => {
	const file = new URL(`./src/content/entries/${target.replace('/entry/', '')}.md`, import.meta.url);
	return /^draft:\s*true\s*$/m.test(readFileSync(file, 'utf8').split(/^---\s*$/m)[1] ?? '');
};

// https://astro.build/config
export default defineConfig({
	redirects: Object.fromEntries(Object.entries(entryRedirects).filter(([, target]) => !isDraft(target))),
});
