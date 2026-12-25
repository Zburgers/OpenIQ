// Block span: watch blocks light up, then press them in the same order.
import { shuffled, el } from './common.js';
import { pairFailed, longestCorrectLength } from './digit-span.js';
import { onStage, button } from './kit.js';

export const TASK_VERSION = 'block-span-0.1';
export const MAX = 9;
// Percent positions of nine scattered blocks. They never overlap.
export const BLOCKS = [[8, 10], [40, 4], [74, 12], [22, 36], [56, 32], [80, 48], [6, 66], [38, 70], [68, 76]];

export const sequence = (rng, length) => shuffled(BLOCKS.map((_, i) => i), rng).slice(0, length);

export function scoreBlocks(trials) {
  const real = trials.filter((t) => !t.practice);
  const longest = longestCorrectLength(real);
  return { score: longest, summary: { 'Longest sequence': longest, 'Sequences right': `${real.filter((t) => t.correct).length} of ${real.length}` } };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  await kit.intro('Block span', [
    'Blocks light up one after another. When they stop, press the same blocks in the same order.',
    'It starts with three blocks and gets longer until you miss two in a row at one length.',
  ]);
  const trials = [];
  async function attempt(length, practice) {
    const order = sequence(rng, length);
    const status = el('p', 'task-progress task-muted', 'Watch');
    const blocks = BLOCKS.map(([x, y], i) => {
      const b = button('', 'task-block');
      b.setAttribute('aria-label', `Block ${i + 1}`);
      b.style.left = `${x}%`;
      b.style.top = `${y}%`;
      b.disabled = true;
      return b;
    });
    const board = el('div', 'task-board');
    board.append(...blocks);
    kit.screen(status, board);
    await kit.wait(800);
    for (const i of order) {
      blocks[i].classList.add('lit');
      await kit.wait(650);
      blocks[i].classList.remove('lit');
      await kit.wait(300);
    }
    status.textContent = `Your turn: ${length} blocks`;
    blocks.forEach((b) => { b.disabled = false; });
    const response = await kit.until((done, on) => {
      const pressed = [];
      blocks.forEach((b, i) => on.on(b, 'click', () => {
        pressed.push(i);
        b.classList.add('lit');
        on.after(180, () => b.classList.remove('lit'));
        status.textContent = `${pressed.length} of ${length}`;
        if (pressed.length === length) {
          b.classList.remove('lit');
          done(pressed);
        }
      }));
    });
    const correct = response.every((v, i) => v === order[i]);
    trials.push({ length, order, response, correct, practice });
    blocks.forEach((b) => { b.disabled = true; });
    status.textContent = practice ? (correct ? 'Right.' : 'Not quite. The order matters.') : 'Next one coming up';
    await kit.wait(practice ? 1300 : 500);
    return correct;
  }
  await attempt(2, true);
  await kit.note('Now the real ones. No feedback from here.');
  for (let length = 3; length <= MAX; length += 1) {
    if (pairFailed([await attempt(length, false), await attempt(length, false)])) break;
  }
  return { task_version: TASK_VERSION, trials, ...scoreBlocks(trials) };
});
