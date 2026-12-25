// Rotation: spatial reasoning. Two polyomino figures: is the right one a
// rotation of the left one, or its mirror image? 16 trials, angles
// 0/60/120/180 balanced (4 each), half mirrored. All shapes are verified
// chiral in code (isChiral). Answer with the buttons or the F/J keys.
// Raw results only.

import { makeRng, intBelow, shuffled, throwIfAborted, sleep, onAbort, abortError, makeCleanup, el } from './common.js';

export const TASK_VERSION = 'rotation-0.1';
export const ANGLES_DEG = [0, 60, 120, 180];
export const N_TRIALS = 16;
export const CELL = 26;
export const PAD = 8;

// --- Pure shapes / generation / scoring (Node-testable) ---

// Candidate shapes as cell lists. Only those passing isChiral are used.
export const SHAPES = [
  { name: 'F5', cells: [[1, 0], [2, 0], [0, 1], [1, 1], [1, 2]] },
  { name: 'L4', cells: [[0, 0], [0, 1], [0, 2], [1, 2]] },
  { name: 'S4', cells: [[0, 1], [1, 1], [1, 0], [2, 0]] },
  { name: 'P5', cells: [[0, 0], [1, 0], [0, 1], [1, 1], [0, 2]] },
  { name: 'hook6', cells: [[0, 0], [0, 1], [0, 2], [0, 3], [1, 3], [2, 3]] },
];

function normalize(cells) {
  const minX = Math.min(...cells.map((c) => c[0]));
  const minY = Math.min(...cells.map((c) => c[1]));
  return cells
    .map(([x, y]) => `${x - minX},${y - minY}`)
    .sort()
    .join(';');
}

function rotate90(cells) {
  return cells.map(([x, y]) => [-y, x]);
}

// True when no translation + 90-degree rotation superimposes the shape on
// its mirror image (lattice chirality). The on-screen 60/120-degree turns
// are display rotations of the same cell sets.
export function isChiral(cells) {
  const rotations = new Set();
  let cur = cells;
  for (let i = 0; i < 4; i++) {
    rotations.add(normalize(cur));
    cur = rotate90(cur);
  }
  const mirrored = cells.map(([x, y]) => [-x, y]);
  return !rotations.has(normalize(mirrored));
}

export function chiralShapes() {
  return SHAPES.filter((s) => isChiral(s.cells));
}

// 16 specs: each angle 4 times (2 mirrored + 2 not), order shuffled.
export function generateRotationTrials(seed) {
  const shapes = chiralShapes();
  if (shapes.length === 0) throw new Error('no chiral shapes available');
  const rng = makeRng(seed);
  const specs = [];
  for (const angleDeg of ANGLES_DEG) {
    for (const mirrored of [false, false, true, true]) {
      specs.push({ shape: shapes[intBelow(rng, shapes.length)], angleDeg, mirrored });
    }
  }
  return shuffled(specs, rng);
}

export function median(values) {
  if (values.length === 0) return null;
  const s = [...values].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 === 1 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export function scoreRotationTrials(trials) {
  const scored = trials.filter((t) => !t.practice);
  let correct = 0;
  const rts = [];
  for (const t of scored) {
    if (t.correct) {
      correct++;
      rts.push(t.rt_ms);
    }
  }
  return { correct, total: scored.length, median_correct_rt_ms: median(rts) };
}

export function shapeSVG(cells, { angleDeg = 0, mirrored = false, cell = CELL, pad = PAD } = {}) {
  const xs = cells.map((c) => c[0]);
  const ys = cells.map((c) => c[1]);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  const w = (Math.max(...xs) - minX + 1) * cell;
  const h = (Math.max(...ys) - minY + 1) * cell;
  const cx = pad + w / 2;
  const cy = pad + h / 2;
  // Square on the diagonal, so no angle clips the figure or changes its scale.
  const side = Math.hypot(w, h) + 2 * pad;
  const rects = cells
    .map(([x, y]) => {
      const rx = pad + (x - minX) * cell + 1;
      const ry = pad + (y - minY) * cell + 1;
      return `<rect x="${rx}" y="${ry}" width="${cell - 2}" height="${cell - 2}" rx="4"/>`;
    })
    .join('');
  const mirror = mirrored ? 'scale(-1 1)' : '';
  return (
    `<svg viewBox="${cx - side / 2} ${cy - side / 2} ${side} ${side}" role="img" aria-label="figure">` +
    `<g transform="translate(${cx} ${cy}) rotate(${angleDeg}) ${mirror} translate(${-cx} ${-cy})" fill="currentColor">${rects}</g></svg>`
  );
}

// --- Browser runner ---

export function run(container, { signal, seed } = {}) {
  const seedUsed = seed ?? Date.now();
  return new Promise((resolve, reject) => {
    const ui = makeCleanup();
    let settled = false;
    const off = onAbort(signal, () => fail(abortError()));
    const finish = () => {
      off();
      ui.release();
    };
    const fail = (err) => {
      if (settled) return;
      settled = true;
      finish();
      container.innerHTML = '';
      reject(err);
    };
    const done = (result) => {
      if (settled) return;
      settled = true;
      finish();
      resolve(result);
    };
    main().then(done, fail);

    async function main() {
      throwIfAborted(signal);
      showInstructions();
      await waitStart();
      throwIfAborted(signal);

      const trials = [];
      const shapes = chiralShapes();
      // 2 practice trials with feedback: one rotation, one mirror.
      const practiceSpecs = [
        { shape: shapes[0], angleDeg: 60, mirrored: false },
        { shape: shapes[0], angleDeg: 120, mirrored: true },
      ];
      for (const spec of practiceSpecs) {
        const rec = await doTrial(spec, 0, true);
        rec.trial_index = trials.length;
        rec.practice = true;
        trials.push(rec);
      }

      // Trial list is generated deterministically from the seed; practice
      // uses a fixed shape so it consumes no randomness.
      const specs = generateRotationTrials(seedUsed);
      for (const spec of specs) {
        const rec = await doTrial(spec, trials.filter((t) => !t.practice).length + 1, false);
        rec.trial_index = trials.length;
        rec.practice = false;
        trials.push(rec);
      }

      const s = scoreRotationTrials(trials);
      const summary = { correct: s.correct, total: s.total, median_correct_rt_ms: s.median_correct_rt_ms };
      showDone(summary);
      return {
        task_version: TASK_VERSION, seed: seedUsed, trials, score: summary.correct,
        summary: {
          Correct: `${summary.correct} of ${summary.total}`,
          'Median time on correct trials': summary.median_correct_rt_ms === null
            ? 'No correct trials' : `${Math.round(summary.median_correct_rt_ms)} ms`,
        },
      };
    }

    function showInstructions() {
      container.innerHTML = '';
      const root = el('div', 'task');
      root.appendChild(el('h2', null, 'Rotation'));
      root.appendChild(
        el('p', null, 'Two figures. Is the right one the same shape, just turned — or is it the mirror image?')
      );
      root.appendChild(el('p', null, 'Answer with the buttons, or the F key (turned) and J key (mirror).'));
      root.appendChild(el('p', 'task-muted', 'Two practice tries with feedback first, then 16 trials with no feedback.'));
      const btn = el('button', 'btn btn-primary', 'Start practice');
      btn.type = 'button';
      root.appendChild(btn);
      container.appendChild(root);
      btn.focus();
    }

    function waitStart() {
      return new Promise((res, rej) => {
        const btn = container.querySelector('button');
        const unsub = onAbort(signal, () => rej(abortError()));
        const onClick = () => {
          unsub();
          btn.removeEventListener('click', onClick);
          res();
        };
        btn.addEventListener('click', onClick);
      });
    }

    async function doTrial(spec, number, practice) {
      throwIfAborted(signal);
      container.innerHTML = '';
      const root = el('div', 'task');
      root.appendChild(
        el('p', 'task-progress task-muted', practice ? 'Practice' : `Trial ${number} of ${N_TRIALS}`)
      );
      const pair = el('div', 'task-rotation-pair');
      const left = el('span');
      left.innerHTML = shapeSVG(spec.shape.cells);
      left.setAttribute('aria-label', 'left figure');
      const right = el('span');
      right.innerHTML = shapeSVG(spec.shape.cells, { angleDeg: spec.angleDeg, mirrored: spec.mirrored });
      right.setAttribute('aria-label', 'right figure');
      pair.append(left, right);
      const prompt = el('p', null, 'Same shape turned, or mirror image?');
      const choices = el('div', 'task-choice-row');
      const rotBtn = el('button', 'btn', 'Turned (F)');
      rotBtn.type = 'button';
      const mirBtn = el('button', 'btn', 'Mirror (J)');
      mirBtn.type = 'button';
      choices.append(rotBtn, mirBtn);
      const fb = el('div', 'task-feedback');
      root.append(pair, prompt, choices, fb);
      container.appendChild(root);
      rotBtn.focus();

      const t0 = performance.now();
      const response = await waitAnswer(rotBtn, mirBtn);
      const correct = (response === 'mirror') === spec.mirrored;
      const trial = {
        shape: spec.shape.name,
        angle_deg: spec.angleDeg,
        mirrored: spec.mirrored,
        response,
        correct,
        rt_ms: Math.round(performance.now() - t0),
      };
      if (practice) {
        fb.textContent = correct
          ? 'Correct.'
          : spec.mirrored
            ? 'Not quite — that was the mirror image.'
            : 'Not quite — that was the same shape turned.';
        await sleep(1800, signal);
      }
      return trial;
    }

    function waitAnswer(rotBtn, mirBtn) {
      return new Promise((res, rej) => {
        const unsub = onAbort(signal, () => {
          cleanup();
          rej(abortError());
        });
        const onKey = (e) => {
          const k = e.key.toLowerCase();
          if (k === 'f') answer('rotation');
          else if (k === 'j') answer('mirror');
        };
        const onRot = () => answer('rotation');
        const onMir = () => answer('mirror');
        function answer(value) {
          cleanup();
          res(value);
        }
        function cleanup() {
          unsub();
          rotBtn.removeEventListener('click', onRot);
          mirBtn.removeEventListener('click', onMir);
          document.removeEventListener('keydown', onKey);
        }
        rotBtn.addEventListener('click', onRot);
        mirBtn.addEventListener('click', onMir);
        document.addEventListener('keydown', onKey);
      });
    }

    function showDone(summary) {
      container.innerHTML = '';
      const root = el('div', 'task task-done');
      root.appendChild(el('h2', null, 'Finished'));
      root.appendChild(el('p', null, `Correct: ${summary.correct} of ${summary.total}`));
      root.appendChild(
        el('p', null, summary.median_correct_rt_ms === null
          ? 'No correct trials, so no median time.'
          : `Median time on correct trials: ${Math.round(summary.median_correct_rt_ms)} ms`)
      );
      container.appendChild(root);
    }
  });
}
