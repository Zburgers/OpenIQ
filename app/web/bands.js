// Plain verdicts for the usual IQ ranges. Range names follow the WISC-V. Other tests use other names.
// Shares are what a normal curve with mean 100 and SD 15 gives.
export const BANDS = [
  { lo: 130, hi: Infinity, scale: "130 and up", name: "Extremely high", share: "2 in 100", verdict: "You are goated.", line: "Very few people land here." },
  { lo: 120, hi: 129, scale: "120 to 129", name: "Very high", share: "7 in 100", verdict: "Seriously sharp.", line: "Well clear of most people." },
  { lo: 110, hi: 119, scale: "110 to 119", name: "High average", share: "16 in 100", verdict: "Sharper than most.", line: "A solid step above the middle." },
  { lo: 90, hi: 109, scale: "90 to 109", name: "Average", share: "50 in 100", verdict: "Right in the pack.", line: "Half of all people land here." },
  { lo: 80, hi: 89, scale: "80 to 89", name: "Low average", share: "16 in 100", verdict: "A bit under the middle.", line: "Close to the middle, and one tired sitting can cost this much." },
  { lo: 70, hi: 79, scale: "70 to 79", name: "Very low", share: "7 in 100", verdict: "These puzzles beat you today.", line: "Being tired, rushed or new to these puzzles can do this." },
  { lo: -Infinity, hi: 69, scale: "69 and below", name: "Extremely low", share: "2 in 100", verdict: "This one did not go your way.", line: "Do not read much into one sitting this low. Skipped or rushed puzzles can cause it." },
];

/** The range a whole-number IQ falls in. */
export const bandOf = (iq) => BANDS.find((b) => iq >= b.lo);

/** Which ranges the 95% range touches, highest first. */
export const bandsIn = ([lo, hi]) => BANDS.filter((b) => b.hi >= lo && b.lo <= hi);

/** How firm the verdict is, given the 95% range. */
export function bandSpread(range95) {
  const touched = bandsIn(range95);
  return touched.length === 1
    ? `Your whole range sits inside ${touched[0].name}.`
    : `Your range runs from ${touched.at(-1).name} to ${touched[0].name}, so take the verdict as a best guess.`;
}
