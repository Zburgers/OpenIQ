// Digit span: working memory, forward then backward. Digits appear one at
// a time (1000 ms each, 250 ms gap), then the answer is typed. Starts at
// length 3, two trials per length, stops a phase after both trials at one
// length fail, capped at length 9. Raw results only.

import { makeRng, intBelow, throwIfAborted, sleep, onAbort, abortError, makeCleanup, el } from './common.js';

export const TASK_VERSION = 'digit-span-0.1';
export const START_LENGTH = 3;
export const MAX_LENGTH = 9;
export const SHOW_MS = 1000;
export const GAP_MS = 250;

// --- Pure generation / scoring (Node-testable) ---

export function generateDigitSequence(rng, length) {
  const out = [];
  for (let i = 0; i < length; i++) out.push(intBelow(rng, 10));
  return out;
}

// The stopping rule: a length is failed only when both trials fail.
export function pairFailed(results) {
  return results.length === 2 && results[0] === false && results[1] === false;
}

// Longest length with at least one correct recall; 0 when none correct.
export function longestCorrectLength(records) {
  let best = 0;
  for (const r of records) {
    if (r.correct && r.length > best) best = r.length;
  }
  return best;
}

export function scorePhase(trials, phase) {
  return longestCorrectLength(trials.filter((t) => t.phase === phase && !t.practice));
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
      const trials = [];
      showInstructions();
      await waitStart('Start practice');
      throwIfAborted(signal);

      // 2 practice trials with feedback: one forward, one backward.
      await doTrial({ phase: 'forward', length: 2, practice: true, trials });
      await doTrial({ phase: 'backward', length: 2, practice: true, trials });

      showLabel('Now the main trials. No feedback from here on.');
      await sleep(1500, signal);

      for (const phase of ['forward', 'backward']) {
        for (let length = START_LENGTH; length <= MAX_LENGTH; length++) {
          const results = [];
          for (let t = 0; t < 2; t++) {
            const correct = await doTrial({ phase, length, practice: false, trials, trialInLength: t + 1 });
            results.push(correct);
          }
          if (pairFailed(results)) break;
        }
      }

      const summary = {
        forward_span: scorePhase(trials, 'forward'),
        backward_span: scorePhase(trials, 'backward'),
      };
      showDone(summary);
      return {
        task_version: TASK_VERSION, seed: seedUsed, trials, score: summary.forward_span + summary.backward_span,
        summary: {
          'Longest forward length': summary.forward_span,
          'Longest backward length': summary.backward_span,
        },
      };
    }

    function showInstructions() {
      container.innerHTML = '';
      const root = el('div', 'task');
      root.appendChild(el('h2', null, 'Digit span'));
      const p1 = el(
        'p',
        null,
        'Digits appear one at a time. Type them back afterwards: first in the same order, ' +
          'then in reverse order. It starts at 3 digits and gets longer until both tries at one length fail.'
      );
      const p2 = el('p', 'task-muted', 'First two short practice tries with feedback, then the main trials with no feedback.');
      root.append(p1, p2);
      const btn = el('button', 'btn btn-primary', 'Start practice');
      btn.type = 'button';
      root.appendChild(btn);
      container.appendChild(root);
      btn.focus();
    }

    function waitStart(label) {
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

    function showLabel(text) {
      container.innerHTML = '';
      const root = el('div', 'task');
      root.appendChild(el('p', null, text));
      container.appendChild(root);
    }

    async function doTrial({ phase, length, practice, trials, trialInLength = 1 }) {
      throwIfAborted(signal);
      container.innerHTML = '';
      const root = el('div', 'task');
      const head = el(
        'p',
        'task-progress task-muted',
        (practice ? 'Practice' : phase === 'forward' ? `Forward, ${length} digits` : `Backward, ${length} digits`)
      );
      const stage = el('div', 'task-digit-stage');
      const digit = el('div', 'task-digit', '');
      stage.appendChild(digit);
      root.append(head, stage);
      container.appendChild(root);

      const digits = generateDigitSequence(rng, length);
      for (const d of digits) {
        digit.textContent = String(d);
        await sleep(SHOW_MS, signal);
        digit.textContent = '';
        await sleep(GAP_MS, signal);
      }

      const expected = phase === 'forward' ? digits.join('') : digits.slice().reverse().join('');
      const response = await askRecall(root, phase);
      const correct = response === expected;
      trials.push({ phase, trial_in_length: trialInLength, length, digits, expected, response, correct, practice });

      if (practice) {
        const fb = el('div', 'task-feedback', correct ? 'Correct.' : `Not quite — the answer was ${expected.split('').join(' ')}.`);
        root.appendChild(fb);
        await sleep(1800, signal);
      }
      return correct;
    }

    function askRecall(root, phase) {
      return new Promise((res, rej) => {
        const unsub = onAbort(signal, () => rej(abortError()));
        const row = el('div', 'task-recall-row');
        const input = document.createElement('input');
        input.type = 'text';
        input.inputMode = 'numeric';
        input.autocomplete = 'off';
        input.setAttribute(
          'aria-label',
          phase === 'forward' ? 'Type the digits in order' : 'Type the digits in reverse order'
        );
        const btn = el('button', 'btn btn-primary', 'Submit');
        btn.type = 'button';
        row.append(input, btn);
        root.appendChild(row);
        input.focus();
        const submit = () => {
          const value = input.value.replace(/\D/g, '');
          cleanup();
          res(value);
        };
        const onKey = (e) => {
          if (e.key === 'Enter') submit();
        };
        function cleanup() {
          unsub();
          btn.removeEventListener('click', submit);
          input.removeEventListener('keydown', onKey);
        }
        btn.addEventListener('click', submit);
        input.addEventListener('keydown', onKey);
      });
    }

    function showDone(summary) {
      container.innerHTML = '';
      const root = el('div', 'task', null);
      root.classList.add('task-done');
      root.appendChild(el('h2', null, 'Finished'));
      root.appendChild(el('p', null, `Longest forward length correct: ${summary.forward_span}`));
      root.appendChild(el('p', null, `Longest backward length correct: ${summary.backward_span}`));
      container.appendChild(root);
    }
  });
}
