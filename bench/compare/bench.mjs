// ns per operation of JS decimal libraries on the same operands: node bench.mjs <lib> < operands
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const lib = process.argv[2];
const pairs = readFileSync(0, "utf8").split("\n").filter(Boolean).map((l) => l.split("|").slice(1, 3));
let D, make;
if (lib === "netdecimal") { ({ NetDecimal: D } = await import("../../../netdecimal/node/dist/index.js")); make = (s) => new D(s); }
else {
  const require = createRequire(new URL("../../work/competitors/node/package.json", import.meta.url));
  D = require(lib); D = D.BigNumber ?? D; make = (s) => new D(s);
  if (lib.startsWith("decimal.js")) D.set({ precision: 28 });
  if (lib === "big.js") D.DP = 28;
}
const xs = pairs.filter(([, b]) => Number(b) !== 0).map(([a, b]) => [make(a), make(b)]);
const nameOf = lib === "netdecimal" ? { add: "add", mul: "mul", div: "div" } : { add: "plus", mul: lib === "big.js" ? "times" : "times", div: "div" };
const out = {};
for (const [op, m] of Object.entries(nameOf)) {
  let best = Infinity;
  for (let r = 0; r < 7; r++) {
    const t = process.hrtime.bigint();
    for (const [x, y] of xs) { try { x[m](y); } catch { /* overflow */ } }
    best = Math.min(best, Number(process.hrtime.bigint() - t) / xs.length);
  }
  out[op] = best;
}
console.log(JSON.stringify(out));
