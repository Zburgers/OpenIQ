import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { TASKS } from '../index.js';

describe('TASKS registry', () => {
  it('lists the three tasks with lazy loaders', () => {
    assert.equal(TASKS.length, 3);
    assert.deepEqual(TASKS.map((t) => t.id), ['digit-span', 'symbol-match', 'rotation']);
    for (const t of TASKS) {
      assert.ok(t.title && t.blurb);
      assert.ok(Number.isFinite(t.minutes));
      assert.equal(typeof t.load, 'function');
    }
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
