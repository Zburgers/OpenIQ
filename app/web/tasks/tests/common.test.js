import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { seedToInt, mulberry32, makeRng, intBelow, shuffled, sleep, abortError } from '../common.js';

describe('seedToInt', () => {
  it('is stable for the same input', () => {
    assert.equal(seedToInt('abc'), seedToInt('abc'));
    assert.equal(seedToInt(42), seedToInt(42));
  });
  it('maps finite numbers to themselves as uint32', () => {
    assert.equal(seedToInt(7), 7);
  });
});

describe('makeRng', () => {
  it('same seed gives the same sequence', () => {
    const a = makeRng('seed-1');
    const b = makeRng('seed-1');
    assert.deepEqual(Array.from({ length: 20 }, () => a()), Array.from({ length: 20 }, () => b()));
  });
  it('different seeds give different sequences', () => {
    const a = makeRng('seed-1');
    const b = makeRng('seed-2');
    const sa = Array.from({ length: 20 }, () => a());
    const sb = Array.from({ length: 20 }, () => b());
    assert.notDeepEqual(sa, sb);
  });
  it('values stay in [0, 1)', () => {
    const rng = makeRng(123);
    for (let i = 0; i < 1000; i++) {
      const v = rng();
      assert.ok(v >= 0 && v < 1);
    }
  });
  it('intBelow stays in range', () => {
    const rng = makeRng(9);
    for (let i = 0; i < 500; i++) {
      const v = intBelow(rng, 10);
      assert.ok(Number.isInteger(v) && v >= 0 && v < 10);
    }
  });
  it('shuffled is a deterministic permutation', () => {
    const rng = makeRng('x');
    const out = shuffled([0, 1, 2, 3, 4], rng);
    assert.deepEqual([...out].sort((x, y) => x - y), [0, 1, 2, 3, 4]);
    assert.deepEqual(out, shuffled([0, 1, 2, 3, 4], makeRng('x')));
  });
  it('mulberry32 matches makeRng for the same int seed', () => {
    const a = mulberry32(99);
    const b = makeRng(99);
    assert.equal(a(), b());
  });
});

describe('sleep / abort', () => {
  it('resolves after the delay', async () => {
    const t0 = Date.now();
    await sleep(20, null);
    assert.ok(Date.now() - t0 >= 15);
  });
  it('rejects with AbortError when already aborted', async () => {
    const c = new AbortController();
    c.abort();
    await assert.rejects(sleep(50, c.signal), (e) => e.name === 'AbortError');
  });
  it('rejects with AbortError when aborted mid-sleep', async () => {
    const c = new AbortController();
    const p = sleep(5000, c.signal);
    c.abort();
    await assert.rejects(p, (e) => e.name === 'AbortError');
  });
  it('abortError carries the AbortError name', () => {
    assert.equal(abortError().name, 'AbortError');
  });
});
