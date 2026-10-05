/* The nearest-standard-value card, and the two series it added.

   Written 2026-10-05. The E-series steps were computed from the definition
   rather than read off the card: a series of n values per decade steps by
   10^(1/n), which is 1.2 % for E192, 2.4 % for E96, 4.9 % for E48, 10 % for
   E24 and 21 % for E12, and the figures below were checked against that.

   The check that carries the most weight is the E192 generator. The card
   generates that series from 10^(n/192) rather than storing 192 transcribed
   numbers, and the licence for doing so is that the same rule reproduces the
   E96 table already in the file - so that identity is asserted here, not
   taken on trust. */

let f = 0, pass = 0;
function eq(l, g, w) { if (String(g) === String(w)) { pass++; console.log("  ok   " + l); } else { f++; console.log("  FAIL " + l + ": got " + g + ", want " + w); } }
function near(l, g, w, t) { if (Math.abs(g - w) <= Math.abs(w) * t / 100) { pass++; console.log("  ok   " + l + " = " + Number(g.toPrecision(6))); } else { f++; console.log("  FAIL " + l + ": got " + g + ", want ~" + w); } }
function drawn(id) { const e = document.getElementById(id); return !!e && e.innerHTML.indexOf("<svg") >= 0; }

/* gSeries reads the first mirrored selector in document order, which is the
   divider's - setting nv-series alone would not move it, the same way it does
   not in the page until the mirror syncs */
function nv(target, series) {
  clearAll(["nv-r"]);
  document.getElementById("div-series").value = series || "E96";
  if (target !== undefined) set("nv-r", String(target));
  calcNearest();
}
function row(name) {
  const r = rows("nv-out").filter(function (x) { return x[0] === name; });
  return r.length ? r[r.length - 1][1] : "";
}
/* the value half of a cell, without the bracketed error. The separator is a
   no-break space rather than an ordinary one, so the rows split on the bracket
   and trim instead of assuming which kind of space is there. */
function valOf(name) { return row(name).split("(")[0].trim(); }
/* a cell reads "9.76 kΩ (−0.51 %)"; the error is what the second half says */
function errOf(name) {
  const m = /\(([+−])([0-9.]+) %\)/.exec(row(name));
  return m ? (m[1] === "−" ? -1 : 1) * parseFloat(m[2]) : NaN;
}

console.log("\n== E192 is generated, and the generator is the one that gives E96 ==");
eq("E192 has 192 values", E192.length, 192);
eq("E48 has 48", E48.length, 48);
eq("E96 is still 96", E96.length, 96);
/* the identity that licenses generating E192 instead of transcribing it */
let mismatch = 0;
for (let k = 0; k < 96; k++) if (Math.abs(E192[2 * k] - E96[k]) > 1e-9) mismatch++;
eq("every other E192 value is the E96 table, all 96 of them", mismatch, 0);
let m48 = 0;
for (let k = 0; k < 48; k++) if (Math.abs(E96[2 * k] - E48[k]) > 1e-9) m48++;
eq("and every other E96 value is E48", m48, 0);
/* boundary: every series starts at 1 and stays inside its decade */
["E12", "E24", "E48", "E96", "E192"].forEach(function (s) {
  const a = SERIES[s];
  eq(s + " starts at 1.00", a[0], 1);
  eq(s + " stays under 10", a[a.length - 1] < 10, true);
});
/* monotonicity: each series is strictly increasing */
["E48", "E192"].forEach(function (s) {
  const a = SERIES[s];
  let ok = true;
  for (let i = 1; i < a.length; i++) if (a[i] <= a[i - 1]) ok = false;
  eq(s + " is strictly increasing", ok, true);
});

console.log("\n== the figures the Explain quotes are the ones the tables give ==");
/* the card states a worst case per series, and that claim is only true of the
   real tables - E12 and E24 were tidied into familiar numbers and their steps
   are uneven, so the half-step figure understates them. These pin what the
   prose says rather than leaving it to drift away from the data. */
function worstError(name) {
  const a = SERIES[name].concat([10]);
  let r = 1;
  for (let i = 1; i < a.length; i++) if (a[i] / a[i - 1] > r) r = a[i] / a[i - 1];
  return (Math.sqrt(r) - 1) * 100;
}
near("E24's worst case is 7.4 %, not the 5 % a half step suggests", worstError("E24"), 7.42, 1);
near("E12's is 11.8 %", worstError("E12"), 11.80, 1);
near("E96's is 1.5 %", worstError("E96"), 1.49, 1);
/* and the quirk count the Explain quotes */
function offLadder(name, n, sf) {
  let c = 0;
  SERIES[name].forEach(function (v, k) {
    const e = Number(Math.pow(10, k / n).toPrecision(sf));
    if (Math.abs(e - v) > 1e-9) c++;
  });
  return c;
}
eq("8 of E24's 24 values are off the two-figure ladder", offLadder("E24", 24, 2), 8);
eq("and 5 of E12's 12", offLadder("E12", 12, 2), 5);
eq("while E96 is on the three-figure ladder exactly", offLadder("E96", 96, 3), 0);

console.log("\n== the two nearest values bracket the target ==");
nv("9k81", "E96");
eq("the value below", valOf("Below"), "9.76 kΩ");
eq("the value above", valOf("Above"), "10 kΩ");
/* interior values: 9.76/9.81 is 0.51 % low, 10/9.81 is 1.94 % high */
near("the error below is negative and small", errOf("Below"), -0.51, 2);
near("the error above is positive", errOf("Above"), 1.94, 2);
eq("and the nearer of the two is named", /9\.76 k/.test(row("Closest")), true);
eq("said as low, not high", /low/.test(row("Closest")), true);

/* sign check: the two errors must always straddle zero, because the pair
   straddles the target - this is what would break if the sign convention were
   inverted on one side */
["E12", "E24", "E48", "E96", "E192"].forEach(function (s) {
  nv("3k77", s);
  eq(s + " brackets the target in sign", errOf("Below") < 0 && errOf("Above") > 0, true);
});

console.log("\n== the step is the series, not the value ==");
/* identity: the step across the pair is 10^(1/n) - 1 wherever you stand, so
   the figure reported must match the series and not the target */
[["E12", 21.15], ["E24", 10.07], ["E48", 4.93], ["E96", 2.43], ["E192", 1.21]].forEach(function (c) {
  nv("3k77", c[0]);
  near(c[0] + " steps by about " + c[1] + " %", parseFloat(row("Step across the target")), c[1], 25);
});
/* and the same series at a different decade gives the same step */
nv("377", "E96");
const s377 = parseFloat(row("Step across the target"));
nv("3M77", "E96");
near("E96 steps the same at 377 and 3.77 M", parseFloat(row("Step across the target")), s377, 1);

console.log("\n== a finer series is never worse ==");
/* monotonicity across the series: the closest value can only get closer */
let prev = Infinity, worse = [];
["E12", "E24", "E48", "E96", "E192"].forEach(function (s) {
  nv("3k77", s);
  const best = Math.min(Math.abs(errOf("Below")), Math.abs(errOf("Above")));
  if (best > prev + 1e-9) worse.push(s);
  prev = best;
});
eq("error never grows as the series gets finer", worse.join(",") || "none", "none");

console.log("\n== an exact hit says so and offers the neighbours ==");
nv("10k", "E96");
eq("it is called exact", /10 kΩ is an E96 value/.test(row("Exact")), true);
eq("with the value below", valOf("Below"), "9.76 kΩ");
eq("and the value above", valOf("Above"), "10.2 kΩ");
eq("no closest row, there is nothing to choose", row("Closest"), "");
/* boundary identity: E12's neighbours either side of 1.5 are 1.2 and 1.8, so
   the errors are exactly -20 % and +20 % */
nv("1M5", "E12");
near("E12 below 1.5 is 20 % down", errOf("Below"), -20, 0.1);
near("E12 above 1.5 is 20 % up", errOf("Above"), 20, 0.1);

console.log("\n== it draws, and it refuses what it cannot answer ==");
nv("9k81", "E96");
eq("a target gets a number line", drawn("nv-diagram"), true);
nv();
eq("an empty field says nothing at all", rows("nv-out").length, 0);
eq("and draws nothing", drawn("nv-diagram"), false);
nv("0", "E96");
eq("zero is refused", /greater than zero/.test(rows("nv-out")[0][1]), true);
nv("1e12", "E96");
eq("and so is a value past the top decade", /Outside the decades/.test(rows("nv-out")[0][1]), true);

console.log("\n== the cells copy as readable text ==");
/* rows() strips the markup the way Copy results does, so a missing space here
   is a missing space in what lands on the clipboard. It has to be a no-break
   space: an ordinary one at the start of an inline-block cell is collapsed
   away, which is how the two cells came to read "9.76 kOhm(-0.51 %)" with the
   space present in the markup and absent everywhere it mattered. */
nv("9k81", "E96");
eq("value and error are separated", / \(/.test(row("Below")), true);

console.log("\n" + pass + " passed, " + f + " failed");
process.exitCode = f ? 1 : 0;
