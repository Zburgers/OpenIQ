import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { makeRng } from '../common.js';
import { median } from '../kit.js';
import { delays, scoreReaction, TRIALS } from '../reaction.js';
import { BLOCKS, scoreBlocks, sequence } from '../block-span.js';
import { BACK, letters, scoreBack } from '../n-back.js';
import { COLOURS, scoreWords, words } from '../colour-words.js';
import { alternating, places, scoreTrails } from '../trails.js';
import { questions, RULES, scoreSeries } from '../number-series.js';

const seeds = Array.from({ length: 300 }, (_, i) => i);

it('median', () => {
  assert.equal(median([]), null);
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 2, 3]), 2.5);
});

it('reaction: waits vary within limits and practice does not count', () => {
  const waits = delays(makeRng(1));
  assert.equal(waits.length, TRIALS);
  assert.ok(waits.every((d) => d >= 1200 && d <= 3500) && new Set(waits).size > 10);
  const r = scoreReaction([{ rt_ms: 9999, early: 1, practice: true }, { rt_ms: 300, early: 0 }, { rt_ms: 200, early: 2 }, { rt_ms: 250, early: 0 }]);
  assert.equal(r.score, 250);
  assert.equal(r.summary['Pressed too early'], 3);
});

it('blocks: no repeats, no overlap, all inside the board', () => {
  for (const s of seeds) assert.equal(new Set(sequence(makeRng(s), 9)).size, 9);
  for (const [i, [x, y]] of BLOCKS.entries()) {
    assert.ok(x >= 0 && y >= 0 && x + 17 <= 100 && y + 17 <= 100, String(i));
    for (const [a, b] of BLOCKS.slice(i + 1)) assert.ok(Math.abs(a - x) >= 18 || Math.abs(b - y) >= 18, `${i}`);
  }
  assert.equal(scoreBlocks([{ length: 9, correct: true, practice: true }, { length: 3, correct: true }, { length: 4, correct: false }]).score, 3);
});

describe('two-back', () => {
  it('has exactly the planned matches', () => {
    for (const s of seeds) {
      const list = letters(makeRng(s), 40, 12);
      assert.equal(list.length, 40);
      assert.equal(list.filter((l, i) => i >= BACK && l === list[i - BACK]).length, 12);
    }
  });
  it('always pressing and never pressing both score zero', () => {
    const trial = (pressed) => [...Array(40)].map((_, i) => ({ match: i < 12, pressed }));
    assert.equal(scoreBack(trial(true)).score, 0);
    assert.equal(scoreBack(trial(false)).score, 0);
    assert.equal(scoreBack(trial(true).map((t) => ({ ...t, pressed: t.match }))).score, 100);
  });
});

it('colour words: balanced, and score counts right answers per minute', () => {
  for (const s of seeds) {
    const list = words(makeRng(s));
    assert.equal(list.length, 48);
    assert.equal(list.filter((w) => w.ink === w.word).length, 24);
    COLOURS.forEach((_, i) => assert.equal(list.filter((w) => w.ink === i).length, 12));
  }
  const r = scoreWords([{ ink: 0, word: 0, correct: true, rt_ms: 500 }, { ink: 0, word: 1, correct: true, rt_ms: 700 }, { ink: 1, word: 0, correct: false, rt_ms: 800 }]);
  assert.equal(r.score, 60);
  assert.equal(r.summary['Extra time when the word clashes'], '200 ms');
});

it('trails: right order, and circles never overlap or leave the board', () => {
  assert.equal(alternating.join(''), '1A2B3C4D5E6F7G8H');
  for (const s of seeds) {
    const p = places(makeRng(s), 16);
    for (const [i, [x, y]] of p.entries()) {
      assert.ok(x > 6.5 && x < 93.5 && y > 6.5 && y < 93.5);
      for (const [a, b] of p.slice(i + 1)) assert.ok(Math.hypot(a - x, b - y) > 13);
    }
  }
  assert.equal(scoreTrails([{ ms: 4000, errors: 1 }, { ms: 12340, errors: 2 }]).score, 12.3);
});

it('number series: twelve sensible questions for any seed', () => {
  for (const s of seeds) {
    const list = questions(makeRng(s));
    assert.equal(list.length, RULES.length);
    for (const q of list) {
      assert.ok(q.shown.length >= 5, q.rule);
      assert.ok([...q.shown, q.answer].every((n) => Number.isInteger(n) && Math.abs(n) < 10000), `${q.rule} ${q.shown}`);
      assert.ok(new Set(q.shown).size > 2, `${q.rule} ${q.shown}`);
    }
  }
  assert.equal(scoreSeries([{ correct: true, response: 1 }, { correct: false, response: null }]).score, 1);
});
