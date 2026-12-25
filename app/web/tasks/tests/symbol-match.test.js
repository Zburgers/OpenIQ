import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { makeRng } from '../common.js';
import {
  symbolSVG,
  generateSymbolTrials,
  presentFlags,
  scoreSymbolTrials,
  SYMBOL_COUNT,
  ROW_SIZE,
} from '../symbol-match.js';

describe('symbolSVG', () => {
  it('renders one inline svg per symbol id', () => {
    for (let id = 0; id < SYMBOL_COUNT; id++) {
      const s = symbolSVG(id);
      assert.ok(s.includes('<svg'), `id ${id} has no svg`);
      assert.ok(s.includes('</svg>'), `id ${id} is not closed`);
    }
  });
  it('all glyphs differ', () => {
    const set = new Set(Array.from({ length: SYMBOL_COUNT }, (_, i) => symbolSVG(i)));
    assert.equal(set.size, SYMBOL_COUNT);
  });
});

describe('generateSymbolTrials', () => {
  it('present is exactly half for an even count', () => {
    const trials = generateSymbolTrials(11, 40);
    assert.equal(trials.length, 40);
    assert.equal(trials.filter((t) => t.present).length, 20);
  });
  it('is deterministic for the same seed', () => {
    assert.deepEqual(generateSymbolTrials(5, 20), generateSymbolTrials(5, 20));
  });
  it('differs across seeds', () => {
    assert.notDeepEqual(generateSymbolTrials(5, 20), generateSymbolTrials(6, 20));
  });
  it('targets are two distinct symbols, rows are five distinct symbols', () => {
    for (const t of generateSymbolTrials(3, 60)) {
      assert.equal(t.targets.length, 2);
      assert.notEqual(t.targets[0], t.targets[1]);
      assert.equal(t.row.length, ROW_SIZE);
      assert.equal(new Set(t.row).size, ROW_SIZE);
      for (const id of [...t.targets, ...t.row]) {
        assert.ok(id >= 0 && id < SYMBOL_COUNT);
      }
    }
  });
  it('present rows contain a target, absent rows contain none', () => {
    for (const t of generateSymbolTrials(3, 60)) {
      const hits = t.row.filter((id) => t.targets.includes(id)).length;
      if (t.present) assert.ok(hits >= 1, JSON.stringify(t));
      else assert.equal(hits, 0, JSON.stringify(t));
    }
  });
});

describe('scoreSymbolTrials', () => {
  it('counts attempted, correct and incorrect, ignoring practice', () => {
    const trials = [
      { correct: true, practice: true },
      { correct: true },
      { correct: false },
      { correct: true },
    ];
    assert.deepEqual(scoreSymbolTrials(trials), { attempted: 3, correct: 2, incorrect: 1 });
  });
  it('empty input scores zero', () => {
    assert.deepEqual(scoreSymbolTrials([]), { attempted: 0, correct: 0, incorrect: 0 });
  });
});

describe('presentFlags', () => {
  it('is balanced in every block of 10 and does not alternate', () => {
    for (let seed = 1; seed <= 50; seed++) {
      const gen = presentFlags(makeRng(seed));
      const flags = Array.from({ length: 100 }, () => gen.next().value);
      for (let i = 0; i < 100; i += 10) assert.equal(flags.slice(i, i + 10).filter(Boolean).length, 5);
      const repeats = flags.filter((f, i) => i && f === flags[i - 1]).length;
      assert.ok(repeats > 20, `seed ${seed}: ${repeats} repeats`);
    }
  });
});
