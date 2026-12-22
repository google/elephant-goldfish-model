// Copyright 2026 Google LLC
// SPDX-License-Identifier: Apache-2.0

import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import test from 'node:test';
import * as fc from 'fast-check';
import { repositoryLink } from '../src/lib/repository-markdown.mjs';

const source = resolve('../skills/egm-draft/SKILL.md');
const parent = fc.constantFrom('..', '%2e.', '.%2E', '%2e%2E');
const component = fc.string({ unit: 'grapheme', maxLength: 32 })
  .map(value => encodeURIComponent(value).replaceAll("'", '%27'));

test('relative links preserve encoded queries and fragments across GitHub URL forms', () => {
  const targets = fc.constantFrom(
    ['README.md', 'https://github.com/google/elephant-goldfish-model/blob/main/README.md', false],
    ['docs/', 'https://github.com/google/elephant-goldfish-model/tree/main/docs/', false],
    ['site/public/favicon.svg', 'https://raw.githubusercontent.com/google/elephant-goldfish-model/main/site/public/favicon.svg', true],
  );
  fc.assert(fc.property(parent, parent, targets, component, component,
    (first, second, [path, expected, image], query, fragment) => {
      const suffix = `?q=${query}#section-${fragment}`;
      const url = `${first}/${second}/${path}${suffix}`;
      assert.equal(repositoryLink(url, source, image), expected + suffix);
    }));
});

test('links that climb past the repository root fail before filesystem lookup', () => {
  fc.assert(fc.property(fc.array(parent, { minLength: 3, maxLength: 10 }), fc.boolean(),
    (segments, image) => {
      const url = `${segments.join('/')}/outside.md`;
      assert.throws(() => repositoryLink(url, source, image), /escapes the repository/);
    }));
});
