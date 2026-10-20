/* Rise-time de-embedding.

   Written 2026-10-20. Every expectation was computed independently before
   being written here: the deduced rise times from Pythagoras by hand, the
   bandwidth constants and the model-error figures from
   docs/private/risetime_models.py, which validates itself against the
   single-pole, Gaussian and brick-wall closed forms.

   The check that carries the most weight is the Gaussian one. Quadrature
   subtraction is exact for a Gaussian cascade and an approximation for
   everything else, so the card must report exactly zero model error there and
   a non-zero one elsewhere. If that ever inverts, the card is lying about the
   one thing it exists to be honest about. */

let f = 0, pass = 0;
function eq(l, g, w) { if (String(g) === String(w)) { pass++; console.log("  ok   " + l); } else { f++; console.log("  FAIL " + l + ": got " + g + ", want " + w); } }
function near(l, g, w, t) { if (Math.abs(g - w) <= Math.abs(w) * t / 100) { pass++; console.log("  ok   " + l + " = " + Number(g.toPrecision(6))); } else { f++; console.log("  FAIL " + l + ": got " + g + ", want ~" + w); } }
function drawn(id) { const e = document.getElementById(id); return !!e && e.innerHTML.indexOf("<svg") >= 0; }

function tr(known, meas, opt) {
  const o = opt || {};
  clearAll(["tr-known", "tr-meas"]);
  document.getElementById("tr-dir").value = o.dir || "inst";
  document.getElementById("tr-conv").value = o.conv || "c1090";
  document.getElementById("tr-shape").value = o.shape || "flat";
  if (known !== undefined) set("tr-known", String(known));
  if (meas !== undefined) set("tr-meas", String(meas));
  calcRise();
}
function row(name) {
  const r = rows("tr-out").filter(function (x) { return x[0].indexOf(name) === 0; });
  return r.length ? r[r.length - 1][1] : "";
}
function notes() {
  return rows("tr-out").filter(function (x) { return x[0] === ""; })
    .map(function (x) { return x[1]; }).join(" | ");
}
/* "40 ps at 10-90 %" -> 40e-12 */
const SI = { p: 1e-12, n: 1e-9, "µ": 1e-6, u: 1e-6, m: 1e-3, k: 1e3, M: 1e6, G: 1e9 };
function picos(s) {
  const m = /([0-9.]+)\s*([pnµumkMG])?/.exec(s);
  return m ? parseFloat(m[1]) * (m[2] ? SI[m[2]] : 1) : NaN;
}
/* The model-error row leads with a percentage and ends with the corrected
   time, so picos() on the whole string returns the percentage. Reading it that
   way made the flat-response test pass for the wrong reason while the
   single-pole one failed - take the value after "nearer" instead. */
function nearer(s) {
  const i = s.indexOf("nearer");
  return i < 0 ? NaN : picos(s.slice(i + 6));
}

console.log("\n== the arithmetic is Pythagoras ==");
/* 3-4-5: a 30 ps source and a 50 ps measurement must give exactly 40 ps */
tr("30p", "50p");
near("30 and 50 give 40", picos(row("Deduced")), 40e-12, 0.5);
tr("10p", "50p");
near("10 and 50 give 48.99", picos(row("Deduced")), 48.9898e-12, 0.5);
tr("100p", "500p", { dir: "sig" });
near("the other direction is the same equation", picos(row("Deduced")), 489.898e-12, 0.5);
/* identity: an infinitesimally fast source leaves the measurement untouched.
   0.001p rather than 1f because val() has no femto prefix. */
tr("0.001p", "50p");
near("a negligible source changes nothing", picos(row("Deduced")), 50e-12, 0.1);

console.log("\n== exact for a Gaussian, approximate for everything else ==");
/* this is the card's whole reason to exist */
tr("30p", "50p", { shape: "gauss" });
eq("a Gaussian cascade has no model error", /none/.test(row("Model error")), true);
eq("and says why", /exact for a Gaussian/.test(row("Model error")), true);
["flat", "pole"].forEach(function (s) {
  tr("30p", "50p", { shape: s });
  eq(s + " does carry a model error", /none/.test(row("Model error")), false);
});
/* the sign is the point: flat flatters the instrument, single pole does not */
tr("30p", "50p", { shape: "flat" });
eq("flat reads fast, so the truth is slower", nearer(row("Model error")) > 40e-12, true);
tr("30p", "50p", { shape: "pole" });
eq("single pole reads slow, so the truth is faster", nearer(row("Model error")) < 40e-12, true);

console.log("\n== the bandwidth constant follows the shape and the convention ==");
/* computed in risetime_models.py, validated against three closed forms */
[["gauss", "c1090", 0.3396], ["pole", "c1090", 0.3497], ["flat", "c1090", 0.4595],
 ["gauss", "c2080", 0.2230], ["pole", "c2080", 0.2206], ["flat", "c2080", 0.3160]].forEach(function (c) {
  tr("0.001p", "100p", { shape: c[0], conv: c[1] });
  /* with a negligible source the deduced value is 100 ps, so BW = k / 100 ps */
  near(c[0] + " at " + c[1] + " uses " + c[2], picos(row("Bandwidth")), c[2] / 100e-12, 1);
});
/* monotonicity: for one answer, a flatter response implies more bandwidth */
tr("0.001p", "100p", { shape: "gauss" });
const bwG = picos(row("Bandwidth"));
tr("0.001p", "100p", { shape: "flat" });
eq("a flat response claims more bandwidth than a Gaussian", picos(row("Bandwidth")) > bwG, true);

console.log("\n== the conditioning is reported, and it is right ==");
/* amplification is 1/(1-r^2) for the measurement and r^2/(1-r^2) for the source */
[[0.2, 1.04, 0.04], [0.6, 1.56, 0.56], [0.8, 2.78, 1.78]].forEach(function (c) {
  tr(String(c[0] * 100) + "p", "100p");
  near("r = " + c[0] + " amplifies the measurement", parseFloat(row("Measurement error")), c[1], 2);
  eq("r = " + c[0] + " is reported", row("Known over measured"), c[0].toFixed(3));
});
/* monotonicity: the amplification can only grow as the two converge */
let prev = 0, bad = 0;
[0.2, 0.4, 0.6, 0.8, 0.95].forEach(function (r) {
  tr(String(r * 100) + "p", "100p");
  const a = parseFloat(row("Measurement error"));
  if (a < prev) bad++;
  prev = a;
});
eq("amplification never falls as r rises", bad, 0);

console.log("\n== it warns before it misleads ==");
tr("20p", "100p");
eq("a fast source draws no warning", /Getting soft|past the point/.test(notes()), false);
tr("60p", "100p");
eq("r = 0.6 is called soft", /Getting soft/.test(notes()), true);
tr("90p", "100p");
eq("r = 0.9 is called out properly", /past the point/.test(notes()), true);
eq("and names the amplification", /amplified 5\.3/.test(notes()), true);
tr("60p", "100p", { shape: "flat" });
eq("a flat response warns that the answer flatters the instrument", /flatters/.test(notes()), true);
tr("60p", "100p", { shape: "gauss" });
eq("a Gaussian one does not", /flatters/.test(notes()), false);

console.log("\n== it refuses what it cannot answer ==");
tr("50p", "50p");
eq("equal values are refused", /must be slower/.test(notes()), true);
eq("and nothing is deduced", row("Deduced"), "");
tr("60p", "50p");
eq("a measurement faster than the source is refused", /must be slower/.test(notes()), true);
tr("0", "50p");
eq("zero is refused", /greater than zero/.test(notes()), true);
tr(undefined, undefined);
eq("an empty card says nothing at all", rows("tr-out").length, 0);
eq("and draws nothing", drawn("tr-diagram"), false);
tr("30p", undefined);
eq("one value alone asks for the other", /Give both/.test(notes()), true);

console.log("\n== the triangle is drawn when there is an answer ==");
tr("30p", "50p");
eq("a result gets a diagram", drawn("tr-diagram"), true);

console.log("\n" + pass + " passed, " + f + " failed");
process.exitCode = f ? 1 : 0;
