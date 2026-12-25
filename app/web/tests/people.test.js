import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

test("equal scores share a place", async () => {
  // people.js touches the page when loaded, so take the one pure function from its source.
  const source = await readFile(new URL("../people.js", import.meta.url), "utf8");
  const body = source.match(/export (function ranked[\s\S]*?\n\})/)[1];
  const ranked = new Function(`${body}; return ranked;`)();
  const rows = [{ value: 5 }, { value: 9 }, { value: 9 }, { value: 1 }];
  assert.deepEqual(ranked(rows).map((r) => [r.value, r.place]), [[9, 1], [9, 1], [5, 3], [1, 4]]);
  assert.deepEqual(ranked(rows, "low").map((r) => r.place), [1, 2, 3, 3]);
});
