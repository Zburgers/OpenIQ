// Symbol match: processing speed. Two target symbols on the left, five on
// the right: "Is either target in the row?" Answer with the Yes/No buttons
// or the Y/N keys. 90 seconds. All symbols are original abstract SVG
// glyphs drawn in code below. Raw counts only.

import { makeRng, intBelow, shuffled, throwIfAborted, sleep, onAbort, abortError, makeCleanup, el } from './common.js';

export const TASK_VERSION = 'symbol-match-0.1';
export const DURATION_MS = 90000;
export const ROW_SIZE = 5;

// 12 original abstract glyphs on a 48x48 grid, stroke only.
const GLYPHS = [
  '<circle cx="24" cy="24" r="12"/><circle cx="24" cy="24" r="2" fill="currentColor"/>',
  '<path d="M24 8 L40 36 L8 36 Z"/><path d="M16 28 H32"/>',
  '<rect x="12" y="12" width="24" height="24"/><path d="M24 12 V36 M12 24 H36"/>',
  '<path d="M24 6 V42 M6 24 H42 M12 12 L36 36 M36 12 L12 36"/>',
  '<path d="M10 36 Q10 10 36 10"/><circle cx="36" cy="10" r="3" fill="currentColor"/>',
  '<path d="M8 32 L18 32 L24 14 L30 32 L40 32"/>',
  '<path d="M32 8 A16 16 0 1 0 32 40"/><circle cx="32" cy="24" r="2" fill="currentColor"/>',
  '<path d="M14 10 V38 M26 10 V38 M38 10 V38"/>',
  '<path d="M24 8 L38 24 L24 40 L10 24 Z"/><circle cx="24" cy="24" r="3" fill="currentColor"/>',
  '<path d="M10 30 Q24 30 24 18 Q24 8 36 8"/>',
  '<path d="M10 14 H38 M24 14 V38 M16 38 H32"/>',
  '<path d="M10 38 L24 10 L38 38 M16 28 H32"/>',
];

export const SYMBOL_COUNT = GLYPHS.length;

export function symbolSVG(id) {
  const g = GLYPHS[id % SYMBOL_COUNT];
  return (
    `<svg viewBox="0 0 48 48" role="img" aria-label="symbol ${id % SYMBOL_COUNT}">` +
    `<g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">${g}</g></svg>`
  );
}

// --- Pure generation / scoring (Node-testable) ---

function buildTrial(rng, present) {
  const ids = shuffled([...Array(SYMBOL_COUNT).keys()], rng);
  const targets = ids.slice(0, 2);
  const pool = [...Array(SYMBOL_COUNT).keys()].filter((id) => !targets.includes(id));
  let row;
  if (present) {
    const hit = targets[intBelow(rng, 2)];
    const others = shuffled(pool, rng).slice(0, ROW_SIZE - 1);
    row = shuffled([hit, ...others], rng);
  } else {
    row = shuffled(pool, rng).slice(0, ROW_SIZE);
  }
  return { targets, row, present };
}

// Endless yes/no flags: shuffled blocks of 10, five of each, so the answer
// stays balanced but cannot be guessed from its position.
export function* presentFlags(rng) {
  for (;;) yield* shuffled([...Array(5).fill(true), ...Array(5).fill(false)], rng);
}

// count must be even so the present/absent split is exactly half.
export function generateSymbolTrials(seed, count = 120) {
  const rng = makeRng(seed);
  const nPresent = Math.floor(count / 2);
  const flags = shuffled(
    [...Array(nPresent).fill(true), ...Array(count - nPresent).fill(false)],
    rng
  );
  return flags.map((present) => buildTrial(rng, present));
}

export function scoreSymbolTrials(trials) {
  const scored = trials.filter((t) => !t.practice);
  let correct = 0;
  for (const t of scored) if (t.correct) correct++;
  return { attempted: scored.length, correct, incorrect: scored.length - correct };
}

// --- Browser runner ---

export function run(container, { signal, seed } = {}) {
  const seedUsed = seed ?? Date.now();
  return new Promise((resolve, reject) => {
    const rng = makeRng(seedUsed);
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

      // 2 practice trials with feedback: one present, one absent.
      const trials = [];
      const practiceSpecs = [buildTrial(rng, true), buildTrial(rng, false)];
      for (const spec of practiceSpecs) {
        const rec = await doTrial(spec, null, true);
        rec.trial_index = trials.length;
        rec.practice = true;
        trials.push(rec);
      }

      const deadline = performance.now() + DURATION_MS;
      const flags = presentFlags(rng);
      for (;;) {
        const remaining = deadline - performance.now();
        if (remaining <= 0) break;
        const spec = buildTrial(rng, flags.next().value);
        const answered = await doTrial(spec, remaining, false);
        if (!answered) break; // time ran out mid-trial; unanswered trial is dropped
        answered.trial_index = trials.length;
        answered.practice = false;
        trials.push(answered);
      }

      const summary = scoreSymbolTrials(trials);
      showDone(summary);
      return {
        task_version: TASK_VERSION, seed: seedUsed, trials, score: summary.correct - summary.incorrect,
        summary: {
          'Trials answered': summary.attempted,
          Correct: summary.correct,
          Incorrect: summary.incorrect,
        },
      };
    }

    function showInstructions() {
      container.innerHTML = '';
      const root = el('div', 'task');
      root.appendChild(el('h2', null, 'Symbol match'));
      root.appendChild(
        el('p', null, 'Two target symbols on the left, five symbols on the right. Is either target in the row?')
      );
      root.appendChild(
        el('p', null, 'Answer with the Yes / No buttons, or the Y and N keys. You have 90 seconds; work as fast as you can.')
      );
      root.appendChild(el('p', 'task-muted', 'Two practice tries with feedback first, then the timed trials with no feedback.'));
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

    // Returns the recorded trial, or null when time ran out before answering.
    async function doTrial(spec, timeoutMs, practice) {
      throwIfAborted(signal);
      container.innerHTML = '';
      const root = el('div', 'task');
      const head = el('p', 'task-progress task-muted', practice ? 'Practice' : 'Timed trials');
      const targets = el('div', 'task-symbol-targets');
      for (const id of spec.targets) {
        const wrap = el('span');
        wrap.innerHTML = symbolSVG(id);
        targets.appendChild(wrap);
      }
      targets.setAttribute('aria-label', 'target symbols');
      const row = el('div', 'task-symbol-row');
      for (const id of spec.row) {
        const wrap = el('span');
        wrap.innerHTML = symbolSVG(id);
        row.appendChild(wrap);
      }
      row.setAttribute('aria-label', 'row of symbols');
      const prompt = el('p', null, 'Is either target in the row?');
      const choices = el('div', 'task-choice-row');
      const yesBtn = el('button', 'btn', 'Yes (Y)');
      yesBtn.type = 'button';
      const noBtn = el('button', 'btn', 'No (N)');
      noBtn.type = 'button';
      choices.append(yesBtn, noBtn);
      const fb = el('div', 'task-feedback task-muted', practice ? '' : timeLeftText(timeoutMs));
      root.append(head, targets, row, prompt, choices, fb);
      container.appendChild(root);
      yesBtn.focus();

      const t0 = performance.now();
      const outcome = await raceAnswer(yesBtn, noBtn, timeoutMs, practice ? null : fb, deadlineTick(timeoutMs, t0, fb));
      if (!outcome) return null;
      const response = outcome.value;
      const correct = (response === 'yes') === spec.present;
      const trial = {
        trial_index: null,
        targets: spec.targets,
        row: spec.row,
        present: spec.present,
        response,
        correct,
        rt_ms: outcome.rt_ms,
      };
      if (practice) {
        fb.textContent = correct ? 'Correct.' : spec.present ? 'Not quite — a target was in the row.' : 'Not quite — no target was in the row.';
        fb.classList.remove('task-muted');
        await sleep(1800, signal);
      }
      return trial;
    }

    function timeLeftText(timeoutMs) {
      return `About ${Math.ceil(timeoutMs / 1000)} seconds left.`;
    }

    function deadlineTick(timeoutMs, t0, fb) {
      if (timeoutMs === null || !fb) return null;
      return ui.every(1000, () => {
        const left = timeoutMs - (performance.now() - t0);
        fb.textContent = left > 0 ? timeLeftText(left) : 'Time is up.';
      });
    }

    // Resolves {value, rt_ms}, or null on timeout. Rejects on abort.
    function raceAnswer(yesBtn, noBtn, timeoutMs, fb, tick) {
      return new Promise((res, rej) => {
        const t0 = performance.now();
        const unsub = onAbort(signal, () => {
          cleanup();
          rej(abortError());
        });
        const timer = timeoutMs === null ? 0 : ui.after(timeoutMs, () => {
          cleanup();
          res(null);
        });
        const onKey = (e) => {
          const k = e.key.toLowerCase();
          if (k === 'y') answer('yes');
          else if (k === 'n') answer('no');
        };
        const onYes = () => answer('yes');
        const onNo = () => answer('no');
        function answer(value) {
          cleanup();
          res({ value, rt_ms: Math.round(performance.now() - t0) });
        }
        function cleanup() {
          unsub();
          if (timer) ui.clear(timer);
          if (tick) ui.clear(tick);
          yesBtn.removeEventListener('click', onYes);
          noBtn.removeEventListener('click', onNo);
          document.removeEventListener('keydown', onKey);
        }
        yesBtn.addEventListener('click', onYes);
        noBtn.addEventListener('click', onNo);
        document.addEventListener('keydown', onKey);
      });
    }

    function showDone(summary) {
      container.innerHTML = '';
      const root = el('div', 'task task-done');
      root.appendChild(el('h2', null, 'Finished'));
      root.appendChild(el('p', null, `Trials answered: ${summary.attempted}`));
      root.appendChild(el('p', null, `Correct: ${summary.correct}`));
      root.appendChild(el('p', null, `Incorrect: ${summary.incorrect}`));
      container.appendChild(root);
    }
  });
}
