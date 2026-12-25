import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  generateDigitSequence,
  pairFailed,
  longestCorrectLength,
  scorePhase,
  START_LENGTH,
  MAX_LENGTH,
} from '../digit-span.js';
import { makeRng } from '../common.js';

describe('generateDigitSequence', () => {
  it('has the requested length of decimal digits', () => {
    const seq = generateDigitSequence(makeRng(1), 5);
    assert.equal(seq.length, 5);
    for (const d of seq) assert.ok(Number.isInteger(d) && d >= 0 && d <= 9);
  });
  it('is deterministic for the same seed', () => {
    assert.deepEqual(generateDigitSequence(makeRng(7), 6), generateDigitSequence(makeRng(7), 6));
  });
  it('differs across seeds', () => {
    assert.notDeepEqual(generateDigitSequence(makeRng(7), 9), generateDigitSequence(makeRng(8), 9));
  });
});

describe('span stopping rule', () => {
  it('a length fails only when both trials fail', () => {
    assert.equal(pairFailed([false, false]), true);
    assert.equal(pairFailed([true, false]), false);
    assert.equal(pairFailed([false, true]), false);
    assert.equal(pairFailed([true, true]), false);
  });
  it('needs exactly two trials', () => {
    assert.equal(pairFailed([false]), false);
    assert.equal(pairFailed([]), false);
    assert.equal(pairFailed([false, false, false]), false);
  });
  it('start length is 3 and cap is 9', () => {
    assert.equal(START_LENGTH, 3);
    assert.equal(MAX_LENGTH, 9);
  });
});

describe('longestCorrectLength', () => {
  it('returns the longest correct length', () => {
    const records = [
      { length: 3, correct: true },
      { length: 4, correct: true },
      { length: 4, correct: false },
      { length: 5, correct: false },
      { length: 5, correct: false },
      { length: 6, correct: true },
    ];
    assert.equal(longestCorrectLength(records), 6);
  });
  it('returns 0 when nothing was correct', () => {
    assert.equal(longestCorrectLength([{ length: 3, correct: false }]), 0);
    assert.equal(longestCorrectLength([]), 0);
  });
  it('scorePhase ignores practice trials and other phases', () => {
    const trials = [
      { phase: 'forward', length: 9, correct: true, practice: true },
      { phase: 'forward', length: 4, correct: true, practice: false },
      { phase: 'backward', length: 7, correct: true, practice: false },
    ];
    assert.equal(scorePhase(trials, 'forward'), 4);
    assert.equal(scorePhase(trials, 'backward'), 7);
  });
});
