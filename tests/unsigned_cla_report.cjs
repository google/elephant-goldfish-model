// Copyright 2026 Google LLC. SPDX-License-Identifier: Apache-2.0

const assert = require('node:assert/strict');
const { classify, report } = require('../.github/scripts/unsigned_cla_report.cjs');
const { test } = require('node:test');

const input = {
  notice: '2026-11-01T12:00:00Z',
  authorActivity: [],
  forcePushes: [],
  firstHeadCheck: '2026-11-01T11:59:00Z',
  exempt: false,
  now: Date.parse('2026-11-15T12:00:00Z'),
};

assert.equal(classify({ ...input, now: Date.parse('2026-11-08T11:59:59Z') }), null);
assert.equal(classify({ ...input, now: Date.parse('2026-11-08T12:00:00Z') }), 'Would remind');
assert.equal(classify({ ...input, now: Date.parse('2026-11-15T11:59:59Z') }), 'Would remind');
assert.equal(classify(input), 'Would close');
assert.equal(classify({ ...input, exempt: true }), 'Exempt (keep-open)');
assert.equal(classify({ ...input, authorActivity: ['2026-11-14T00:00:00Z'] }), null);
assert.equal(classify({ ...input, firstHeadCheck: undefined }), 'Push timing uncertain');
assert.equal(classify({ ...input, firstHeadCheck: '2026-11-02T00:00:00Z' }), 'Would remind');
assert.equal(classify({ ...input, forcePushes: ['2026-11-10T00:00:00Z'] }), null);

test('empty report explicitly says no PRs matched', async () => {
  const github = {
    rest: { pulls: {} },
    paginate: { async *iterator() {} },
  };
  const summary = {
    addHeading() { return this; },
    addRaw() { return this; },
    addList(items) {
      assert.deepEqual(items, ['No PRs matched.']);
      return this;
    },
    async write() {},
  };
  await report(github, {}, { summary });
});

test('report counts inactivity since the latest force-push', async () => {
  const daysAgo = days => new Date(Date.now() - days * 86_400_000).toISOString();
  const url = 'https://github.com/google/elephant-goldfish-model/pull/123';
  const pr = {
    number: 123, html_url: url, created_at: daysAgo(25), head: { sha: 'head' },
    user: { login: 'author' }, labels: [],
  };
  const responses = {
    checks: [{ id: 1, name: 'cla/google', app: { slug: 'google-cla' },
      conclusion: 'failure', started_at: daysAgo(21) }],
    comments: [{ user: { login: 'google-cla[bot]' }, created_at: daysAgo(20) },
      { user: pr.user, body: 'Will sign soon', created_at: daysAgo(16) }],
    events: [{ event: 'head_ref_force_pushed', created_at: daysAgo(9) }],
    inline: [],
    reviews: [],
  };
  const paginate = async endpoint => responses[endpoint];
  paginate.iterator = async function* () { yield { data: [pr] }; };
  const github = {
    rest: {
      checks: { listForRef: 'checks' },
      issues: { listComments: 'comments', listEventsForTimeline: 'events' },
      pulls: { listReviewComments: 'inline', listReviews: 'reviews' },
    },
    paginate,
  };
  const summary = {
    addHeading() { return this; },
    addRaw() { return this; },
    addList(items) {
      assert.deepEqual(items, [
        `<a href="${url}">#123</a> | ${responses.comments[0].created_at.slice(0, 10)} | Would remind`,
      ]);
      return this;
    },
    async write() {},
  };
  await report(github, {}, { summary });
});
