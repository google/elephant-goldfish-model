import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const source = readFileSync(new URL('../src/components/Home.astro', import.meta.url), 'utf8');
const script = ts.transpile(source.match(/<script>([\s\S]*?)<\/script>/)[1]);

for (const denied of [false, true]) {
  test(`copy preserves the command in its accessible name (denied=${denied})`, async () => {
    const command = 'claude plugin marketplace add google/elephant-goldfish-model && \\\nclaude plugin install egm@egm';
    const original = `Copy Claude command: ${command}`;
    let label = original;
    let click;
    let reset;
    let copied;
    const classes = new Set();
    const button = {
      dataset: { copy: command },
      getAttribute: () => label,
      setAttribute: (_, value) => { label = value; },
      addEventListener: (_, handler) => { click = handler; },
      classList: { add: (value) => classes.add(value), remove: (value) => classes.delete(value) },
    };
    vm.runInNewContext(script, {
      document: { querySelectorAll: () => [button] },
      navigator: { clipboard: { writeText: async (value) => {
        if (denied) throw new Error('Permission denied');
        copied = value;
      } } },
      window: { setTimeout: (callback) => { reset = callback; return 1; }, clearTimeout: () => {} },
    });
    await click();
    if (denied) {
      assert.equal(label, original);
      assert.equal(classes.size, 0);
      assert.equal(reset, undefined);
    } else {
      assert.equal(copied, command);
      assert.equal(label, `Copied: ${command}`);
      assert.ok(classes.has('copied'));
      reset();
      assert.equal(label, original);
      assert.equal(classes.size, 0);
    }
  });
}

test('docs copy controls reset independently and clear success on a failed retry', async (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const pageActions = readFileSync(new URL('../src/components/docs/PageActions.astro', import.meta.url), 'utf8');
  const pageScript = ts.transpile(pageActions.match(/<script>([\s\S]*?)<\/script>/)[1]);
  function control() {
    const label = { textContent: 'Copy page' };
    const elements = { '.copy-status': {}, '.copy-fallback': {} };
    return {
      label,
      fallback: elements['.copy-fallback'],
      dataset: { copyPage: '/guide.md' },
      querySelector: () => label,
      closest: () => ({ querySelector: selector => elements[selector] }),
      addEventListener(_, handler) { this.click = handler; },
    };
  }
  const bar = control();
  const rail = control();
  let denied = false;
  vm.runInNewContext(pageScript, {
    document: { querySelectorAll: () => [bar, rail] },
    fetch: async () => ({ ok: true, text: async () => '# Guide' }),
    navigator: { clipboard: { writeText: async () => { if (denied) throw new Error('denied'); } } },
    window: { setTimeout, clearTimeout },
  });

  await bar.click();
  assert.equal(bar.label.textContent, 'Copied');
  t.mock.timers.tick(1000);
  await rail.click();
  t.mock.timers.tick(800);
  assert.equal(bar.label.textContent, 'Copy page');
  assert.equal(rail.label.textContent, 'Copied');
  t.mock.timers.tick(500);
  await rail.click();
  t.mock.timers.tick(500);
  assert.equal(rail.label.textContent, 'Copied');
  t.mock.timers.tick(1300);
  assert.equal(rail.label.textContent, 'Copy page');

  await bar.click();
  denied = true;
  await bar.click();
  assert.equal(bar.label.textContent, 'Copy page');
  assert.equal(bar.fallback.hidden, false);
});
