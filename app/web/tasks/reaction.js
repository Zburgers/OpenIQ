// Reaction time: press as soon as the panel changes. Fifteen trials after one practice.
import { el } from './common.js';
import { onStage, median, button } from './kit.js';

export const TASK_VERSION = 'reaction-0.1';
export const TRIALS = 15;
export const TOO_FAST = 100;

export const delays = (rng, n = TRIALS) => Array.from({ length: n }, () => Math.round(1200 + rng() * 2300));

export function scoreReaction(trials) {
  const times = trials.filter((t) => !t.practice).map((t) => t.rt_ms);
  const early = trials.reduce((n, t) => n + t.early, 0);
  const typical = Math.round(median(times));
  return {
    score: typical,
    summary: { 'Typical reaction time': `${typical} ms`, Fastest: `${Math.round(Math.min(...times))} ms`, 'Pressed too early': early },
  };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  await kit.intro('Reaction time', [
    'Wait until the panel turns solid and says "Now". Then click it, tap it or press the space bar as fast as you can.',
    'The wait is different every time. If you press too early, that try starts again.',
  ]);
  const trials = [];
  const plan = [1800, ...delays(rng)];
  for (const [i, delay] of plan.entries()) {
    const panel = button('Wait', 'task-panel');
    kit.screen(el('p', 'task-muted task-progress', i ? `${i} of ${TRIALS}` : 'Practice'), panel);
    panel.focus();
    const press = () => kit.until((done, on) => {
      on.on(panel, 'pointerdown', () => done(performance.now()));
      on.on(document, 'keydown', (e) => {
        if (e.code === 'Space' && !e.repeat) { e.preventDefault(); done(performance.now()); }
      });
      // The key-up of a space press would also click the button.
      on.on(panel, 'keyup', (e) => { if (e.code === 'Space') e.preventDefault(); });
    });
    let early = 0;
    for (;;) {
      panel.classList.remove('now');
      panel.textContent = 'Wait';
      let tooSoon = await kit.until((done, on) => {
        on.after(delay, () => done(false));
        on.on(panel, 'pointerdown', () => done(true));
        on.on(document, 'keydown', (e) => { if (e.code === 'Space' && !e.repeat) { e.preventDefault(); done(true); } });
      });
      let rt = 0;
      if (!tooSoon) {
        panel.classList.add('now');
        panel.textContent = 'Now';
        const answer = press();
        await kit.frame();
        const shown = performance.now();
        rt = Math.round(await answer - shown);
        tooSoon = rt < TOO_FAST; // nobody reacts this fast, so it was a guess
      }
      panel.classList.remove('now');
      if (!tooSoon) {
        trials.push({ delay, rt_ms: rt, early, practice: i === 0 });
        panel.textContent = `${rt} ms`;
        await kit.wait(700);
        break;
      }
      early += 1;
      panel.textContent = 'Too early. Wait for "Now".';
      await kit.wait(1200);
    }
  }
  return { task_version: TASK_VERSION, trials, ...scoreReaction(trials) };
});
