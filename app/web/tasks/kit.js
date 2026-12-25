// Shared stage for the newer tests: screens, waits and key presses that all stop when the person leaves.
import { makeRng, makeCleanup, onAbort, abortError, sleep, throwIfAborted, el } from './common.js';

export const median = (values) => {
  if (!values.length) return null;
  const s = values.slice().sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export function button(label, cls = 'btn') {
  const b = el('button', cls, label);
  b.type = 'button';
  return b;
}

/** Runs main(kit, rng) on the container. Returns its result with the seed added. */
export async function onStage(container, { signal, seed } = {}, main) {
  const seedUsed = seed ?? Date.now();
  const kit = {
    /** Replace what is on screen. */
    screen(...nodes) {
      const root = el('div', 'task');
      root.append(...nodes);
      container.replaceChildren(root);
      return root;
    },
    wait: (ms) => sleep(ms, signal),
    /** The browser's next repaint, so timing starts when a change is visible. */
    frame: () => new Promise((resolve) => { requestAnimationFrame(() => requestAnimationFrame(resolve)); }),
    /** setup(done, cleanup) registers listeners on cleanup; all are removed once done(value) is called. */
    until(setup) {
      return new Promise((resolve, reject) => {
        const cleanup = makeCleanup();
        const off = onAbort(signal, () => { cleanup.release(); reject(abortError()); });
        setup((value) => { cleanup.release(); off(); resolve(value); }, cleanup);
      });
    },
    async intro(title, paragraphs, label = 'Start practice') {
      const go = button(label, 'btn btn-primary');
      kit.screen(el('h2', null, title), ...paragraphs.map((p) => el('p', null, p)), go);
      go.focus();
      await kit.until((done, on) => on.on(go, 'click', () => done()));
    },
    async note(text, ms = 1400) {
      kit.screen(el('p', 'task-note', text));
      await kit.wait(ms);
    },
  };
  try {
    throwIfAborted(signal);
    return { seed: seedUsed, ...await main(kit, makeRng(seedUsed)) };
  } catch (err) {
    container.replaceChildren();
    throw err;
  }
}
