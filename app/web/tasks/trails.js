// Trails: connect circles in order, switching between numbers and letters.
import { shuffled, el } from './common.js';
import { onStage, button } from './kit.js';

export const TASK_VERSION = 'trails-0.1';
export const PAIRS = 8;

export const numbers = Array.from({ length: PAIRS }, (_, i) => String(i + 1));
export const alternating = numbers.flatMap((n, i) => [n, String.fromCharCode(65 + i)]);

/** Centre points in percent: one in each cell of a 4 by 4 grid, nudged so it does not look like one. */
export function places(rng, count) {
  const cells = shuffled(Array.from({ length: 16 }, (_, i) => i), rng).slice(0, count);
  return cells.map((c) => [12.5 + 25 * (c % 4) + (rng() - 0.5) * 9, 12.5 + 25 * Math.floor(c / 4) + (rng() - 0.5) * 9]);
}

export function scoreTrails([plain, mixed]) {
  const seconds = (t) => Math.round(t.ms / 100) / 10;
  return {
    score: seconds(mixed),
    summary: { 'Numbers and letters': `${seconds(mixed)} s`, 'Numbers only': `${seconds(plain)} s`, 'Wrong presses': plain.errors + mixed.errors },
  };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  async function trail(labels) {
    const status = el('p', 'task-progress task-muted', `Start with ${labels[0]}`);
    const points = places(rng, labels.length);
    const circles = labels.map((label, i) => {
      const b = button(label, 'task-circle');
      b.style.left = `${points[i][0]}%`;
      b.style.top = `${points[i][1]}%`;
      return b;
    });
    const board = el('div', 'task-board');
    board.append(...shuffled(circles, rng)); // Tab order must not give the answer away.
    kit.screen(status, board);
    await kit.frame();
    const start = performance.now();
    return kit.until((done, on) => {
      let next = 0;
      let errors = 0;
      circles.forEach((b, i) => on.on(b, 'click', () => {
        if (i < next) return;
        if (i !== next) {
          errors += 1;
          status.textContent = next ? `Not yet. You are after ${labels[next - 1]}.` : `Start with ${labels[0]}`;
          return;
        }
        b.classList.add('done');
        next += 1;
        status.textContent = `${next} of ${labels.length}`;
        if (next === labels.length) done({ labels, points, errors, ms: Math.round(performance.now() - start) });
      }));
    });
  }
  await kit.intro('Trails, part 1', ['Press the circles in order, from 1 to 8, as fast as you can. The clock starts when they appear.'], 'Start part 1');
  const plain = await trail(numbers);
  await kit.intro('Trails, part 2', ['Now switch between numbers and letters: 1, A, 2, B, 3, C, and so on up to 8, H. The clock starts when they appear.'], 'Start part 2');
  const mixed = await trail(alternating);
  return { task_version: TASK_VERSION, trials: [plain, mixed], ...scoreTrails([plain, mixed]) };
});
