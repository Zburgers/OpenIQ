// Number series: work out the rule and type the next number. Twelve original series, made fresh from the seed.
import { intBelow, el } from './common.js';
import { onStage, button } from './kit.js';

export const TASK_VERSION = 'number-series-0.1';

const grow = (first, n, step) => {
  const out = [...first];
  while (out.length < n) out.push(step(out, out.length));
  return out;
};
const last = (a) => a[a.length - 1];

/** One maker for each question, easy to hard. Each returns the shown numbers followed by the answer. */
export const RULES = [
  { rule: 'Add the same number', make: (r) => { const k = r(3, 9); return grow([r(1, 12)], 6, (a) => last(a) + k); } },
  { rule: 'Take away the same number', make: (r) => { const k = r(4, 9); return grow([r(70, 95)], 6, (a) => last(a) - k); } },
  { rule: 'Multiply by the same number', make: (r) => { const k = r(2, 3); return grow([r(2, 5)], 6, (a) => last(a) * k); } },
  { rule: 'Add two numbers in turn', make: (r) => { const k = r(2, 4); const m = k + r(3, 6); return grow([r(1, 9)], 7, (a, i) => last(a) + (i % 2 ? k : m)); } },
  { rule: 'Add one more each time', make: (r) => { const k = r(2, 5); return grow([r(1, 9)], 7, (a, i) => last(a) + k + i - 1); } },
  { rule: 'Add the two before', make: (r) => { const x = r(2, 5); return grow([x, x + r(1, 4)], 7, (a) => last(a) + a[a.length - 2]); } },
  { rule: 'Two series taking turns', make: (r) => { const k = r(3, 6); const m = r(2, 5); return grow([r(2, 9), r(50, 70)], 8, (a, i) => a[i - 2] + (i % 2 ? -m : k)); } },
  { rule: 'Double, then add', make: (r) => { const k = r(1, 4); return grow([r(2, 4)], 6, (a) => last(a) * 2 + k); } },
  { rule: 'Square numbers, shifted', make: (r) => { const s = r(1, 3); const k = r(2, 7); return Array.from({ length: 6 }, (_, i) => (i + s) ** 2 + k); } },
  { rule: 'Double and take away in turn', make: (r) => { const k = r(2, 4); return grow([r(5, 8)], 7, (a, i) => (i % 2 ? last(a) * 2 : last(a) - k)); } },
  { rule: 'The steps double', make: (r) => { const k = r(2, 4); return grow([r(1, 9)], 7, (a, i) => last(a) + k * 2 ** (i - 1)); } },
  { rule: 'Add the two before, plus a bit', make: (r) => { const k = r(1, 4); const x = r(1, 4); return grow([x, x + r(1, 4)], 7, (a) => last(a) + a[a.length - 2] + k); } },
];

export function questions(rng) {
  const r = (low, high) => low + intBelow(rng, high - low + 1);
  return RULES.map(({ rule, make }) => {
    const all = make(r);
    return { rule, shown: all.slice(0, -1), answer: last(all) };
  });
}

export function scoreSeries(trials) {
  const right = trials.filter((t) => t.correct).length;
  return { score: right, summary: { Right: `${right} of ${trials.length}`, Skipped: trials.filter((t) => t.response === null).length } };
}

export const run = (container, options) => onStage(container, options, async (kit, rng) => {
  await kit.intro('Number series', [
    'Each question shows numbers that follow a rule. Type the number that comes next.',
    'There are 12, from easy to hard, with no time limit. Example: 2, 4, 6, 8 is followed by 10.',
  ], 'Start');
  const trials = [];
  for (const [i, q] of questions(rng).entries()) {
    const input = el('input');
    input.type = 'text';
    input.inputMode = 'numeric';
    input.autocomplete = 'off';
    input.maxLength = 7;
    input.setAttribute('aria-label', 'Next number');
    const submit = button('Submit', 'btn btn-primary');
    const skip = button('Skip');
    const status = el('p', 'task-feedback', '');
    status.setAttribute('role', 'alert');
    const row = el('div', 'task-recall-row');
    row.append(input, submit, skip);
    kit.screen(el('p', 'task-progress task-muted', `${i + 1} of 12`), el('p', 'task-series', `${q.shown.join(', ')}, ?`), row, status);
    input.focus();
    const start = performance.now();
    const response = await kit.until((done, on) => {
      const send = () => {
        const text = input.value.trim().replace('\u2212', '-');
        if (/^-?\d+$/.test(text)) done(Number(text));
        else status.textContent = 'Type a whole number, or skip.';
      };
      on.on(submit, 'click', send);
      on.on(skip, 'click', () => done(null));
      on.on(input, 'keydown', (e) => { if (e.key === 'Enter' && !e.repeat) send(); });
    });
    trials.push({ ...q, response, correct: response === q.answer, rt_ms: Math.round(performance.now() - start) });
  }
  return { task_version: TASK_VERSION, trials, ...scoreSeries(trials) };
});
