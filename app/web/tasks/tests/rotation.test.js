import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import {
  isChiral,
  chiralShapes,
  generateRotationTrials,
  scoreRotationTrials,
  median,
  shapeSVG,
  ANGLES_DEG,
  N_TRIALS,
} from '../rotation.js';

describe('isChiral', () => {
  it('accepts known chiral shapes', () => {
    assert.equal(isChiral([[1, 0], [2, 0], [0, 1], [1, 1], [1, 2]]), true); // F pentomino
    assert.equal(isChiral([[0, 0], [0, 1], [0, 2], [1, 2]]), true); // L tetromino
    assert.equal(isChiral([[0, 1], [1, 1], [1, 0], [2, 0]]), true); // S tetromino
  });
  it('rejects symmetric shapes', () => {
    assert.equal(isChiral([[0, 0], [1, 0], [0, 1], [1, 1]]), false); // square
    assert.equal(isChiral([[0, 0], [1, 0], [2, 0]]), false); // straight tromino
    assert.equal(isChiral([[0, 0], [1, 0], [2, 0], [1, 1], [1, 2]]), false); // T pentomino
  });
  it('every shipped shape verifies chiral', () => {
    const shapes = chiralShapes();
    assert.ok(shapes.length >= 3, `only ${shapes.length} chiral shapes`);
    for (const s of shapes) assert.equal(isChiral(s.cells), true, s.name);
  });
});

describe('generateRotationTrials', () => {
  it('makes 16 trials', () => {
    assert.equal(generateRotationTrials(1).length, N_TRIALS);
  });
  it('balances angles: 4 trials each of 0/60/120/180', () => {
    const counts = {};
    for (const t of generateRotationTrials(2)) {
      counts[t.angleDeg] = (counts[t.angleDeg] || 0) + 1;
    }
    assert.deepEqual(counts, { 0: 4, 60: 4, 120: 4, 180: 4 });
    assert.deepEqual([...ANGLES_DEG].sort((a, b) => a - b), [0, 60, 120, 180]);
  });
  it('mirrors exactly half, two per angle', () => {
    const trials = generateRotationTrials(3);
    assert.equal(trials.filter((t) => t.mirrored).length, 8);
    for (const angle of ANGLES_DEG) {
      const at = trials.filter((t) => t.angleDeg === angle);
      assert.equal(at.filter((t) => t.mirrored).length, 2, `angle ${angle}`);
    }
  });
  it('uses only chiral shapes', () => {
    for (const t of generateRotationTrials(4)) {
      assert.equal(isChiral(t.shape.cells), true, t.shape.name);
    }
  });
  it('is deterministic for the same seed', () => {
    assert.deepEqual(generateRotationTrials(9), generateRotationTrials(9));
  });
  it('differs across seeds', () => {
    assert.notDeepEqual(generateRotationTrials(9), generateRotationTrials(10));
  });
});

describe('median', () => {
  it('handles odd, even and empty input', () => {
    assert.equal(median([300, 100, 200]), 200);
    assert.equal(median([100, 300]), 200);
    assert.equal(median([]), null);
    assert.equal(median([150]), 150);
  });
});

describe('scoreRotationTrials', () => {
  it('counts correct of 16 and the median time of correct trials', () => {
    const trials = [
      { correct: true, practice: true, rt_ms: 10 },
      { correct: true, rt_ms: 100 },
      { correct: false, rt_ms: 5000 },
      { correct: true, rt_ms: 300 },
      { correct: true, rt_ms: 200 },
    ];
    assert.deepEqual(scoreRotationTrials(trials), { correct: 3, total: 4, median_correct_rt_ms: 200 });
  });
  it('median is null with no correct trials', () => {
    assert.deepEqual(scoreRotationTrials([{ correct: false, rt_ms: 100 }]), {
      correct: 0,
      total: 1,
      median_correct_rt_ms: null,
    });
  });
});

describe('shapeSVG', () => {
  it('renders an svg with one rect per cell', () => {
    const cells = [[0, 0], [1, 0], [0, 1]];
    const s = shapeSVG(cells, { angleDeg: 60, mirrored: true });
    assert.ok(s.includes('<svg'));
    assert.equal(s.match(/<rect /g).length, 3);
    assert.ok(s.includes('rotate(60)'));
  });
});
