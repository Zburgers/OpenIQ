// Registry of the optional experimental tasks. Each entry lazy-loads its
// task module; each module exports run(container, {signal, seed}).
export const TASKS = [
  {
    id: 'digit-span',
    title: 'Digit span',
    minutes: 5,
    blurb: 'Remember strings of digits, forwards and then backwards.',
    load: () => import('./digit-span.js'),
  },
  {
    id: 'symbol-match',
    title: 'Symbol match',
    minutes: 2,
    blurb: 'Decide as fast as you can whether a target symbol is in each row.',
    load: () => import('./symbol-match.js'),
  },
  {
    id: 'rotation',
    title: 'Rotation',
    minutes: 4,
    blurb: 'Is the right figure a rotation of the left one, or its mirror image?',
    load: () => import('./rotation.js'),
  },
];
