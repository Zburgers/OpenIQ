// Colour words (a Stroop test): name the ink colour and ignore the word.
import { intBelow, shuffled, el } from './common.js';
import { onStage, median, button } from './kit.js';

export const TASK_VERSION = 'colour-words-0.1';
export const COLOURS = ['Red', 'Blue', 'Green', 'Yellow'];

/** Half the words match their ink. Every ink colour is used equally often in each half. */
export function words(rng, n = 48) {
  const list = [];
  for (let i = 0; i < n / 2; i += 1) {
    const ink = i % COLOURS.length;
    list.push({ ink, word: ink });
    list.push({ ink, word: (ink + 1 + intBelow(rng, COLOURS.length - 1)) % COLOURS.length });
  }
  return shuffled(list, rng);
}

export function scoreWords(trials) {
  const real = trials.filter((t) => !t.practice);
  const right = real.filter((t) => t.correct);
  const perMinute = Math.round((60000 * right.length) / real.reduce((sum, t) => sum + t.rt_ms, 0));
  const same = median(right.filter((t) => t.word === t.ink).map((t) => t.rt_ms));
  const clash = median(right.filter((t) => t.word !== t.ink).map((t) => t.rt_ms));
  return {
    score: perMinute,
    summary: {
      'Right answers per minute': perMinute,
      Accuracy: `${right.length} of ${real.length}`,
      'Extra time when the word clashes': same === null || clash === null ? 'Not enough right answers' : `${Math.round(clash - same)} ms`,
    },
  };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  await kit.intro('Colour words', [
    'A colour word appears in coloured ink. Choose the colour of the ink, not the word.',
    'Use the buttons or keys 1 to 4. Be fast, but be right. This test needs you to tell red, blue, green and yellow apart.',
  ]);
  const trials = [];
  async function ask({ ink, word }, label, practice) {
    const status = el('p', 'task-progress task-muted', label);
    const shown = el('div', `task-word ink-${COLOURS[ink].toLowerCase()}`, COLOURS[word]);
    const stage = el('div', 'task-digit-stage');
    const row = el('div', 'task-choice-row task-four');
    const choices = COLOURS.map((name, i) => button(`${i + 1} ${name}`));
    row.append(...choices);
    kit.screen(status, stage, row);
    await kit.wait(350);
    stage.append(shown);
    await kit.frame();
    const start = performance.now();
    const chosen = await kit.until((done, on) => {
      choices.forEach((b, i) => on.on(b, 'click', () => done(i)));
      on.on(document, 'keydown', (e) => { if (!e.repeat && /^[1-4]$/.test(e.key)) done(Number(e.key) - 1); });
    });
    const correct = chosen === ink;
    trials.push({ ink, word, chosen, correct, rt_ms: Math.max(1, Math.round(performance.now() - start)), practice });
    if (practice) { status.textContent = correct ? 'Right.' : `The ink was ${COLOURS[ink].toLowerCase()}.`; await kit.wait(1000); }
  }
  for (const w of words(rng, 8).slice(0, 4)) await ask(w, 'Practice', true);
  await kit.note('Now the real ones: 48 words, no feedback.');
  for (const [i, w] of words(rng).entries()) await ask(w, `${i + 1} of 48`, false);
  return { task_version: TASK_VERSION, trials, ...scoreWords(trials) };
});
