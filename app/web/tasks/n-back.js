// Two-back: is this letter the same as the one two steps ago?
import { intBelow, shuffled, el } from './common.js';
import { onStage, button } from './kit.js';

export const TASK_VERSION = 'n-back-0.1';
export const LETTERS = 'BFHKMQRT';
export const BACK = 2;

/** n letters with exactly `matches` two-back matches. */
export function letters(rng, n, matches) {
  const spots = new Set(shuffled(Array.from({ length: n - BACK }, (_, i) => i + BACK), rng).slice(0, matches));
  const out = [];
  for (let i = 0; i < n; i += 1) {
    if (spots.has(i)) out.push(out[i - BACK]);
    else {
      const pool = [...LETTERS].filter((l) => i < BACK || l !== out[i - BACK]);
      out.push(pool[intBelow(rng, pool.length)]);
    }
  }
  return out;
}

export function scoreBack(trials) {
  const real = trials.filter((t) => !t.practice);
  const targets = real.filter((t) => t.match);
  const others = real.filter((t) => !t.match);
  const hits = targets.filter((t) => t.pressed).length;
  const alarms = others.filter((t) => t.pressed).length;
  return {
    score: Math.round(100 * (hits / targets.length - alarms / others.length)),
    summary: { Score: `${Math.round(100 * (hits / targets.length - alarms / others.length))} of 100`, 'Matches caught': `${hits} of ${targets.length}`, 'False alarms': `${alarms} of ${others.length}` },
  };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  await kit.intro('Two-back', [
    'Letters appear one at a time. Press Match, or the space bar, when a letter is the same as the one two steps before it.',
    'Example: in K, M, K the last K is a match. In K, K it is not, because it is only one step back.',
  ]);
  const trials = [];
  async function block(n, matches, practice) {
    const list = letters(rng, n, matches);
    const status = el('p', 'task-progress task-muted', '');
    const letter = el('div', 'task-digit', '');
    const stage = el('div', 'task-digit-stage');
    stage.append(letter);
    const match = button('Match', 'btn btn-primary task-wide');
    kit.screen(status, stage, match);
    match.focus();
    await kit.wait(700);
    for (const [i, value] of list.entries()) {
      status.textContent = practice ? `Practice, ${i + 1} of ${n}` : `${i + 1} of ${n}`;
      letter.textContent = value;
      const isMatch = i >= BACK && list[i - BACK] === value;
      const pressed = await kit.until((done, on) => {
        let hit = false;
        const press = () => {
          if (hit) return;
          hit = true;
          match.classList.add('pressed');
          if (practice) status.textContent = isMatch ? 'Yes, a match.' : 'No, that was not a match.';
        };
        on.on(match, 'pointerdown', press);
        on.on(document, 'keydown', (e) => { if (e.code === 'Space') { e.preventDefault(); if (!e.repeat) press(); } });
        on.after(900, () => { letter.textContent = ''; });
        on.after(2300, () => done(hit));
      });
      match.classList.remove('pressed');
      if (practice && isMatch && !pressed) { status.textContent = 'That one was a match.'; await kit.wait(1000); }
      trials.push({ letter: value, match: isMatch, pressed, practice });
    }
  }
  await block(10, 3, true);
  await kit.note('Now the real one: 40 letters, no feedback.', 2000);
  await block(40, 12, false);
  return { task_version: TASK_VERSION, trials, ...scoreBack(trials) };
});
