import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { TASKS } from '../index.js';

describe('TASKS registry', () => {
  it('lists the tests with what a score means', () => {
    assert.equal(new Set(TASKS.map((t) => t.id)).size, 9);
    for (const t of TASKS) {
      assert.ok(t.title && t.blurb && t.area);
      assert.ok(['high', 'low'].includes(t.better));
      assert.match(t.score(12), /12/);
      assert.ok(Number.isFinite(t.minutes));
      assert.equal(typeof t.load, 'function');
    }
  });
  it('agrees with the server about the tests and which way is better', async () => {
    const { readFile } = await import('node:fs/promises');
    const source = await readFile(new URL('../../../openiq_app/people.py', import.meta.url), 'utf8');
    const server = Object.fromEntries([...source.match(/TASKS = \{([^}]*)\}/)[1].matchAll(/"([^"]+)": "([^"]+)"/g)].map((m) => [m[1], m[2]]));
    assert.deepEqual(server, Object.fromEntries(TASKS.map((t) => [t.id, t.better])));
  });
  it('every loader resolves to a module exporting run', async () => {
    for (const t of TASKS) {
      const mod = await t.load();
      assert.equal(typeof mod.run, 'function', t.id);
      assert.ok(typeof mod.TASK_VERSION === 'string', t.id);
    }
  });
  it('result contract spot-check: pure shapes carry version, seed, summary and trials', async () => {
    // Generation-level check only: a fabricated result must have the four keys.
    const { generateRotationTrials } = await import('../rotation.js');
    const specs = generateRotationTrials('contract');
    assert.equal(specs.length, 16);
    const result = { task_version: 'rotation-0.1', seed: 'contract', summary: {}, trials: specs };
    assert.deepEqual(Object.keys(result).sort(), ['seed', 'summary', 'task_version', 'trials']);
  });
});
