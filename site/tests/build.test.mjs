import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

const siteRoot = fileURLToPath(new URL('..', import.meta.url));
const astroCli = fileURLToPath(new URL('../node_modules/astro/bin/astro.mjs', import.meta.url));

test('Astro build creates a 404 page without empty-collection warnings', () => {
  const result = spawnSync(process.execPath, [astroCli, 'build'], {
    cwd: siteRoot,
    encoding: 'utf8',
  });
  assert.ifError(result.error);
  const output = `${result.stdout}\n${result.stderr}`;
  assert.equal(result.status, 0, output);
  assert.doesNotMatch(output, /The collection "(?:i18n|docs)" does not exist or is empty/);
  assert.doesNotMatch(output, /Entry docs → 404 was not found/);
  const notFound = readFileSync(new URL('../dist/404.html', import.meta.url), 'utf8');
  assert.match(notFound, /<h1>Page not found<\/h1>/);
  assert.match(notFound, /Return to the home page/);
});
