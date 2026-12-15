// Copyright 2026 Google LLC
// SPDX-License-Identifier: Apache-2.0

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import vm from 'node:vm';

const configUrl = new URL('../astro.config.mjs', import.meta.url);
const config = readFileSync(configUrl, 'utf8');
// The config imports a Starlight TypeScript module, so evaluate just its cacheDir expression.
const expression = config.match(/^\s*cacheDir:\s*(.+),\s*$/m)?.[1];
assert.ok(expression, 'astro.config.mjs must set vite.cacheDir');
const evaluateCacheDir = (url, toPath = fileURLToPath) => vm.runInNewContext(
  expression.replaceAll('import.meta.url', JSON.stringify(url)),
  { URL, fileURLToPath: toPath },
);

test('Vite cache directory is a native filesystem path', () => {
  assert.equal(evaluateCacheDir(configUrl.href), fileURLToPath(new URL('../.astro/vite', import.meta.url)));
});

test('Vite cache directory handles a Windows file URL on every CI host', () => {
  const expected = 'C:\\repo\\site\\.astro\\vite';
  const actual = evaluateCacheDir('file:///C:/repo/site/astro.config.mjs', url => {
    assert.equal(url.href, 'file:///C:/repo/site/.astro/vite');
    return expected;
  });
  assert.equal(actual, expected);
});
