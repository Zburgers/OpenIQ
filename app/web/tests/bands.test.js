import assert from "node:assert/strict";
import { test } from "node:test";
import { BANDS, bandOf, bandSpread, bandsIn } from "../bands.js";

test("every whole IQ falls in exactly one range", () => {
  for (let iq = 0; iq <= 200; iq += 1) {
    assert.equal(BANDS.filter((b) => iq >= b.lo && iq <= b.hi).length, 1, String(iq));
    assert.ok(iq <= bandOf(iq).hi, String(iq));
  }
});

test("range edges", () => {
  const expected = [[130, "Extremely high"], [129, "Very high"], [120, "Very high"], [119, "High average"], [110, "High average"],
    [109, "Average"], [90, "Average"], [89, "Low average"], [80, "Low average"], [79, "Very low"], [70, "Very low"], [69, "Extremely low"]];
  for (const [iq, name] of expected) assert.equal(bandOf(iq).name, name, String(iq));
});

test("shares match a normal curve with mean 100 and SD 15", () => {
  // Abramowitz and Stegun 7.1.26
  const cdf = (iq) => {
    const x = Math.abs((iq - 100) / 15) / Math.SQRT2;
    const t = 1 / (1 + 0.3275911 * x);
    const erf = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
    return iq < 100 ? (1 - erf) / 2 : (1 + erf) / 2;
  };
  for (const b of BANDS) {
    const top = b.hi === Infinity ? 1 : cdf(b.hi + 1);
    const bottom = b.lo === -Infinity ? 0 : cdf(b.lo);
    assert.equal(`${Math.round(100 * (top - bottom))} in 100`, b.share, b.name);
  }
});

test("a 95% range names every range it touches", () => {
  assert.deepEqual(bandsIn([96, 129]).map((b) => b.name), ["Very high", "High average", "Average"]);
  assert.match(bandSpread([96, 129]), /from Average to Very high/);
  assert.match(bandSpread([92, 105]), /inside Average/);
});
